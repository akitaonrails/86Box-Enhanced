"""Shared by the DOS recipes: answering full-screen Setup pages, getting the install floppies into
a drive that reads them, and the manual install of DOSes that have no Setup program.
"""
import os
import re

from lib import dosextras, machine as M

# A fast machine to install on for XT-class presets whose BIOS can't read the set's floppies (the
# IBM PC and XT BIOSes know no 720 KB drive). It keeps the preset's disk controller, so the disk
# boots on the preset afterwards (build.py's "install_on").
# net=None: the 486's NE2000 would sit at 300h, on the XT-IDE card the XT presets bring along.
DONOR = dict(machine="isa486", cpu=("i486dx", 33333333), ram_kb=8192, video="et4000ax", sound=None,
             midi=None, isamem=None, net=None)

# What each drive reads: a high-density drive also reads the double-density disks of its size.
READS = {"525_2dd": {"525_2dd"}, "525_2hd": {"525_2dd", "525_2hd"},
         "35_2dd": {"35_2dd"}, "35_2hd": {"35_2dd", "35_2hd"}}
# The drive to install from, for a set of each kind.
DRIVE_FOR = {"525_2dd": "525_2hd", "525_2hd": "525_2hd", "35_2dd": "35_2hd", "35_2hd": "35_2hd"}
OTHER = {"525_2hd": "35_2hd", "35_2hd": "525_2hd"}


# BIOSes that don't boot a 1.2 MB drive's 360 KB disk, but do a 360 KB drive (the Toshiba
# T3100e's: "Insert system disk"), so DOS installs from a drive of the media's own kind.
MEDIA_KIND_DRIVE = {"t3100e"}


def install_shape(preset, media):
    """build.py's vm_shape for a DOS whose floppies are of kind <media> (e.g. "35_2dd").

    The preset's own A: drive when it reads them; else the same machine with a drive that does
    as A: (and its period drives back afterwards); else, for XT-class machines, the donor. A
    machine whose keyboard needs KEYB US (dosextras.KEYB_US) always installs on the donor.
    """
    a = M.period_fdds(preset)[0]
    drive = DRIVE_FOR[media]
    fdds = [drive, OTHER[drive]]
    if preset["machine"] in dosextras.KEYB_US:
        # Setup's answers are typed before KEYB can load: install on the donor.
        return dict(install_on=dict(DONOR), fdd_types=fdds, target_fdd_types=None)
    if media in READS.get(a, set()):
        return {}
    if M.xt_class(preset["machine"]) and M.disk_bus(preset) != "xta":
        return dict(install_on=dict(DONOR), fdd_types=fdds, target_fdd_types=None)
    if M.xt_class(preset["machine"]) or preset["machine"] in MEDIA_KIND_DRIVE:
        # An XT-class board with an XTA disk (the PS/2 Model 30), which the donor's controller
        # can't read, or a BIOS that boots no high-density 5.25" drive: the machine itself, with
        # a drive of the media's own kind and its own A: as B:.
        return dict(install_on=dict(fdd=[media, a]), target_fdd_types=None)
    return dict(install_on=dict(fdd=fdds), target_fdd_types=None)


def restart(e, m):
    """Setup's "Setup will restart your computer now" (after it partitioned the disk): restart
    cold. Its own Enter warm-reboots, which some BIOSes hang in, and on fast machines the key
    can come before Setup reads it."""
    e.cmd("reset hard")
    # An XT-IDE BIOS would boot the new partition: take its hotkey bar's A: (a no-op elsewhere).
    e.boot_floppy_past_xtide(timeout_ms=15000)
    e.step(2000)


STUCK_POST = r"(?i)ROM BIOS|BIOS Version|Copyright \(C\) \d{4}"


def screens(e, rules, timeout_ms, poll_ms=1000):
    """Answer full-screen Setup pages: each rule is (regex over the whole screen, action).

    A page is answered once; it is answered again only after the screen has changed. Setup's
    cursor sits on the status line, not on the question, so Emu.dialog() doesn't fit. An action
    returning "done" ends the dialog.
    """
    regs = [(re.compile(p, re.S), a) for p, a in rules]
    waited, last, same, reset = 0, None, 0, False
    while waited <= timeout_ms:
        prev, scr = scr if waited else None, e.screen_text()
        # Some BIOSes hang in the warm reboot Setup does (the Dell 333s/L, at its banner); a cold
        # start goes on. One hard reset when a BIOS banner sits unchanged for a minute.
        same = same + poll_ms if scr == prev else 0
        if same >= 60000 and not reset and re.search(STUCK_POST, scr) and not re.search(r"[A-Z]:?\\?>\s*$", scr):
            e.log("  the BIOS is stuck after a warm reboot: hard reset")
            e.cmd("reset hard")
            reset, same = True, 0
        if "A»FDD" in scr:
            # An XT-IDE BIOS boots C: first: while Setup runs, it runs from the floppy (Setup
            # restarts by itself after it partitions the disk).
            e.type("a", char_ms=0)
            e.log("  XT-IDE boot menu: A:")
            e.step(2000)
            waited += 2000
            continue
        for r, action in regs:
            m = r.search(scr)
            if m:
                if scr != last:
                    e.log(f"  page: {m.group(0)[:60]!r}")
                    last = scr
                    if action(e, m) == "done":
                        return m
                break
        else:
            last = None
        e.step(poll_ms)
        waited += poll_ms
    e.shot("setup-timeout")
    raise RuntimeError(f"Setup didn't finish within {timeout_ms} ms; screen:\n{e.screen_text()}")


PROMPT_A = r"A>\s*$"
PROMPT_C = r"C:\\>\s*$"


def date_time(e, prompt=PROMPT_A):
    """Answer DOS's date and time questions (asked when there is no AUTOEXEC.BAT) with Enter."""
    e.dialog([
        (r"Enter new date.*:\s*$", lambda em, m: em.press("enter", after_ms=1000)),
        (r"Enter new time.*:\s*$", lambda em, m: em.press("enter", after_ms=1000)),
        (prompt, lambda em, m: "done"),
    ], timeout_ms=300000)


def write_base_files(tdir, config_sys, autoexec_bat):
    """CONFIG.SYS and AUTOEXEC.BAT for a DOS with no Setup, on the transfer floppy."""
    for name, lines in (("CONFIG.SYS", config_sys), ("AUTOEXEC.BAT", autoexec_bat)):
        open(os.path.join(tdir, name), "wb").write("".join(f"{l}\r\n" for l in lines).encode("cp437"))


def install_classic(e, ctx, disks, apply_extras):
    """The install the DOS 2.x and 3.x manuals describe: boot the first disk, FDISK a primary
    partition at its maximum size, restart, FORMAT C: /S /V, copy every disk into C:\\DOS, and
    the CONFIG.SYS and AUTOEXEC.BAT from the transfer floppy. apply_extras(e) adds the drivers.
    """
    e.fdd(0, disks[0])
    ctx.bios_setup(e)
    date_time(e)

    e.line("FDISK", after_ms=3000)
    e.dialog([
        (r"Enter choice: \[\d\]", lambda em, m: em.press("enter", after_ms=2000)),
        # "make the DOS partition active (Y/N)....? [Y]" (3.x), "entire fixed disk for DOS (Y/N)...? [Y]" (2.x)
        (r"\(Y/N\)\.*\? ?\[Y\]", lambda em, m: em.press("enter", after_ms=3000)),
        (r"(?i)insert DOS diskette.*|press any key|strike any key", lambda em, m: "done"),
    ], timeout_ms=300000)
    e.press("enter")
    if (ctx.preset.get("hdc") or "").startswith("xtide"):
        # The XT-IDE BIOS boots the new partition first; take its menu's floppy entry.
        e.boot_floppy_past_xtide()
    date_time(e)

    e.line("FORMAT C: /S /V", after_ms=3000)
    e.dialog([
        (r"Proceed with Format \(Y/N\)\?\s*$", lambda em, m: (em.type("Y"), em.press("enter", after_ms=2000))),
        (r"(?i)press any key to begin formatting.*$", lambda em, m: em.press("enter", after_ms=2000)),
        (r"Volume label.*\?\s*$", lambda em, m: (em.press("enter", after_ms=1500), "done")[1]),
    ], timeout_ms=1800000)
    e.wait_any([PROMPT_A], 60000)

    e.line("MD C:\\DOS", after_ms=1500)
    for d in disks:
        e.fdd(0, d)
        e.step(1000)
        e.line("COPY A:*.* C:\\DOS", after_ms=3000)
        e.wait_any([r"(?i)\d+ File\(s\) copied\s*\n.*A>\s*$"], 1800000)
    e.fdd(0, ctx.transfer_floppy)
    e.step(1000)
    for name in ("CONFIG.SYS", "AUTOEXEC.BAT"):
        e.line(f"COPY A:\\{name} C:\\", after_ms=1500)
        e.wait_any([PROMPT_A], 60000)
    apply_extras(e)
    e.shot("installed")


def verify_classic(e, ctx, version_re, extras):
    from lib import dosextras
    e.fdd(0, None)
    e.cmd("reset hard")
    e.wait_any([PROMPT_C], 600000)
    e.step(2000)
    dosextras.check_boot(e, ctx.target, e.screen_text(), running=ctx.preset, **extras)
    e.line("VER", after_ms=2000)
    e.wait_any([version_re], 60000)
