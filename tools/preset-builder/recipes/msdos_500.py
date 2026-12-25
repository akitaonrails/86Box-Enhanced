"""MS-DOS 5.00 from the three 3.5" 720 KB setup disks (archive.org item in manifest.json, id msdos-500)."""
import os
import re

from lib import dosextras, dossetup

OS_ID = "msdos-500"
DISK_MB = None         # the Wizard's size for the preset (build.wizard_disk_mb)
MEDIA = "msdos-500"
TRANSFER = "floppy"     # the drivers (lib/dosextras.py), read from A: after Setup

DISKS = ["Disc01.IMA", "Disc02.IMA", "Disc03.IMA"]
EXTRAS = dict(cdrom=False)   # DOS 5 has no MSCDEX


def vm_shape(preset):
    return dossetup.install_shape(preset, "35_2dd")


def disk(ctx, n):
    return os.path.join(ctx.media, DISKS[n - 1])


def transfer(preset, tdir):
    dosextras.transfer(preset, tdir, **EXTRAS)


def install(e, ctx):
    e.fdd(0, disk(ctx, 1))
    ctx.bios_setup(e)

    def enter(em, m):
        em.press("enter", after_ms=1500)

    def insert(em, m):
        em.fdd(0, disk(ctx, int(m.group("n"))))
        em.step(1000)
        em.press("enter", after_ms=1500)

    def remove(em, m):
        em.fdd(0, None)
        em.step(1000)
        em.press("enter", after_ms=1500)

    def options(em, m):
        """Boot to a prompt, not MS-DOS Shell: Setup's default is to run the Shell on startup."""
        em.step(3000)                           # a slow machine is still drawing the page
        em.shot("options")
        if re.search(r"Run Shell on startup\s*:\s*YES", em.screen_text()):
            # The grey arrows: a BIOS that turns NumLock on (AMI's 286) reads the keypad's as "8".
            em.press("gup", after_ms=1500)      # from 'The listed options are correct.'
            em.press("enter", after_ms=3000)
            em.wait_any([r"Do not run MS-DOS Shell on startup"], 30000)
            em.press("gdown", after_ms=1500)
            em.press("enter", after_ms=3000)
            em.wait_any([r"Run Shell on startup\s*:\s*NO"], 30000)
            return
        em.press("enter", after_ms=1500)

    def complete(em, m):
        return "done"

    dossetup.screens(e, [
        (r"MS-DOS Setup Complete|Setup is (now )?complete", complete),
                (r"Insert the disk labeled.*?Disk (?P<n>\d)", insert),
        (r"Allocate all free hard disk space|Configure unallocated disk space", enter),
        (r"Setup will restart your computer|restart your computer now", dossetup.restart),
        (r"The listed options are correct", options),
        (r"The settings are correct", enter),
        (r"Welcome to Setup|Setup will install MS-DOS|To continue Setup, press ENTER|To set up MS-DOS", enter),
    ], timeout_ms=int(os.environ.get("MSDOS_TIMEOUT_S", 1800)) * 1000)
    e.shot("installed")
    e.fdd(0, None)
    # Setup has written everything by its last page, whose Enter warm-reboots the machine; some
    # BIOSes (the Dell 333s/L's Phoenix) hang in that warm reboot, so restart cold instead.
    e.cmd("reset hard")
    e.wait_any([r"C:\\>\s*$"], 300000)
    dosextras.drop_xt_memory(e, ctx.target)
    dosextras.apply(e, ctx.transfer_floppy)


def verify(e, ctx):
    e.fdd(0, None)
    e.cmd("reset hard")
    e.wait_any([r"C:\\>\s*$"], 300000)
    e.step(2000)
    dosextras.check_boot(e, ctx.target, e.screen_text(), **EXTRAS, running=ctx.preset)
    e.line("MEM", after_ms=3000)
    e.wait_any([r"(?i)largest executable program size"], 60000)


def verify_target(e, ctx):
    """On the preset itself after installing with other floppy drives: set up its BIOS first."""
    ctx.bios_setup(e)
    verify(e, ctx)
