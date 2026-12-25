"""IBM PC DOS 2.00 from its two 5.25" single-sided 180 KB disks (archive.org item in
manifest.json, id pcdos-200).

The DOS that brought hard disk support, with the XT. Installed as the manual describes
(lib/dossetup.install_classic) on a 10 MB disk, the XT's own (catalog: max_hdd_mb). No drivers are added (see EXTRAS).
"""
import glob
import os

from lib import dosextras, dossetup

OS_ID = "pcdos-200"
DISK_MB = None
MEDIA = "pcdos-200"
TRANSFER = "floppy"
# No network: neither Crynwr's packet drivers nor mTCP (DOS 2.1 and later) run on DOS 2.00, where
# they exit without a word. No mouse driver (CuteMouse needs DOS 3); no CD-ROM or sound card here.
EXTRAS = dict(cdrom=False, mouse=False, net=False)


def vm_shape(preset):
    return dossetup.install_shape(preset, "525_2dd")


def transfer(preset, tdir):
    dosextras.transfer(preset, tdir, **EXTRAS)
    dossetup.write_base_files(tdir, ["FILES=20", "BUFFERS=10"], ["PROMPT $P$G", "PATH C:\\DOS"])


def install(e, ctx):
    disks = sorted(glob.glob(os.path.join(ctx.media, "*", "Disk*.img")))
    dossetup.install_classic(e, ctx, disks,
                             lambda em: dosextras.apply(em, ctx.transfer_floppy, prompt=dossetup.PROMPT_A))


def verify(e, ctx):
    dossetup.verify_classic(e, ctx, r"(?i)DOS Version\s+2\.00", EXTRAS)
