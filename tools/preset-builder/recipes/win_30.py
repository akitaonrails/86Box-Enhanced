"""Windows 3.0 on the preset's DOS master, from the seven 720 KB disks (archive.org item in
manifest.json, id win-30).

Windows 3.0's Setup has no batch mode (that came with 3.1), so this answers its screens: the
DOS-mode part takes its own detection (machine, display, mouse, keyboard), and the graphical part
skips printers, the application search and the README. Its changes to CONFIG.SYS and
AUTOEXEC.BAT are undone from the .OLD copies it keeps (its dialog's radio buttons ignore the
keyboard): it puts its older HIMEM (2.6) in place of DOS's, a SMARTDRV.SYS next to the base's
SMARTDRV.EXE and a MOUSE.SYS next to CTMOUSE, and the base master already loads all three. The builder then adds C:\\WINDOWS to the PATH and WIN to AUTOEXEC.BAT.

Windows 3.0 has no TCP/IP of its own: the network is the base master's packet driver and mTCP,
which stay in AUTOEXEC.BAT for DOS programs.
"""
import glob
import os

from lib import dosextras, win3setup
from lib.emu import wait_ocr

OS_ID = "win-30"
DISK_MB = None            # the base's disk
MEDIA = "win-30"
TRANSFER = "floppy"


def base_for(preset):
    return win3setup.base_for(preset)


def transfer(preset, tdir):
    open(os.path.join(tdir, "WIN.ADD"), "wb").write(b"PATH %PATH%;C:\\WINDOWS\r\nWIN\r\n")


def install(e, ctx):
    disks = sorted(glob.glob(os.path.join(ctx.media, "*", "DISK0*.IMG")))
    if len(disks) != 7:
        raise RuntimeError(f"expected the 7 Windows 3.0 disks in {ctx.media}, found {disks}")
    win3setup.copy_disks(e, disks, win3setup.drive_for_35(ctx.fdds))
    e.line("C:", after_ms=500)
    e.line("CD \\WININST", after_ms=1000)
    e.line("SETUP", after_ms=5000)
    e.wait_text("To install Windows on your computer now, press ENTER", 120000)
    e.press("enter", after_ms=3000)
    e.wait_text("C:\\WINDOWS", 60000)
    e.press("enter", after_ms=3000)
    e.wait_text("No Changes:", 120000)
    e.log("  " + " ".join((e.screen_text() or "").split())[:400])
    # A slow machine (a 286) is still busy drawing the list and drops a key pressed too soon.
    for _ in range(10):
        e.press("enter", after_ms=5000)
        if "No Changes:" not in (e.screen_text() or ""):
            break
    # The graphical part.
    wait_ocr(e, r"Set up Printers|Read On.?line", 600000, "setup")
    e.shot("options")
    for k in ("p", "a", "d"):                  # untick the three check boxes
        e.press("alt", k, after_ms=600)
    e.press("enter", after_ms=5000)            # Continue (the default button)
    # Radio buttons don't take arrow keys here: let Setup make its changes, then put back the
    # originals it saved as .OLD.
    wait_ocr(e, r"modify your CONFIG|modifications later", 1800000, "setup")
    e.press("enter", after_ms=8000)            # Continue, "make all modifications"
    wait_ocr(e, r"backed up as|AUTOEXEC.OLD", 120000, "setup")
    e.press("enter", after_ms=5000)            # OK
    wait_ocr(e, r"Windows 3.0 is now installed|Return to DOS", 600000, "setup")
    e.shot("setup-done")
    e.press("alt", "d", after_ms=8000)         # Return to DOS
    e.wait_any([r"C:\\[A-Z0-9\\]*>\s*$"], 60000)
    win3setup.remove_wininst(e)
    for cmd in ("DEL C:\\CONFIG.SYS", "REN C:\\CONFIG.OLD CONFIG.SYS", "DEL C:\\AUTOEXEC.BAT",
                "REN C:\\AUTOEXEC.OLD AUTOEXEC.BAT", "DEL C:\\HIMEM.SYS"):
        e.line(cmd, after_ms=1500)
        e.wait_any([r"C:\\>\s*$"], 60000)
    e.fdd(0, ctx.transfer_floppy)
    e.step(1000)
    dosextras.append(e, "AUTOEXEC.BAT", "A:\\WIN.ADD")
    e.fdd(0, None)


def verify(e, ctx):
    win3setup.verify(e, ctx)
