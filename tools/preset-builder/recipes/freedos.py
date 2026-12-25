"""FreeDOS 1.4 from the official Floppy Edition (download.freedos.org/1.4/FD14-FloppyEdition.zip)."""
import os

from lib import dosextras
from lib import machine as M
from lib.media import floppy_index

OS_ID = "freedos"
DISK_MB = 500
MEDIA = "freedos"     # folder under media/
TRANSFER = "floppy"   # the network (lib/dosextras.py), added from A: after the install
# FreeDOS installs its own mouse and CD-ROM drivers; the network and KEYB US come from dosextras.
EXTRAS = dict(mouse=False, cdrom=False, freedos=True)
STARTUP = ("FDCONFIG.SYS", "FDAUTO.BAT")


def transfer(preset, tdir):
    dosextras.transfer(preset, tdir, **EXTRAS)


# The installer picks its package set (kernel, FreeCOM swap type, which programs) from the CPU it
# runs on. SETUP.BAT takes the CPU as an option ("SETUP.BAT BOOT 8086"), so slow pre-386 machines
# are installed on a fast 486 "donor" told to install for the target's CPU, and the disk is then
# moved to the target and booted there. A full install on a 4.77 MHz XT takes hours of emulated time.
CPU_TAG = {"MACHINE_TYPE_8088": "8086", "MACHINE_TYPE_8086": "8086", "MACHINE_TYPE_186": "186",
           "MACHINE_TYPE_286": "286"}
# net=None: the 486's NE2000 would sit at 300h, on the XT-IDE card the XT presets bring along.
DONOR = dict(machine="isa486", cpu=("i486dx", 33333333), ram_kb=8192, video="et4000ax", sound=None,
             midi=None, isamem=None, net=None)
SETS = {"35_2hd": "144m", "525_2hd": "120m", "35_2dd": "720k"}


def cpu_tag(preset):
    from lib import machine as M
    return CPU_TAG.get(M.MACHINES[preset["machine"]]["type"])


def vm_shape(preset):
    from lib import machine as M
    tag = cpu_tag(preset)
    if tag in ("8086", "186"):
        shape = dict(disk_mb=40)
    elif preset["year"] < 1987:
        shape = dict(disk_mb=100)
    else:
        shape = dict()
    if tag:
        # Installed on the 486 donor, which has a 1.44 MB A:; the target keeps its period drives.
        shape["install_on"] = dict(DONOR)
        shape["fdd_types"] = ["35_2hd", "525_2hd"]
        shape["target_fdd_types"] = None
    else:
        # Installed on the machine itself, from its own A: drive.
        drives = M.period_fdds(preset)
        if drives[0] not in SETS:
            raise ValueError(f"{preset['id']}: no FreeDOS floppy set for an A: drive of type {drives[0]}")
        shape["fdd_types"] = drives
    return shape


def floppy_dir(ctx):
    """The floppy set for the A: drive this build's machine has (the donor's, when there is one)."""
    return os.path.join(ctx.media, SETS[ctx.fdds[0]])


LEVEL = {"8086": 0, "186": 1, "286": 2}


def boot_disk(ctx, fd):
    """The boot floppy, patched (in a copy) to install for the target's CPU when there is a donor.

    SETUP.BAT takes the CPU for its package tags, but still picks the kernel (KERNL386.SYS) and the
    CONFIG/AUTOEXEC flavour (FEXT) from the CPU it runs on. Those "if errorlevel N" lines for levels
    above the target's become comments. Every patch keeps the length, so the FAT is untouched.
    """
    src = os.path.join(fd, "x86BOOT.img")
    tag = ctx.target_cpu
    if not tag:
        return src
    data = open(src, "rb").read()

    def patch(old, new):
        nonlocal data
        old, new = old.encode(), new.encode().ljust(len(old))
        assert len(new) == len(old), (old, new)
        if data.count(old) != 1:
            raise RuntimeError(f"{src}: {old!r} not found exactly once")
        data = data.replace(old, new)

    patch("if exist SETUP.BAT CALL SETUP.BAT BOOT", f"CALL SETUP.BAT BOOT {tag}")
    # FreeDOS 1.4 bug: AUTOEXEC.086/.186 take menu choice 1 (the default, "with some drivers") for
    # emergency mode, which is choice 2 in their FDCONFIG.SYS, so most of FDAUTO.BAT never ran.
    bug = b'if "%CONFIG%"=="1" goto END'
    if data.count(bug) != 2:
        raise RuntimeError(f"{src}: expected the 8086/186 emergency-mode check twice")
    data = data.replace(bug, b'if "%CONFIG%"=="2" goto END')
    patch("if errorlevel 3 set KERNL=", "rem rrorlevel 3 set KERNL=")
    for n in (1, 2, 3, 4, 5, 6, 101, 102, 103, 104, 200):
        if n > LEVEL[tag]:
            patch(f"if errorlevel {n} set FEXT=", f"rem rrorlevel {n} set FEXT=")
    dst = os.path.join(ctx.vmdir, f"x86BOOT-{tag}.img")
    open(dst, "wb").write(data)
    return dst


def install(e, ctx):
    fd = floppy_dir(ctx)
    e.fdd(0, boot_disk(ctx, fd))
    ctx.bios_setup(e)

    def yes(em, m):
        em.type("y"); em.press("enter", after_ms=1000)

    def insert(em, m):
        n = int(m.group(1)) - 1
        state["copied"] = True
        em.fdd(0, os.path.join(fd, f"x86DSK{n:02d}.img"))
        em.step(1000)
        em.press("enter", after_ms=2000)

    idx = floppy_index(fd)

    def insert_file(em, m):
        name = m.group(1).lower()
        state["copied"] = True
        em.fdd(0, idx[name])
        em.step(1000)
        em.press("enter", after_ms=2000)

    state = {"copied": False}

    xtide = (ctx.preset.get("hdc") or "").startswith("xtide")

    def reboot(em, m):
        if state["copied"]:
            # Final prompt: take the last install disk out and let verify() reboot from C:.
            em.fdd(0, None)
            return "done"
        yes(em, m)
        if xtide:
            em.boot_floppy_past_xtide()

    def reboot_key(em, m):
        em.press("enter", after_ms=2000)

    def finished(em, m):
        return "done"

    e.dialog([
        (r"Do you want to proceed \[Y,N\]\?(?![YNyn])", yes),
        (r"reboot now \[Y,N\]\?(?![YNyn])", reboot),
        (r"format your drive \[Y,N\]\?(?![YNyn])", yes),
        (r"Insert diskette #(\d+) \(x86-DSK\d+\) in A:", insert),
        (r"Insert diskette containing file A:\\(\S+) in drive A:", insert_file),
        (r"(?i)installation .*(complete|finished)|reboot your computer.*\[Y,N\]|done\.", finished),
    ], timeout_ms=int(os.environ.get("FREEDOS_TIMEOUT_S", 3600)) * 1000)
    e.shot("installed")
    # Start the new install and add the network to its startup files.
    e.fdd(0, None)
    e.cmd("reset hard")
    e.wait_any([r"C:\\>\s*$"], 600000)
    e.step(2000)
    dosextras.plain_welcome(e, ctx.target)
    dosextras.apply(e, ctx.transfer_floppy, startup=STARTUP)


def verify(e, ctx):
    """Boot from the hard disk, wait for a DOS prompt, and check that FDAUTO.BAT ran to the end.

    DIRCMD is set near the end of every FDAUTO.BAT flavour, after the emergency-mode check, so a
    prompt alone isn't enough: the 8086 flavour once stopped at that check on every boot.
    """
    e.fdd(0, None)
    e.cmd("reset hard")
    # FDAUTO.BAT runs MEM, which takes minutes of emulated time on a 4.77 MHz PC.
    e.wait_any([r"C:\\>\s*$"], 600000)
    e.step(2000)
    boot = e.screen_text()
    e.line("SET", after_ms=2000)
    e.wait_any([r"DIRCMD="], 30000)
    if dosextras.packet_driver(ctx.target) and M.net_card(ctx.preset) is not None:   # not on a donor
        dosextras.check_network(e, boot)


def verify_target(e, ctx):
    """On the real preset after a donor install: its CMOS is blank, so run its BIOS setup first."""
    ctx.bios_setup(e)
    verify(e, ctx)
