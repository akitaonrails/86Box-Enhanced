"""Windows 3.1 on the preset's DOS master, from the six 1.44 MB disks (archive.org item in
manifest.json, id win-31), with Setup's batch mode (lib/win3setup.py)."""
import glob
import os

from lib import win3setup

OS_ID = "win-31"
DISK_MB = None            # the base's disk
MEDIA = "win-31"
TRANSFER = "floppy"


def base_for(preset):
    return win3setup.base_for(preset)


def transfer(preset, tdir):
    win3setup.transfer(preset, tdir)


def install(e, ctx):
    win3setup.run(e, ctx, sorted(glob.glob(os.path.join(ctx.media, "Disk0*.img"))))


def verify(e, ctx):
    win3setup.verify(e, ctx)
