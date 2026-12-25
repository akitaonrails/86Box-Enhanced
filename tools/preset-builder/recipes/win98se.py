"""Windows 98 Second Edition (4.10.2222 A) from its CD (archive.org item in manifest.json, id
win98se), unattended with MSBATCH.INF (lib/win9xsetup.py).

The startup floppy is the Windows 95 OSR2 one (manifest id win95): DOS 7.1 with FAT32 FDISK and
FORMAT and the CD on R:. The CD's own El Torito image is no startup disk: it has no FORMAT and
only starts Setup, with its own options. The product key is the first line of the item's
CdKey.txt.
"""
import glob
import os

from lib import win9xdrivers, config, win9xsetup

OS_ID = "win98se"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "win98se"
BOOT = os.path.join(config.MEDIA, "win95", "boot.img")
# The Welcome screen starts from this Run value, which its "Show this screen each time" box
# deletes. REGEDIT4 files can't delete a value; Windows Script Host, part of Windows 98, can.
NO_WELCOME = ('CreateObject("WScript.Shell").RegDelete '
              '"HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\\Welcome"\n')


def install(e, ctx):
    ctx.iso = glob.glob(os.path.join(ctx.media, "*.iso"))[0]
    key = open(os.path.join(ctx.media, "CdKey.txt")).readline().strip()
    win9xsetup.install(e, ctx, BOOT, "WIN98",
                       {"MSBATCH.INF": win9xsetup.msbatch(key), "BUILDER.REG": win9xsetup.BUILDER_REG,
                        "NOWELCOM.VBS": NO_WELCOME},
                       switches="/IS /IW", name_filled=True,
                       after=[r"wscript C:\WIN98\NOWELCOM.VBS"], answers=[
        (r"provide computer", win9xsetup.identify),
        (r"Add Printer Wizard", lambda em, text: em.press("esc", after_ms=3000)),
        # The first start's wizard pages, should the answer file leave any to ask: each is
        # filled in from it, and Next/Finish is the default button.
        (r"License Agreement", lambda em, text: (em.press("alt", "a", after_ms=1000),
                                                 em.press("enter", after_ms=5000))),
        (r"User Information|Product Key|Start Wizard", lambda em, text: em.press("enter", after_ms=5000)),
        # At the first logon Windows installs the Plug and Play Monitor from its own MONITOR.INF:
        # Next on each page of the Add New Hardware Wizard, and Finish.
        (r"Hard\w* Wizard|searches for new drivers|best driver for your device|driver file search|"
         r"finished installing the software|(?i:Hard\w*\s*Wi\w*ard|Hordw\w*|Add\s*New\s*Hard|search\w*\s*for\s*(new|the\s*best)\s*dri|finished\s*instal)", lambda em, text: em.press("enter", after_ms=5000)),
    ])


def verify(e, ctx):
    win9xsetup.verify(e)


vm_shape = win9xsetup.vm_shape
check_disk = win9xdrivers.check_display
