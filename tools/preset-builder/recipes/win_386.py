"""Windows/386 2.11 on the preset's MS-DOS 3.30 master, from its seven 720 KB disks
(archive.org item in manifest.json, id win-386), in C:\\WIN386.

Setup (lib/win2setup.py) is Windows 2.03's with Windows/386's own computer list (the Compaq
Deskpro 386 is "COMPAQ 80386-Based"); it detects the display, keyboard and mouse itself. It is
told to leave AUTOEXEC.BAT alone, and no Memset. Windows/386 needs the high memory area free:
on DOS 5 with DOS=HIGH it stops with "High memory area in use", so its base is the period's
DOS 3.30, which has no HIMEM.
"""
import glob
import os

from lib import win2setup, win3setup
from lib.win2setup import pick

OS_ID = "win-386"
DISK_MB = None            # the base's disk
MEDIA = "win-386"
TRANSFER = "floppy"
BASE = "msdos-330"
COMPUTERS = {"deskpro386": r"COMPAQ 80386-Based"}


def transfer(preset, tdir):
    win2setup.transfer(tdir, folder="WIN386", start="WIN386")


def install(e, ctx):
    disks = sorted(glob.glob(os.path.join(ctx.media, "*.img")))
    if len(disks) != 7:
        raise RuntimeError(f"expected the 7 Windows/386 disks in {ctx.media}, found {disks}")
    win3setup.copy_disks(e, disks, win3setup.drive_for_35(ctx.fdds))
    e.line("C:", after_ms=500)
    e.line("CD \\WININST", after_ms=1000)
    e.line("SETUP", after_ms=5000)
    e.wait_text("Continue Setup", 120000)
    e.press("enter", after_ms=4000)
    e.wait_text("C:\\WIN386", 60000)
    e.press("enter", after_ms=4000)
    pick(e, COMPUTERS[ctx.preset["machine"]])
    e.log("  " + " ".join(e.screen_text().split())[:300])
    pick(e, r"No Change")
    e.wait_text("Install a printer or plotter", 1800000)
    e.type("c")
    e.step(4000)
    pick(e, r"United States")
    e.wait_text("No modification to AUTOEXEC.BAT", 120000)
    e.type("n")
    e.step(4000)
    e.wait_text("Press any key to continue Setup", 60000)
    e.press("enter", after_ms=4000)
    e.wait_text("Continue without running Memset", 60000)
    e.type("c")
    e.step(5000)
    e.wait_any([r"COMPLETED SUCCESSFULLY[\s\S]*C:\\WIN386>\s*$"], 120000)
    win2setup.finish(e, ctx)


def verify(e, ctx):
    win2setup.verify(e)
