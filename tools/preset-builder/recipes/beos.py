"""BeOS 5 Personal Edition, from the bootable "PE Max Edition 2.1" CD (archive.org item in
manifest.json, id beos).

The CD is a container: the BFS volume the installer runs from (BeOS5PEMaxEditionV21.img) is
mounted as the CD, and the machine boots the boot floppy BEOSP4.IMG, taken out of
floppyP4.img (a small ISO) at build time.

BeOS needs a mouse, so this drives the installer with lib/pointer.py and reads the screen with
lib/beosgui.py:
  the license (Enter agrees); Installer > More options, packages: no QuickStrip demo (it opens
  a nag window at every boot), the original GIF Translator instead of 1.3 (with 1.3 Tracker
  crashes on a Pentium MMX, as the CD's Readme1st.txt warns for CPUs before the Pentium II);
  Setup partitions... (DriveSetup): an
  Intel partition map with one active BeOS partition of the whole disk, initialized as Be File
  System "BeOS" and mounted; Begin; no Be boot manager.
The first boot's Deskbar can die of a segment violation while Max Edition's first-boot scripts
run (on the Celeron as well): desktop(first_boot=True) dismisses it and resets once; the next
boot is clean.
Then, from a Terminal on the installed system: the Network settings (the NE2000 PCI card, DHCP,
host name pc86box; vm_shape gives the machine an ne2kpci, BeOS has no PCnet driver), and no
fortune alert or MemoChip at startup.

Machines without CMOV (anything before the Pentium Pro, here the Pentium MMX presets): some
Max Edition files are built for the P6 (the PNG and GFL translators and their libpng and
libgfl, found with objdump), and Tracker and the Deskbar load every translator, so both crash
there. Those four files are moved to ~/config/disabled-p5 (R5's own PNG translator takes over),
and as Tracker can't be used to get a Terminal before that, such presets are installed on a
donor (an Abit BP6 with a Celeron) and the disk is then checked on the preset itself.
"""
import hashlib
import os
import re
import subprocess

from lib import beosgui as G
from lib.emu import EmuError, wait_ocr

OS_ID = "beos"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "beos"
CD = "BeOS5PEMaxEditionV21.img"
BOOT = ("floppyP4.img", "BEOSP4.IMG", "2b329c9f6e1de4651858f9b82fc31c85")
HOST = "pc86box"
P6 = ("pentiumpro", "pentium2", "celeron")      # CPU families with CMOV
DONOR = dict(machine="bp6", cpu=["celeron_mendocino", 433333333])
CRASH = r"has\s*encountered\s*an\s*error|will\s*terminate\s*the\s*application"

# The installer's package list, on a 640x480 screen; the window is centred on the screen, so
# on a larger one (the Voodoo3 starts at 1024x768) everything moves by half the difference.
LIST = (165, 236, 458, 334)
CHECKBOX_X = 181
SIZE_X = 395               # the sizes' column starts right of this (labels end before it)
SCROLL_DOWN = (466, 258)


def centred(d, x, y):
    w, h = d.size()
    return x + (w - 640) // 2, y + (h - 480) // 2


def list_box(d):
    x0, y0 = centred(d, LIST[0], LIST[1])
    x1, y1 = centred(d, LIST[2], LIST[3])
    return x0, y0, x1, y1


NETWORK = """GLOBAL:
\tHOSTNAME = {host}
\tUSERNAME =
\tPROTOCOLS =
\tPASSWORD =
\tFTP_ENABLED = 0
\tIP_FORWARD = 0
\tDNS_ENABLED = 1
\tTELNETD_ENABLED = 0
\tDNS_DOMAIN =
\tDNS_PRIMARY = 10.0.2.3
\tDNS_SECONDARY =
\tROUTER = 10.0.2.2
\tVERSION = V1.00
\tINTERFACES = interface0
interface0:
\tDEVICECONFIG = etherpci
\tDEVICELINK = /dev/net/etherpci/0
\tDEVICETYPE = ETHERNET
\tIPADDRESS = 10.0.2.15
\tNETMASK = 255.255.255.0
\tPRETTYNAME = NE2000 compatible PCI (1)
\tENABLED = 1
\tDHCP = 1
"""
CMOV_FILES = ["~/config/add-ons/Translators/PNGTranslator", "~/config/add-ons/Translators/GFLTranslator",
              "~/config/lib/libpng.so", "~/config/lib/libgfl.so.1.70"]


def has_cmov(preset):
    return preset["cpu"][0].startswith(P6)


def vm_shape(preset):
    shape = dict(preset=dict(net="ne2kpci"))
    if not has_cmov(preset):
        shape["install_on"] = DONOR
    return shape


def boot_floppy(ctx):
    src = os.path.join(ctx.media, BOOT[0])
    out = os.path.join(ctx.vmdir, BOOT[1])
    data = subprocess.run(["7z", "e", "-so", src, BOOT[1]], capture_output=True, check=True).stdout
    if hashlib.md5(data).hexdigest() != BOOT[2]:
        raise RuntimeError(f"{BOOT[1]} from {src} doesn't match its md5 {BOOT[2]}")
    open(out, "wb").write(data)
    return out


# --- the installer ---------------------------------------------------------------------------

def click_word(d, pattern, box=None, pick=min, dx=0, dy=0, tries=6, label=None):
    """Click a word on the screen (pick chooses among matches by (y, x)); returns its (x, y)."""
    for _ in range(tries):
        hits = [(y, x, left) for t, x, y, left in G.words(d.e, box) if re.fullmatch(pattern, t, re.I)]
        if hits:
            y, x, left = pick(hits)
            d.p.click(int(x + dx), int(y + dy))
            return int(x), int(y)
        d.p.nudge(40, 30)                       # the pointer may be covering it
        d.e.step(1500)
    d.e.shot(f"no-{label or 'word'}")
    raise RuntimeError(f"BeOS: no {pattern!r} on the screen")


def wait_word(e, pattern, timeout_ms, box=None, label="word"):
    waited = 0
    while waited < timeout_ms:
        if G.find(e, pattern, box, tries=1):
            return
        e.step(3000)
        waited += 3000
    e.shot(f"{label}-timeout")
    raise RuntimeError(f"BeOS: waited {timeout_ms} ms for {pattern!r}")


def list_rows(d):
    """[(y, label)] of the package list's visible rows: the words left to right, without the
    checkbox (OCR reads it as a mark like "[x") and the size column (read as "67.0 KB!",
    "B83.0 KB"...: words starting right of SIZE_X are left out)."""
    size_x = centred(d, SIZE_X, 0)[0]
    found = sorted((y, left, t) for t, x, y, left in G.words(d.e, list_box(d)) if left < size_x)
    rows = []
    for y, left, t in found:
        if rows and abs(y - rows[-1][0]) <= 5:
            rows[-1][1].append((left, t))
        else:
            rows.append((y, [(left, t)]))
    out = []
    for y, parts in rows:
        words = [t for left, t in sorted(parts) if not (len(t) <= 3 and not re.search(r"[A-Za-z]{2}|\d", t))]
        label = re.sub(r"[\s|\]\[_~;!-]*$", "", " ".join(words))
        out.append((y, label))
    return out


def ticked(d, y):
    """The checkbox of the row at y has its mark: dark pixels inside its frame (the mark is
    blue in colour, dark grey on a greyscale screen such as the Millennium's)."""
    f = d.p.frame()
    cx = centred(d, CHECKBOX_X, 0)[0]
    inner = f[int(y) - 3:int(y) + 4, cx - 3:cx + 4].astype(int).mean(2)
    return (inner < 128).sum() > 4


def set_package(d, pattern, on):
    """Scroll the package list down to the row whose label matches pattern, and tick or untick
    it. The list scrolls only one way: call in the list's order."""
    box = list_box(d)
    cx = centred(d, CHECKBOX_X, 0)[0]
    for _ in range(150):
        for y, label in list_rows(d):
            if re.fullmatch(pattern, label, re.I) and box[1] + 8 < y < box[3] - 8:
                if ticked(d, y) != on:
                    d.p.move_to(cx, int(y), tries=20, within=3, strict=True)
                    d.p.press()
                    d.p.nudge(0, 120)           # off the checkbox, which its outline would fill
                    d.e.step(500)
                    if ticked(d, y) != on:
                        raise RuntimeError(f"BeOS installer: {label!r} didn't change")
                d.e.log(f"  package {label}: {'on' if on else 'off'}")
                return
        d.p.click(*centred(d, *SCROLL_DOWN))
        d.e.step(200)
    raise RuntimeError(f"BeOS installer: no package {pattern!r}")


def menu_path(d, sx, sy, steps):
    """Follow DriveSetup's menu from its title at (sx, sy): steps are (row, 0) in the menu, then
    (row, 0) in each submenu. Widths from the start of each menu's labels to its arrows: the
    Setup menu, then Initialize's BeOS submenu."""
    e, p = d.e, d.p
    x, y = sx - 5, sy + 21                      # the first item of the open menu
    widths = [135, 70, 140]
    for i, (row, _) in enumerate(steps):
        y = y + 17 * row
        p.move_to(x, y, open_loop=False)
        e.step(900)
        if i == len(steps) - 1:
            p.press()
            return
        nx = x + widths[i] - 20                 # along the row to the arrow, then into the submenu
        p.move_to(nx, y, open_loop=False)
        e.step(500)
        x = nx + 40
        p.move_to(x, y, open_loop=False)
        e.step(900)


def drive_setup(d, open_it=True):
    """DriveSetup: one active BeOS partition of the whole first IDE disk, as BFS "BeOS"."""
    e, p = d.e, d.p
    if open_it:
        click_word(d, r"partition\S*", label="setup-partitions")   # "partitions...", "partition:"
    # The device list: /dev/disk/floppy, /dev/disk/ide/ata/0/master/0/raw, the CD. OCR reads
    # those small names badly, so the rows are found by their icons (dark outlines in a band
    # at the left; DriveSetup opens at the same place at any screen size): once there are
    # three, the disk is the second.
    waited = 0
    while True:
        band = (d.p.frame()[60:130, 16:38].astype(int).mean(2) < 90).any(1)
        icons, run = [], []
        for y, dark in enumerate(band, 60):
            if dark:
                run.append(y)
            elif run:
                icons.append(sum(run) / len(run))
                run = []
        if len(icons) >= 3:
            break
        if waited >= 60000:
            e.shot("no-devices")
            raise RuntimeError("BeOS: DriveSetup lists no disks")
        e.step(3000)
        waited += 3000
    hd = (78, int(icons[1]))
    p.click(*hd)
    e.step(800)
    # Setup > Partition > intel... The menus by position from the Setup title: their items are
    # 17 pixels apart, a submenu opens level with its item, and OCR misses highlighted labels.
    sx, sy = click_word(d, r"Setup", (0, 20, 640, 45), label="setup-menu")
    e.step(1000)
    menu_path(d, sx, sy, [(1, 0), (1, 1)])      # Partition (2nd), then intel... (2nd: apple, intel)
    # The partition map opens at the top left at any screen size; OCR of the whole screen
    # misses its small words on a large one, so they are read in its window.
    pmap = (130, 0, 490, 480)
    wait_word(e, r"Layout", 20000, box=pmap, label="partition-map")
    # Layout: 100%; Partition 1: BeOS, active
    lx, ly = click_word(d, r"Layout", pmap, label="layout")
    e.step(1000)
    # "1 100% Partition": the popup opens with its first item over the button (highlighted
    # and under the pointer, so OCR can't read it)
    p.click(lx + 30, ly)
    e.step(1000)
    click_word(d, r"Empty", pmap, label="type-popup")             # the topmost: Partition 1's
    e.step(1500)
    click_word(d, r"Be[O0]S", pmap, pick=min, label="type-beos")     # first in the list
    e.step(1000)
    act = click_word(d, r"Active", pmap, dx=-26, label="active")  # its checkbox is left of the word
    e.step(800)
    click_word(d, r"Cancel", pmap, dx=79, label="map-ok")   # OK, right of Cancel (OCR misses
                                                             # the default button's label)
    e.step(2000)
    click_word(d, r"Proceed", label="proceed")
    e.step(4000)
    # The disk's partitions: open the row, select the BeOS one, Initialize > BeOS > Be File System
    p.click(12, hd[1])
    e.step(1500)
    click_word(d, r"Be[O0]S", (200, hd[1] - 6, 330, hd[1] + 12), label="beos-partition")
    e.step(800)
    sx, sy = click_word(d, r"Setup", (0, 20, 640, 45), label="setup-menu2")
    e.step(1000)
    menu_path(d, sx, sy, [(2, 0), (0, 0), (0, 0)])     # Initialize > BeOS > Be File System...
    wait_word(e, r"Volume", 20000, label="bfs-dialog")
    # Volume name: "untitled" -> BeOS (Backspace: Shift+Home types a 7 there)
    # the field right of its label (the lowest "Name": DriveSetup has a Volume Name column)
    nx, ny = click_word(d, r"Name", pick=max, dx=90, label="volume-name")
    e.press("end")
    for _ in range(12):
        e.press("backspace", after_ms=60)
    e.type("BeOS")
    e.step(500)
    p.click(nx + 139, ny + 31)                  # Initialize: OCR mangles the framed buttons
    e.step(2000)
    click_word(d, r"Initialize", pick=lambda h: min(h, key=lambda w: w[0]), label="initialize-confirm")
    wait_word(e, r"mount", 120000, label="mount-question")
    # Mount, the default button right of No (OCR misses the default button's label)
    click_word(d, r"No", (0, 60, 700, 260), dx=80, label="mount")
    e.step(4000)
    e.press("alt", "w")                         # close DriveSetup
    e.step(3000)


def install(e, ctx):
    e.fdd(0, boot_floppy(ctx))
    e.cd(0, os.path.join(ctx.media, CD))
    ctx.bios_setup(e)
    d = G.Desktop(e)
    wait_ocr(e, r"License|LICENSE|Agree|AGREE", 300000, label="license")
    e.step(2000)
    e.press("enter")                            # Agree
    wait_word(e, r"Installer|Begin", 120000, label="installer")
    e.step(3000)
    # More options: its triangle, 14 pixels left of the label (the label itself doesn't open
    # it); a small target, so a pixel either side if it didn't open.
    wait_word(e, r"More", 20000, label="more-options")
    for off in (14, 12, 16, 14):
        mx, my, left = G.find(e, r"More")
        d.p.click(left - off, my)
        e.step(2500)
        if G.find(e, r"Fewer|Development", tries=3):     # the pointer may cover "Fewer"
            break
    else:
        e.shot("options-closed")
        raise RuntimeError("BeOS installer: More options didn't open")
    set_package(d, r"QuickStrip.*", False)
    set_package(d, r"Gif\s*Translator", True)
    set_package(d, r"Gif\s*Translator\s*1\.3", False)
    drive_setup(d)
    wait_word(e, r"System\]", 30000, label="onto")         # Onto: BeOS - 1.9 GB [Be File System]
    click_word(d, r"Begin", pick=max, label="begin")   # the button, not "Press the Begin button"
    wait_ocr(e, r"expand\s*all\s*installed", 3600000, label="copying")
    e.press("enter")
    wait_ocr(e, r"Installation\s*finished", 3600000, label="expanding")
    e.press("enter")
    wait_ocr(e, r"boot\s*manager", 120000, label="boot-manager")
    e.press("enter")                            # No (the default)
    e.step(5000)
    from lib.win9xsetup import power_on
    power_on(e)
    desktop(e, d, first_boot=True)
    configure(e, d, ctx)


# --- the installed system --------------------------------------------------------------------

def desktop(e, d, timeout_ms=300000, first_boot=False):
    """Wait for Tracker and the Deskbar, then for nothing else to pop up; the fortune alert of
    a first boot (before configure() takes it out) is answered.

    first_boot: the Deskbar of MAX Edition's first boot can die of a segment violation (seen
    on a Celeron as on a Pentium MMX), while that boot's scripts run; the next boot is clean.
    There the alert is dismissed and the machine reset, once."""
    w, h = 640, 480
    waited = 0
    while waited < timeout_ms:
        w, h = d.size()
        if G.find(e, r"Tracker", (40, h - 24, 260, h), tries=1):
            break
        if first_boot and re.search(CRASH, " ".join(e.ocr_text().split())):
            e.shot("first-boot-crash")
            e.log("  first boot: the Deskbar crashed; dismissing it and starting again")
            click_word(d, r"OK", label="crash-ok")
            e.step(5000)
            e.cmd("reset hard")
            return desktop(e, d, timeout_ms)
        e.step(5000)
        waited += 5000
    else:
        e.shot("desktop-timeout")
        raise RuntimeError("BeOS: no Deskbar")
    e.step(15000)
    text = " ".join(e.ocr_text().split())
    if re.search(CRASH, text):
        e.shot("crash")
        raise RuntimeError(f"BeOS: an application crashed at startup: {text[:300]}")


def configure(e, d, ctx):
    target = getattr(ctx, "target", ctx.preset)
    # A first boot's fortune alert: its OK has the focus.
    if re.search(r"\bOK\b", " ".join(e.ocr_text().split())):
        e.press("enter")
        e.step(2000)
    d.terminal()
    net = NETWORK.format(host=HOST).replace("\t", "\\t").replace("\n", "\\n")
    lines = [
        "rm -f ~/config/be/Startup/MemoChip",
        "grep -v fortune ~/config/boot/UserBootscript > /tmp/ub && cp /tmp/ub ~/config/boot/UserBootscript",
        "mkdir -p ~/config/settings && printf '" + net + "' > ~/config/settings/network",
    ]
    if not has_cmov(target):
        lines.append("mkdir -p ~/config/disabled-p5 && mv " + " ".join(CMOV_FILES) + " ~/config/disabled-p5/")
    for line in lines:
        G.run(e, line, 2500)
    # The settings file is there (its first lines on the screen), and the shell got this far:
    # a number, which OCR reads better than a word.
    G.run(e, "clear; ls ~/config/disabled-p5; head -3 ~/config/settings/network; echo SET $((4000 + 242))", 3000)
    wait_ocr(e, r"4242", 20000, label="configured")
    shutdown(e)


def shutdown(e):
    """shutdown in the Terminal: BeOS powers the machine off (APM), and 86Box exits."""
    try:
        G.run(e, "sync; shutdown", 1000)
        d = G.Desktop(e)
        for n in range(60):
            e.step(2000)
            # An app that won't quit (the first boot's fortune alert, behind other windows):
            # Shutdown Status offers to kill it.
            if n % 5 == 4 and G.find(e, r"Kill", tries=1):
                e.log("  shutdown: an application didn't quit; killing it")
                click_word(d, r"Kill", label="kill-app")
    except EmuError as err:
        if "closed the socket" not in str(err):
            raise
        e.log("  shutdown: the machine powered off")
        if e.proc is not None:
            e.proc.wait(timeout=60)
        e.close()
        return
    e.shot("shutdown-timeout")
    raise RuntimeError("BeOS: shutdown didn't power the machine off")


def check(e, ctx, net):
    from lib.win9xsetup import power_on
    d = G.Desktop(e)
    power_on(e)
    desktop(e, d)
    if net:
        d.terminal()
        G.run(e, "clear; ping -c 3 10.0.2.2", 12000)
        text = " ".join(e.ocr_text().split())
        if not re.search(r"bytes\s*from\s*10\.0\.2\.2", text):
            e.shot("no-ping")
            raise RuntimeError(f"BeOS: no ping reply from 10.0.2.2: {text[:300]}")
        e.log("  network: ping replies from 10.0.2.2")
        shutdown(e)
    else:
        d.terminal()
        shutdown(e)


def verify(e, ctx):
    """On the machine it was installed on (a donor, for presets without CMOV: the network check
    is left to verify_target, on the preset itself)."""
    check(e, ctx, net=not getattr(ctx, "target", None) or has_cmov(ctx.target))
    check(e, ctx, net=False)


def verify_target(e, ctx):
    check(e, ctx, net=True)
    check(e, ctx, net=False)
