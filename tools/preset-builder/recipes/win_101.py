"""Windows 1.01 on the preset's DOS master, from its five 360 KB disks (archive.org item in
manifest.json, id win-101), in C:\\WINDOWS.

Setup reads every disk from A: itself (copying them to the hard disk first doesn't help), so this
answers its text screens and swaps the disk it names ("Put the Build disk into drive A:"): a hard
disk install, the preset's mouse and display by their number in Setup's lists, no printer.
Windows 1.01 only starts from its own folder ("Cannot find Windows startup files" from anywhere
else), so AUTOEXEC.BAT gets CD \\WINDOWS and WIN. The network is the base master's DOS one.
"""
import glob
import os
import re

from lib import dosextras, win2setup, win3setup
from lib.win9xsetup import text_steps

OS_ID = "win-101"
DISK_MB = None            # the base's disk
MEDIA = "win-101"
TRANSFER = "floppy"

DISK_NAMES = {"Setup": "DISK1", "Build": "DISK2", "Utilities": "DISK3",
              "Desktop Applications": "DISK4", "Microsoft Write Program": "DISK5"}
DISPLAYS = {"cga": r"IBM \(or compatible\) Color", "hercules": r"Hercules", "mda": r"Hercules",
            "ega": r"EGA \(more than 64K\)"}
INTERNAL = {"m24": r"IBM \(or compatible\) Color"}      # its 640x400 video runs CGA software


def base_for(preset):
    return win3setup.base_for(preset)


def transfer(preset, tdir):
    open(os.path.join(tdir, "WIN.ADD"), "wb").write(b"CD \\WINDOWS\r\nWIN\r\n")


def display(preset):
    card = preset["video"].split(":")[0]
    return INTERNAL[preset["machine"]] if card == "internal" else DISPLAYS[card]


def mouse(preset):
    return r"Microsoft Mouse" if "Serial" in win2setup.mouse(preset) else r"No pointing device"


def number(label):
    """Type the number of the list entry matching label, in place of Setup's default."""
    def act(e, m):
        n = re.search(r"(\d+):\s*" + label, e.screen_text()).group(1)
        e.press("backspace", after_ms=300)
        e.type(n)
        e.press("enter", after_ms=6000)
    return act


def install(e, ctx):
    disks = {os.path.basename(d)[:5]: d for d in glob.glob(os.path.join(ctx.media, "*", "DISK*.IMG"))}
    if sorted(disks) != sorted(DISK_NAMES.values()):
        raise RuntimeError(f"expected the 5 Windows 1.01 disks in {ctx.media}, found {disks}")

    def insert(e, m):
        e.fdd(0, disks[DISK_NAMES[" ".join(m.group(1).split())]])
        e.step(1500)
        e.type("c")
        e.step(5000)

    e.wait_any([r"C:\\>\s*$"], 300000)
    e.fdd(0, disks["DISK1"])
    e.step(1500)
    e.line("A:", after_ms=1000)
    e.line("SETUP", after_ms=8000)
    def key(k):
        def act(em, m):
            em.type(k)
            em.step(5000)
        return act

    text_steps(e, [
        (r"Put the ([A-Za-z ]+?) disk\s+into drive A:", insert),
        (r"Setup prepares Microsoft Windows[\s\S]*Continue\s+C", key("c")),
        (r"Setup on a hard disk\s+H", key("h")),
        (r"\[C:\\WINDOWS\s", lambda em, m: em.press("enter", after_ms=8000)),
        (r"You need to know the following[\s\S]*Continue\s+C", key("c")),
        (r"pointing device:\s*\d", number(mouse(ctx.preset))),
        (r"graphics adapter:\s*\d", number(display(ctx.preset))),
        (r"set up a printer/plotter\?", key("n")),
    ], 3600000, done=lambda s: re.search(r"Microsoft Windows is set up[\s\S]*C:\\WINDOWS>\s*$", s))
    e.fdd(0, None)
    e.line("C:", after_ms=500)
    e.line("CD \\", after_ms=1000)
    e.fdd(0, ctx.transfer_floppy)
    e.step(1000)
    dosextras.append(e, "AUTOEXEC.BAT", "A:\\WIN.ADD")
    e.fdd(0, None)


def verify(e, ctx):
    win2setup.verify(e)
