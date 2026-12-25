"""Windows for Workgroups 3.11 on the preset's DOS master, from its eight 1.44 MB disks (archive.org
item in manifest.json, id win-311), with Setup's batch mode (lib/win3setup.py), its own network and
Microsoft TCP/IP-32 3.11b (id tcp32b) with DHCP, so it is on the emulator's NAT from the start.

WfW drives an ISA NE2000 or 3C503 with its own NDIS drivers; it has none for the PCnet-PCI, so on
PCI boards the master gets an ISA NE2000 instead. Its networking replaces the DOS packet driver
the base master loads (both can't own the card), so those lines leave AUTOEXEC.BAT.
"""
import glob
import os

from lib import config, fatdisk, machine as M, win3setup

OS_ID = "win-311"
DISK_MB = None            # the base's disk
MEDIA = "win-311"
TRANSFER = "floppy"
WFW_CARDS = ("ne2k", "3c503")
TCPIP = os.path.join(config.MEDIA, "tcp32b", "tcp32b")


def base_for(preset):
    return win3setup.base_for(preset)


def vm_shape(preset):
    if M.net_card(preset) in WFW_CARDS:
        return {}
    return dict(preset=dict(net="ne2k"))


def transfer(preset, tdir):
    win3setup.transfer(preset, tdir, wfw=True)


def clean_boot(e):
    """Start MS-DOS 6.22 without CONFIG.SYS and AUTOEXEC.BAT (F5 at "Starting MS-DOS...")."""
    e.cmd("reset hard")
    waited = 0
    while "Starting MS-DOS" not in (e.screen_text() or ""):
        if waited > 120000:
            raise RuntimeError("MS-DOS didn't start from the hard disk")
        e.step(200)
        waited += 200
    e.press("f5", after_ms=3000)
    e.wait_any([r"bypassing"], 30000)
    e.wait_any([r"C:\\>\s*$"], 60000)


def install(e, ctx):
    if not os.path.isdir(TCPIP):
        raise RuntimeError("TCP/IP-32 isn't in media/tcp32b: run tools/fetch.py tcp32b")
    # The base master's packet driver goes before its first start here: on a PCI board it is the
    # PCnet's, and this machine has an NE2000 instead, which that driver hangs on.
    clean_boot(e)
    for cmd in ('C:\\DOS\\FIND /V "C:\\NET\\" < C:\\AUTOEXEC.BAT > C:\\BUILDER.TMP', "DEL C:\\AUTOEXEC.BAT",
                "REN C:\\BUILDER.TMP AUTOEXEC.BAT"):
        e.line(cmd, after_ms=1500)
        e.wait_any([r"C:\\>\s*$"], 60000)
    e.cmd("reset hard")
    card = M.net_card(dict(ctx.target, **vm_shape(ctx.target).get("preset", {})))   # the NE2000 on PCI boards
    io, irq = M.NIC_RESOURCES[card]
    win3setup.run(e, ctx, sorted(glob.glob(os.path.join(ctx.media, "WIN311_*.IMG"))),
                  answers=win3setup.card_settings(irq, io))
    # Restart so the network drivers Setup added load (AUTOEXEC.BAT now ends in WIN); the first
    # start asks for the network logon; then TCP/IP-32, which restarts the machine again.
    e.cmd("reset hard")
    win3setup.first_logon(e)
    floppy = os.path.join(ctx.vmdir, "tcpip.img")
    fatdisk.make_floppy(TCPIP, floppy, "35_2hd")
    win3setup.add_tcpip32(e, floppy)
    win3setup.check_tcpip(e)


def verify(e, ctx):
    win3setup.verify(e, ctx)
