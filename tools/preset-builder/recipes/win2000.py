"""Windows 2000 Professional from its CD (archive.org item in manifest.json, id win2000),
unattended with WINNT.SIF, started from DOS (lib/ntsetup.py) on a FAT32 C:.

Windows 2000 has its own drivers for the cards these presets have (PCnet, Voodoo3, Matrox,
Savage4, Trio), and TCP/IP with DHCP is its default network. The key is the item's
Product Key.txt.
"""
import glob
import re
import os

from lib import config, ntsetup

OS_ID = "win2000"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "win2000"
BOOT = os.path.join(config.MEDIA, "win95", "boot.img")


def key(media):
    return re.sub(r"\s+", "", open(os.path.join(media, "Product Key.txt")).read())


def install(e, ctx):
    ctx.iso = glob.glob(os.path.join(ctx.media, "*.ISO"))[0]
    ntsetup.install(e, ctx, BOOT, key(ctx.media))
    ntsetup.first_desktop(e)


def verify(e, ctx):
    ntsetup.verify(e)
