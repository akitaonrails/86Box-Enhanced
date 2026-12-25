"""MS-DOS 6.22 from the three 1.44 MB setup disks (archive.org item in manifest.json, id msdos-622)."""
import os

from lib import dosextras, dossetup

OS_ID = "msdos-622"
DISK_MB = None         # the Wizard's size for the preset (build.wizard_disk_mb)
MEDIA = "msdos-622"

TRANSFER = "floppy"     # the drivers (lib/dosextras.py), read from A: after Setup

DISKS = ["Disk 1 - Setup - 1.44mb.img", "Disk 2 - 1.44mb.img", "Disk 3 - 1.45mb.img"]


def disk(ctx, n):
    return os.path.join(ctx.media, DISKS[n - 1])


def vm_shape(preset):
    return dossetup.install_shape(preset, "35_2hd")


def transfer(preset, tdir):
    dosextras.transfer(preset, tdir)


def install(e, ctx):
    e.fdd(0, disk(ctx, 1))
    ctx.bios_setup(e)

    def enter(em, m):
        em.press("enter", after_ms=1500)

    def insert(em, m):
        em.fdd(0, disk(ctx, int(m.group(1))))
        em.step(1000)
        em.press("enter", after_ms=1500)

    def remove(em, m):
        em.fdd(0, None)
        em.step(1000)
        em.press("enter", after_ms=1500)

    def complete(em, m):
        return "done"

    dossetup.screens(e, [
        (r"MS-DOS Setup Complete", complete),
        (r"Remove disks from all floppy disk drives", remove),
        (r"insert the following disk.*?Disk #(\d)", insert),
        (r"Configure unallocated disk space", enter),
        (r"Setup will restart your computer now", dossetup.restart),
        (r"The settings are correct", enter),
        (r"Setup will place your MS-DOS files", enter),
        (r"Welcome to Setup", enter),
        (r"To set up MS-DOS now, press ENTER", enter),
    ], timeout_ms=int(os.environ.get("MSDOS_TIMEOUT_S", 1800)) * 1000)
    e.shot("installed")
    # Setup's last page restarts the machine: boot C: and add the drivers from the transfer floppy.
    e.fdd(0, None)
    # Setup has written everything by its last page, whose Enter warm-reboots the machine; some
    # BIOSes (the Dell 333s/L's Phoenix) hang in that warm reboot, so restart cold instead.
    e.cmd("reset hard")
    e.wait_any([r"C:\\>\s*$"], 300000)
    dosextras.apply(e, ctx.transfer_floppy)


def verify(e, ctx):
    """Boot from C:, check the drivers loaded, and that DOS is on the path (MEM is in C:\\DOS)."""
    e.fdd(0, None)
    e.cmd("reset hard")
    e.wait_any([r"C:\\>\s*$"], 300000)
    e.step(2000)
    dosextras.check_boot(e, ctx.target, e.screen_text(), running=ctx.preset)
    e.line("MEM", after_ms=3000)
    e.wait_any([r"Largest executable program size"], 60000)


def verify_target(e, ctx):
    """On the preset itself after installing with other floppy drives: set up its BIOS first."""
    ctx.bios_setup(e)
    verify(e, ctx)
