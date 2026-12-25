"""IBM PC DOS 3.30 from its 3.5" 720 KB disk (archive.org item in manifest.json, id pcdos-330).

Installed as the manual describes (lib/dossetup.install_classic). The primary partition is at
most 32 MB, the limit of DOS 3.30.
"""
import glob
import os

from lib import dosextras, dossetup

OS_ID = "pcdos-330"
DISK_MB = None
MEDIA = "pcdos-330"
TRANSFER = "floppy"
EXTRAS = dict(cdrom=False)


def vm_shape(preset):
    return dossetup.install_shape(preset, "35_2dd")


def transfer(preset, tdir):
    dosextras.transfer(preset, tdir, **EXTRAS)
    dossetup.write_base_files(tdir, ["FILES=20", "BUFFERS=20"], ["@ECHO OFF", "PROMPT $P$G", "PATH C:\\DOS"])


def install(e, ctx):
    disks = sorted(glob.glob(os.path.join(ctx.media, "*", "Disk*.img")))
    dossetup.install_classic(e, ctx, disks,
                             lambda em: dosextras.apply(em, ctx.transfer_floppy, prompt=dossetup.PROMPT_A))


def verify(e, ctx):
    dossetup.verify_classic(e, ctx, r"(?i)DOS Version\s+3\.30", EXTRAS)


def verify_target(e, ctx):
    ctx.bios_setup(e)
    verify(e, ctx)
