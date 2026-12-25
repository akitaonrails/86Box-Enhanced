"""OS/2 Warp 3 (red, 8.162, English) from its CD and the Installation diskette and Diskette 1
that come with it (archive.org item in manifest.json, id os2-warp3: INSTALL.DSK and DISK1.DSK in
the CD's zip, fetched as 1-install.img and 2-disk1.img; archive.org's separate Warp 3 diskettes
are Warp Connect's, whose installer stops with "SYSINST2.EXE failed to return the target drive"
on this CD).

lib/os2setup.py does the text-mode part. The graphical part keeps the detected hardware (VGA,
the sound card), no printer, the default multimedia settings. At the first boot "Using OS/2"
(the tutorial) opens once; F3 closes it.

No network: Warp 3 has only the Internet Access Kit (dial-up); LAN TCP/IP came with Warp Connect.
"""
import os
import shutil

from lib import os2setup, win9xsetup
from lib.emu import wait_ocr

OS_ID = "os2-warp3"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "os2-warp3"
DISKS = ["1-install.img", "2-disk1.img"]


def enter(e):
    e.press("enter", after_ms=0)


def install(e, ctx):
    disks = []
    for name in DISKS:
        disks.append(os.path.join(ctx.vmdir, name))
        shutil.copy(os.path.join(ctx.media, name), disks[-1])
    e.fdd(0, disks[0])
    e.cd(0, os.path.join(ctx.media, "os2cdrom.iso"))
    ctx.bios_setup(e)
    os2setup.text_mode(e, disks)
    os2setup.answer_pages(e, [
        (r"System\s*Configuration", "config", enter),
        (r"System\s*Default\s*Printer", "printer", enter),
        (r"Multimedia\s*Device\s*Settings", "multimedia", enter),
        (r"Installation\s*is\s*complete", "complete", enter),     # OK: shut down
    ], until=os2setup.SAFE)
    e.log("  setup: shut down")
    win9xsetup.power_on(e)
    wait_ocr(e, r"Using\s*OS/2|Introducing", 900000, "tutorial")
    e.step(10000)
    e.press("f3", after_ms=10000)
    e.shot("first-desktop")
    os2setup.shutdown(e)


def verify(e, ctx):
    os2setup.verify(e, r"Lockup|Shut\s*down|Window\s*list|OS/2\s*System",
                    r"Using\s*OS/2|Introducing|CHKDSK|error")
