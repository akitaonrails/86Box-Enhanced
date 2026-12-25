"""Windows 95 OSR2 (4.00.950 B) from its CD and the OSR2 startup floppy (archive.org items in
manifest.json, id win95), unattended with MSBATCH.INF (lib/win9xsetup.py). The product key is the
one the archive.org item gives (manifest "product_key")."""
import glob
import os

from lib import win9xdrivers, win9xsetup
from lib.media import manifest_item

OS_ID = "win95"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "win95"


def install(e, ctx):
    key = manifest_item("win95")["product_key"]
    ctx.iso = glob.glob(os.path.join(ctx.media, "*.iso"))[0]
    # /IW: no license page. The key is typed into the Certificate of Authenticity page (see
    # win9xsetup.msbatch). The OSR2 startup disk puts the CD on R:.
    win9xsetup.install(e, ctx, os.path.join(ctx.media, "boot.img"), "WIN95",
                       {"MSBATCH.INF": win9xsetup.msbatch(), "BUILDER.REG": win9xsetup.BUILDER_REG},
                       switches="/IS /IW", answers=[
        # "not valid" (nothing typed yet): Space presses its focused Re-enter button.
        (r"Number ?entered", lambda em, text: em.press("space", after_ms=3000)),
        (r"Certificate of Authenticity", lambda em, text: coa(em, key)),
        (r"provide computer", win9xsetup.identify),
        (r"Add Printer Wizard", lambda em, text: em.press("esc", after_ms=3000)),
    ])


def coa(e, key):
    """Type the OEM key: the focus starts in the first box and moves on when a box is full (the
    "OEM" part is fixed); Enter is Next."""
    first, _oem, mid, last = key.split("-")
    e.type(first + mid + last)
    e.step(1000)
    e.shot("coa")
    e.press("enter", after_ms=8000)


def verify(e, ctx):
    win9xsetup.verify(e)


vm_shape = win9xsetup.vm_shape
check_disk = win9xdrivers.check_display
