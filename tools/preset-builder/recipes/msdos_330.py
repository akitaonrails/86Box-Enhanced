"""MS-DOS 3.30 (an OEM release on two 5.25" 360 KB disks; archive.org item in manifest.json, id
msdos-330).

DOS 3.30 has no Setup program: lib/dossetup.install_classic does what the manual says (FDISK,
FORMAT C: /S, copy both disks into C:\\DOS). The primary partition is at most 32 MB, the limit of
DOS 3.30; the rest of a bigger disk stays unpartitioned.
"""
import os

from lib import dosextras, dossetup

OS_ID = "msdos-330"
DISK_MB = None         # the Wizard's size for the preset (build.wizard_disk_mb)
MEDIA = "msdos-330"
TRANSFER = "floppy"

DISKS = ["MS-DOS 3.30 Disk 1.img", "MS-DOS 3.30 Disk 2.img"]
EXTRAS = dict(cdrom=False)       # no MSCDEX in DOS 3.30


def vm_shape(preset):
    return dossetup.install_shape(preset, "525_2dd")


def transfer(preset, tdir):
    dosextras.transfer(preset, tdir, **EXTRAS)
    dossetup.write_base_files(tdir, ["FILES=20", "BUFFERS=20"], ["@ECHO OFF", "PROMPT $P$G", "PATH C:\\DOS"])


def install(e, ctx):
    dossetup.install_classic(e, ctx, [os.path.join(ctx.media, d) for d in DISKS],
                             lambda em: dosextras.apply(em, ctx.transfer_floppy, prompt=dossetup.PROMPT_A))


def verify(e, ctx):
    dossetup.verify_classic(e, ctx, r"(?i)MS-DOS Version\s+3\.3", EXTRAS)


def verify_target(e, ctx):
    ctx.bios_setup(e)
    verify(e, ctx)
