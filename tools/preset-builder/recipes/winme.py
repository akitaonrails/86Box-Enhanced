"""Windows Me (4.90.3000) from its retail CD (archive.org item in manifest.json, id winme),
unattended with MSBATCH.INF (lib/win9xsetup.py), the same way as Windows 98 SE.

The startup floppy is the Windows 95 OSR2 one (manifest id win95): DOS 7.1 with FAT32 FDISK and
FORMAT and the CD on R:; Setup runs from a copy of the CD's WIN9X folder on C:. The product key
is the one the archive.org item's description gives, recorded in the manifest.
"""
import glob
import os

from lib import win9xdrivers, config, win9xsetup
from lib.media import manifest_item

OS_ID = "winme"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "winme"
BOOT = os.path.join(config.MEDIA, "win95", "boot.img")
# Windows Me's first start opens its Welcome screen from a Run value, like Windows 98's; Windows
# Script Host deletes it (REGEDIT4 files can't). Without the value there is nothing to do.
NO_WELCOME = ('On Error Resume Next\n'
              'CreateObject("WScript.Shell").RegDelete '
              '"HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\\Welcome"\n')


def hardware_wizard(em, text):
    """Next on each page of the Add New Hardware Wizard (the Plug and Play Monitor, from
    Windows' own MONITOR.INF), and Finish."""
    em.press("enter", after_ms=5000)


def install(e, ctx):
    ctx.iso = glob.glob(os.path.join(ctx.media, "*.iso"))[0]
    key = manifest_item("winme")["product_key"]
    win9xsetup.install(e, ctx, BOOT, "WIN9X",
                       {"MSBATCH.INF": win9xsetup.msbatch(key), "BUILDER.REG": win9xsetup.BUILDER_REG,
                        "NOWELCOM.VBS": NO_WELCOME},
                       switches="/IS /IW", name_filled=True,
                       after=[r"wscript C:\WIN9X\NOWELCOM.VBS"], answers=[
        (r"provide computer", win9xsetup.identify),
        (r"Add Printer Wizard", lambda em, text: em.press("esc", after_ms=3000)),
        (r"License Agreement", lambda em, text: (em.press("alt", "a", after_ms=1000),
                                                 em.press("enter", after_ms=5000))),
        (r"User Information|Product Key|Start Wizard", lambda em, text: em.press("enter", after_ms=5000)),
        (r"Hard\w* Wizard|searches for new drivers|best driver for your device|driver file search|"
         r"finished installing the software|(?i:Hard\w*\s*Wi\w*ard|Hordw\w*|Add\s*New\s*Hard|search\w*\s*for\s*(new|the\s*best)\s*dri|finished\s*instal)", hardware_wizard),
    ])


def verify(e, ctx):
    win9xsetup.verify(e)


vm_shape = win9xsetup.vm_shape
check_disk = win9xdrivers.check_display
