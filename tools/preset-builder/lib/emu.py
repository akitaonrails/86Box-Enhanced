"""Run 86Box headless under the automation socket and drive it."""
import atexit
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time

from . import keys

TRACE = os.environ.get("EMU_TRACE")      # a file each command is appended to, for debugging

if signal.getsignal(signal.SIGTERM) is signal.SIG_DFL:
    # A SIGTERM'd build (pkill, timeout) exits through atexit, which stops its 86Box.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))


class EmuError(RuntimeError):
    pass


class Emu:
    def __init__(self, exe, vmdir, rompath=None, log=print, shots=None):
        self.exe, self.vmdir, self.rompath, self.log = exe, vmdir, rompath, log
        self.shots = shots or os.path.join(vmdir, "shots")
        os.makedirs(self.shots, exist_ok=True)
        self.proc = None
        self.detached = False
        self.f = None
        self.shot_n = 0
        self._last_ms = 0
        self.stepped_ms = 0     # emulated time this client ran, across restarts of 86Box
        self.floppies = {}      # drive -> (image, write-protected) last put in with fdd()

    # ---------------------------------------------------------------- process
    def _reap_stale(self):
        """Kill an 86Box an earlier, killed run left on this VM (it would hold the disk image)."""
        pidfile = os.path.join(self.vmdir, "86box.pid")
        try:
            pid = int(open(pidfile).read())
            cmdline = open(f"/proc/{pid}/cmdline", "rb").read().decode(errors="replace")
        except (OSError, ValueError):
            return
        if os.path.join(self.vmdir, "automation.sock") in cmdline:
            os.kill(pid, signal.SIGKILL)
            for _ in range(100):
                if not os.path.exists(f"/proc/{pid}"):
                    break
                time.sleep(0.05)

    def _kill_at_exit(self):
        if self.proc is not None and self.proc.poll() is None and not self.detached:
            self.proc.kill()

    def start(self, detach=False):
        self._reap_stale()
        sock = os.path.join(self.vmdir, "automation.sock")
        if os.path.exists(sock):
            os.unlink(sock)
        args = [self.exe, "-N", "--automation", "unix:" + sock, "--automation-hold", "--automation-seed", "1",
                "-L", os.path.join(self.vmdir, "86box.log")]
        if self.rompath:
            args += ["-R", self.rompath]
        args.append(os.path.join(self.vmdir, "86box.cfg"))
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        self.proc = subprocess.Popen(args, env=env, stdout=open(os.path.join(self.vmdir, "stdout.log"), "w"),
                                     stderr=subprocess.STDOUT, cwd=self.vmdir, start_new_session=detach)
        self.detached = detach
        open(os.path.join(self.vmdir, "86box.pid"), "w").write(str(self.proc.pid))
        atexit.register(self._kill_at_exit)
        for _ in range(600):
            if os.path.exists(sock):
                break
            if self.proc.poll() is not None:
                raise EmuError(f"86Box exited early ({self.proc.returncode}); see {self.vmdir}/stdout.log")
            time.sleep(0.05)
        s = socket.socket(socket.AF_UNIX)
        s.connect(sock)
        self.f = s.makefile("rw")
        info = self.cmd("info")
        self.log(f"86Box up: machine={info.get('machine')} cpu={info.get('cpu')} ram={info.get('ram_kb', info.get('ram'))}")
        return info

    def attach(self):
        """Connect to an 86Box already started by start(detach=True)."""
        sock = os.path.join(self.vmdir, "automation.sock")
        s = socket.socket(socket.AF_UNIX)
        s.connect(sock)
        self.f = s.makefile("rw")
        self.proc = None
        return self

    def close(self):
        """Disconnect but leave the machine running (held), for another client to attach."""
        try:
            if self.f:
                self.f.close()
        except OSError:
            pass
        self.f = None
        self.proc = None

    def stop(self, timeout=60):
        if self.proc is None:
            return
        try:
            if self.proc.poll() is None and self.f:
                try:
                    self.f.write("quit\n")
                    self.f.flush()
                except OSError:
                    pass
            self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc = None

    def alive(self):
        if self.proc is None:
            return self.f is not None   # attached to a detached process
        return self.proc.poll() is None

    # ---------------------------------------------------------------- protocol
    def cmd(self, line, check=True):
        if not self.alive():
            raise EmuError("86Box is not running")
        if TRACE:
            with open(TRACE, "a") as t:
                t.write(f"{time.strftime('%H:%M:%S')} {line}\n")
        self.f.write(line + "\n")
        self.f.flush()
        resp = self.f.readline()
        if not resp:
            raise EmuError(f"86Box closed the socket during {line!r}")
        r = json.loads(resp)
        self._last_ms = r.get("ms", self._last_ms)
        if check and not r.get("ok"):
            raise EmuError(f"{line!r}: {r.get('error')}")
        return r

    def step(self, ms):
        # Long steps in chunks so a dead guest doesn't stall the client forever.
        while ms > 0:
            n = min(ms, 30000)
            self.cmd(f"step {n}")
            self.stepped_ms += n
            ms -= n

    def ms(self):
        return self.cmd("status")["ms"]

    # ---------------------------------------------------------------- screen
    def screen(self):
        """Text screen as a list of strings, or None in graphics modes."""
        r = self.cmd("text", check=False)
        if not r.get("ok"):
            return None
        return [bytes.fromhex(row).decode("cp437", "replace") for row in r["chars"]]

    def screen_text(self):
        rows = self.screen()
        text = "\n".join(r.rstrip() for r in rows) if rows else ""
        # The current screen, for watching a build from outside (the socket takes one client).
        try:
            with open(os.path.join(self.vmdir, "live.txt"), "w") as f:
                f.write(f"ms={self._last_ms}\n{text or '(graphics mode)'}\n")
        except OSError:
            pass
        return text

    def ocr_text(self):
        """The screen read by Tesseract, for BIOSes that draw their text in a graphics mode
        (Intel's and Phoenix's quiet-boot POST and setup). Rough: good for spotting prompts."""
        path = os.path.join(self.vmdir, "ocr.png")
        r = self.cmd(f"screenshot {path}", check=False)
        if not r.get("ok"):                     # no frame drawn yet: nothing on the screen
            return ""
        # Two passes: the picture as a block of text (menus, help), and a thresholded, enlarged
        # copy as sparse text, which picks up white-on-red dialogs the first pass misses.
        bw = os.path.join(self.vmdir, "ocr-bw.png")
        try:
            subprocess.run(["magick", path, "-colorspace", "gray", "-resize", "200%", "-threshold", "55%", bw],
                           check=True, capture_output=True, timeout=60)
            out = [subprocess.run(["tesseract", p, "-", "--psm", psm], capture_output=True, text=True,
                                  timeout=60).stdout for p, psm in ((path, "6"), (bw, "11"))]
        except FileNotFoundError as err:
            raise EmuError(f"{err.filename} is not installed (tesseract and ImageMagick read BIOSes "
                           "that draw their text in graphics modes)")
        return "\n".join(out)

    def any_text(self):
        """The text screen, or OCR of the picture in graphics modes."""
        return self.screen_text() or self.ocr_text()

    def shot(self, label="shot"):
        self.shot_n += 1
        path = os.path.join(self.shots, f"{self.shot_n:03d}-{label}.png")
        self.cmd(f"screenshot {path}", check=False)
        return path

    def wait_text(self, text, timeout_ms=60000, fail=True):
        """Wait for literal text on one row of a text-mode screen."""
        r = self.cmd(f"wait text {timeout_ms} {text}")
        if not r.get("matched") and fail:
            self.shot("timeout")
            raise EmuError(f"timed out after {timeout_ms} ms waiting for {text!r}; screen:\n{self.screen_text()}")
        return r.get("matched")

    def wait_any(self, patterns, timeout_ms=60000, poll_ms=500, fail=True):
        """Wait until any regex matches the text screen; returns the index of the first that did."""
        regs = [re.compile(p) for p in patterns]
        waited = 0
        while waited <= timeout_ms:
            scr = self.screen_text()
            for i, r in enumerate(regs):
                if r.search(scr):
                    return i
            self.step(poll_ms)
            waited += poll_ms
        if fail:
            self.shot("timeout")
            raise EmuError(f"timed out after {timeout_ms} ms waiting for any of {patterns}; screen:\n{self.screen_text()}")
        return -1

    def prompt_line(self):
        """The text around the cursor: the cursor row and the one above it."""
        r = self.cmd("text", check=False)
        if not r.get("ok"):
            return ""
        rows = [bytes.fromhex(x).decode("cp437", "replace").rstrip() for x in r["chars"]]
        cy = r["cursor"][0]
        if cy < 0:
            cy = max((i for i, x in enumerate(rows) if x.strip()), default=0)
        return "\n".join(rows[max(0, cy - 1):cy + 1])

    def dialog(self, rules, timeout_ms, poll_ms=500, repeat_ms=30000):
        """Answer prompts until a rule returns 'done'.

        rules: list of (regex, action). The regex is matched against the cursor row and the row above
        it. action is a callable(emu, match) returning 'done' to finish, or None to keep going.

        A prompt (the matched text) is answered once. It's answered again only after it has left the
        screen and come back, or if it is still there repeat_ms after the answer (the answer was
        lost, or the guest asked again for the same thing).
        """
        regs = [(re.compile(p), a) for p, a in rules]
        waited, last_key, last_at, gone = 0, None, 0, True
        while waited <= timeout_ms:
            if waited % 5000 < poll_ms:
                self.screen_text()                   # refresh live.txt
            # Only the text at the cursor: an installer waiting for an answer leaves the cursor on its
            # prompt, while older prompts elsewhere on screen (or scrolling past) are stale.
            cur = self.prompt_line()
            hit = None
            for r, action in regs:
                m = r.search(cur)
                if m:
                    hit = (m, action)
                    break
            if last_key is not None and (hit is None or hit[0].group(0) != last_key):
                gone = True                          # the last prompt left the screen
            if hit:
                m, action = hit
                key = m.group(0)
                again = key == last_key
                if not again or gone or waited - last_at >= repeat_ms:
                    self.log(f"  prompt: {key!r}" + (" (again)" if again and not gone else ""))
                    last_key, last_at, gone = key, waited, False
                    if action(self, m) == "done":
                        return m
            self.step(poll_ms)
            waited += poll_ms
        self.shot("dialog-timeout")
        raise EmuError(f"no rule finished within {timeout_ms} ms; screen:\n{self.screen_text()}")

    def highlighted(self, attr):
        """Text runs drawn in the given attribute byte, as (row, col, text)."""
        r = self.cmd("text")
        out = []
        for i, (c, a) in enumerate(zip(r["chars"], r["attrs"])):
            a = bytes.fromhex(a)
            c = bytes.fromhex(c).decode("cp437", "replace")
            j = 0
            while j < len(a):
                if a[j] == attr:
                    k = j
                    while k < len(a) and a[k] == attr:
                        k += 1
                    if c[j:k].strip():
                        out.append((i, j, c[j:k].strip()))
                    j = k
                else:
                    j += 1
        return out

    def boot_floppy_past_xtide(self, timeout_ms=60000):
        """After a reboot on an XT-IDE machine, pick A: on its boot hotkey bar (it boots C: first)."""
        waited = 0
        while waited < timeout_ms:
            text = self.screen_text()
            if "A»FDD" in text:
                self.type("a", char_ms=0)
                self.log("  XT-IDE boot menu: A:")
                return True
            if "Booting" in text:
                return False
            self.step(250)
            waited += 250
        return False

    def wait_poweroff(self, timeout_ms):
        """Run until the guest powers the machine off (86Box exits)."""
        waited = 0
        while waited < timeout_ms:
            try:
                self.step(5000)
            except EmuError:
                # The socket closes a moment before the process is gone. (Attached from
                # tools/ctl.py there is no process to wait for: the socket is all there is.)
                if self.proc is not None:
                    try:
                        self.proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        raise EmuError("86Box closed its socket but kept running") from None
                return True
            waited += 5000
            if not self.alive():
                return True
        return False

    # ---------------------------------------------------------------- input
    def press(self, *names, hold_ms=40, after_ms=200):
        """Press a chord (e.g. press('ctrl','alt','del')) or a single key."""
        codes = [keys.code_of(n) for n in names]
        self.cmd("key down " + " ".join(hex(c) for c in codes))
        self.step(hold_ms)
        self.cmd("key up " + " ".join(hex(c) for c in reversed(codes)))
        if after_ms:
            self.step(after_ms)

    def type(self, text, char_ms=20):
        for ch in text:
            code, shifted = keys.CHARS[ch]
            if shifted:
                self.cmd(f"key down {keys.SHIFT:#x} {code:#x}")
                self.cmd(f"key up {code:#x} {keys.SHIFT:#x}")
            else:
                self.cmd(f"key down {code:#x}")
                self.cmd(f"key up {code:#x}")
            if char_ms:
                self.step(char_ms)

    def line(self, text, after_ms=500):
        """Type a command and press Enter."""
        self.type(text)
        self.press("enter", after_ms=after_ms)

    # ---------------------------------------------------------------- media
    def fdd(self, drive, path, wp=True, swap_ms=500):
        """Change the floppy as a person would: out, a pause, in (so DOS sees the disk change)."""
        r = self.cmd(f"fdd eject {drive}", check=False)
        self.floppies[drive] = (path, wp)
        if path is None:
            return r
        if swap_ms:
            self.step(swap_ms)
        return self.cmd(f"fdd load {drive} {'wp://' if wp else ''}{path}")

    def cd(self, drive, path):
        if path is None:
            return self.cmd(f"cd eject {drive}")
        return self.cmd(f"cd load {drive} {path}")


def wait_ocr(e, pattern, timeout_ms=120000, label="gui", fail=True):
    """Wait until OCR of the (graphical) screen matches pattern; returns the text (None on a
    timeout with fail=False)."""
    waited, text = 0, ""
    while waited < timeout_ms:
        text = " ".join(e.ocr_text().split())
        if re.search(pattern, text):
            return text
        e.step(2000)
        waited += 2000
    if not fail:
        return None
    e.shot(f"{label}-timeout")
    raise RuntimeError(f"waited {timeout_ms} ms for /{pattern}/ on screen; OCR:\n{text}")
