"""Windows 2.03 on the preset's DOS master, from its five 720 KB disks (archive.org item in
manifest.json, id win-203), or its nine 360 KB ones (id win-203-525) where the preset has only
5.25-inch drives.

Setup is a text-mode program of lists: every disk is copied to C:\\WININST first (so it never asks
for one), then its screens are answered: a hard disk install in C:\\WINDOWS, an IBM PC/AT
compatible, the preset's display (lib/win2setup.DISPLAYS), US keyboard, the preset's mouse, no printer,
United States, no README. Setup leaves CONFIG.SYS and AUTOEXEC.BAT alone; the builder adds
C:\\WINDOWS to the PATH and WIN to AUTOEXEC.BAT. The network is the base master's DOS one.
"""
import glob
import os

from lib import config, win2setup, win3setup
from lib.win2setup import pick

OS_ID = "win-203"
DISK_MB = None            # the base's disk
MEDIA = "win-203"
TRANSFER = "floppy"


def base_for(preset):
    return win3setup.base_for(preset)


def transfer(preset, tdir):
    win2setup.transfer(tdir)


def install_disks(ctx):
    """The 720 KB set and the 3.5-inch drive, or, on a machine with only 5.25-inch drives
    (Amstrad PC1640), the 360 KB set (manifest id win-203-525) and A:."""
    if any(t and t.startswith("35") for t in ctx.fdds):
        disks, want = sorted(glob.glob(os.path.join(ctx.media, "*", "*", "D*.img"))), 5
        drive = win3setup.drive_for_35(ctx.fdds)
    else:
        disks, want, drive = sorted(glob.glob(os.path.join(config.MEDIA, "win-203-525", "D*.img"))), 9, 0
    if len(disks) != want:
        raise RuntimeError(f"expected {want} Windows 2.03 disks, found {disks}")
    return disks, drive


def install(e, ctx):
    disks, drive = install_disks(ctx)
    win3setup.copy_disks(e, disks, drive)
    e.line("C:", after_ms=500)
    e.line("CD \\WININST", after_ms=1000)
    e.line("SETUP", after_ms=5000)
    e.wait_text("Continue Setup", 120000)
    e.press("enter", after_ms=4000)
    e.wait_text("Install on a hard disk", 60000)
    e.type("h")
    e.step(4000)
    e.wait_text("C:\\WINDOWS", 60000)
    e.press("enter", after_ms=4000)
    pick(e, r"IBM PC, XT, AT")
    pick(e, win2setup.display(ctx.preset))
    pick(e, r"US keyboard")
    pick(e, win2setup.mouse(ctx.preset))
    e.log("  " + " ".join(e.screen_text().split())[:300])
    pick(e, r"No Change")
    e.wait_text("Install a printer or plotter", 1800000)
    e.type("c")
    e.step(4000)
    pick(e, r"United States")
    e.wait_text("Finish Setup", 120000)
    e.type("f")
    e.step(5000)
    e.wait_any([r"Windows is now installed[\s\S]*C:\\WINDOWS>\s*$"], 120000)
    win2setup.finish(e, ctx)


def verify(e, ctx):
    win2setup.verify(e)
