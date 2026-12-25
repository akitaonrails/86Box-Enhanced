"""Windows XP Professional (2001) from its CD (archive.org item in manifest.json, id winxp),
unattended with WINNT.SIF, started from DOS (lib/ntsetup.py) on a FAT32 C:, into C:\\WINDOWS.

The key comes from <root>/keys.json (manifest "key_source" says where to find it). XP has its own
drivers for these presets' cards; TCP/IP with DHCP is its default network.
"""
import glob
import os

from lib import config, ntsetup
from lib.media import manifest_item

OS_ID = "winxp"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "winxp"
BOOT = os.path.join(config.MEDIA, "win95", "boot.img")


def key():
    return manifest_item(MEDIA)["key"]


def install(e, ctx):
    ctx.iso = glob.glob(os.path.join(ctx.media, "*.iso"))[0]
    ntsetup.install(e, ctx, BOOT, key(), target="\\WINDOWS")
    ntsetup.first_desktop(e)


def verify(e, ctx):
    ntsetup.verify(e)
