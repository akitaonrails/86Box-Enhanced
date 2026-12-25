"""Drivers and settings added to DOS masters after Setup: a mouse, the CD-ROM, the sound card.

transfer(preset, tdir, ...) puts the files and the lines to append in tdir (the transfer floppy, A:
in the guest); apply(e) copies them in from a DOS prompt. CuteMouse 2.1 comes from the FreeDOS 1.4
repository (manifest id ctmouse21); the CD-ROM driver is OAKCDROM.SYS, Microsoft's generic ATAPI
driver from the Windows 98 boot disk, taken from the pinned Windows 98 SE CD (win98se); MSCDEX is
the DOS's own.

The boot stays free of warnings: CuteMouse loads with its output sent to NUL (it warns "No VGA?"
on EGA machines), and check_boot() asks it whether it is resident instead of reading the screen.
"""
import hashlib
import os
import re
import shutil
import subprocess

from lib import config, machine as M
from lib.cmos import MONO

# SET BLASTER for each card, matching 86Box's default resources for it (src/sound/snd_sb.c; the
# AZT2316A's from its built-in EEPROM defaults in snd_azt2316a.c). PnP and PCI cards are left out:
# DOS needs the vendor's own setup program for those.
BLASTER = {
    "sb2.0": "A220 I5 D1 T3",
    "sbprov2": "A220 I7 D1 T4",
    "azt2316a": "A220 I5 D1 T4",
    "sb16": "A220 I5 D1 H5 P330 T6",
    "sbawe32": "A220 I5 D1 H5 P330 E620 T6",
}


OAKCDROM_SHA256 = "271741afed904996a5ab9c269c44af367e9eccd1976ec972e04a5c5ddf5edfc5"


def oakcdrom():
    """OAKCDROM.SYS (Oak Technology, 1997) out of WIN98\\BASE4.CAB on the Windows 98 SE CD, cached
    in the work folder and checked against its sha256."""
    out = os.path.join(config.WORK, "cache", "OAKCDROM.SYS")
    if os.path.exists(out) and sha256(out) == OAKCDROM_SHA256:
        return out
    iso = os.path.join(config.MEDIA, "win98se", "Windows 98 Second Edition.iso")
    if not os.path.exists(iso):
        raise RuntimeError("the DOS CD-ROM driver comes from the Windows 98 SE CD: run tools/fetch.py win98se")
    tmp = os.path.join(config.WORK, "cache", "oak")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    # The CD's cabinets are one chained set: 7-Zip reads BASE4.CAB only with its neighbours there.
    subprocess.run(["7z", "e", "-y", "-bso0", f"-o{tmp}", iso, "win98/*.CAB"], check=True)
    subprocess.run(["7z", "e", "-y", "-bso0", f"-o{tmp}", os.path.join(tmp, "BASE4.CAB"), "oakcdrom.sys"], check=True)
    if sha256(os.path.join(tmp, "oakcdrom.sys")) != OAKCDROM_SHA256:
        raise RuntimeError("OAKCDROM.SYS from the Windows 98 SE CD doesn't match its sha256")
    os.replace(os.path.join(tmp, "oakcdrom.sys"), out)
    shutil.rmtree(tmp)
    return out


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def has_cdrom(preset):
    """write_vm() gives every IDE or SCSI machine but the XT class a CD-ROM; OAKCDROM drives IDE only."""
    return not preset.get("scsi") and not M.xt_class(preset["machine"]) \
        and (preset.get("hdc") or "internal").startswith(("ide", "internal"))


# Machines whose BIOS keyboard isn't US: the V20 XT's is German (Y and Z swapped). DOS's KEYB US
# replaces the BIOS's translation with the US layout, for the user and the builder alike (FreeDOS's
# KEYB US doesn't: it keeps the BIOS's). The Olivetti M24 and Tandy 1000s needed it until 86Box sent
# their own keyboards' scancodes (on a Tandy, MS-DOS's KEYB US now breaks \ | ` ~).
KEYB_US = {"v20xt"}

# Packet driver and its arguments for each network card machine.net_card() gives a DOS machine,
# at the card's resources (machine.NIC_RESOURCES); the PCnet driver finds its PCI card itself.
# 0x60 is the software interrupt mTCP looks for.
PACKET = {
    "ne2k": "crynwr/DRIVERS/CRYNWR/NE2000.COM",
    "ne1k": "crynwr/DRIVERS/CRYNWR/NE1000.COM",
    "3c503": "crynwr/DRIVERS/CRYNWR/3C503.COM",
    "pcnetpci": "crynwr/DRIVERS/CRYNWR/PCNTPK.COM",
    "pcnetfast": "crynwr/DRIVERS/CRYNWR/PCNTPK.COM",
    # NE2000-compatible once its POS registers are set: NE2.COM only knows Novell's own NE/2 (7154h).
    "ethernextmc": "crynwr/DRIVERS/CRYNWR/NE2000.COM",
}
# The mTCP programs put in C:\NET: DHCP runs at boot; the rest are there to use.
MTCP = ["dhcp.exe", "ping.exe", "telnet.exe", "ftp.exe", "htget.exe", "sntp.exe"]
MTCP_CFG = "packetint 0x60\r\nhostname 86box\r\n"


def packet_driver(preset):
    card = M.net_card(preset)
    if card is None:
        return None
    if card not in PACKET:
        raise RuntimeError(f"no DOS packet driver for the {card} network card ({preset['id']})")
    if M.nic_resources(preset):
        io, irq = M.nic_resources(preset)
        return PACKET[card], f"0x60 {irq} {io:#x}"
    return PACKET[card], "INT=0x60"


def plan(preset, mouse=True, cdrom=True, net=True, net_path=True, freedos=False):
    """(files, CONFIG.SYS lines, AUTOEXEC.BAT lines) for this preset. files are (folder on C:,
    name, source path or bytes)."""
    files, config_add, auto_add = [], [], []
    if preset["machine"] in KEYB_US and not freedos:
        auto_add.append("C:\\DOS\\KEYB US,437,C:\\DOS\\KEYBOARD.SYS")
    if cdrom and has_cdrom(preset):
        files.append(("DRIVERS", "OAKCDROM.SYS", oakcdrom()))
        config_add.append("DEVICE=C:\\DRIVERS\\OAKCDROM.SYS /D:CDROM001")
        auto_add.append("C:\\DOS\\MSCDEX.EXE /D:CDROM001")
    if preset.get("sound") in BLASTER:
        auto_add.append(f"SET BLASTER={BLASTER[preset['sound']]}")
    if mouse and not M.xt_class(preset["machine"]):
        files.append(("DRIVERS", "CTMOUSE.EXE", os.path.join(config.MEDIA, "ctmouse21", "BIN", "CTMOUSE.EXE")))
        auto_add.append("C:\\DRIVERS\\CTMOUSE.EXE > NUL")
    if net and packet_driver(preset):
        drv, args = packet_driver(preset)
        name = os.path.basename(drv).upper()
        files.append(("NET", name, os.path.join(config.MEDIA, drv)))
        files += [("NET", f.upper(), os.path.join(config.MEDIA, "mtcp", "NET", "mTCP", f)) for f in MTCP]
        files.append(("NET", "MTCP.CFG", MTCP_CFG.encode()))
        auto_add += ["SET MTCPCFG=C:\\NET\\MTCP.CFG", f"C:\\NET\\{name} {args} > NUL",
                     "C:\\NET\\DHCP.EXE > NUL"]
        if net_path:                # DOS 2 batch files don't expand %PATH%: its recipe sets PATH
            auto_add.append("PATH %PATH%;C:\\NET")
    if freedos and preset.get("video") in MONO:
        # The welcome FDAUTO.BAT showed with VECHO /G, which lands at the wrong rows and columns
        # on a Hercules or MDA card (the recipe takes it out: plain_welcome()), as plain text.
        auto_add.append("ECHO Welcome to the FreeDOS 1.4 operating system (http://www.freedos.org)")
    if freedos and auto_add:
        # FDAUTO.BAT's welcome comes before these lines, written by VECHO /G straight into video
        # memory: on the bottom row its last line break doesn't scroll, and DOS's cursor stays at
        # the start of the welcome line, where the prompt then overwrote "Welc" (Compaq Portable,
        # Turbo XT, after MEM's longer output).
        auto_add.append("ECHO.")
    return files, config_add, auto_add


def added(preset, **kw):
    """Every line plan() appends, for checks."""
    _, config_add, auto_add = plan(preset, **kw)
    return config_add + auto_add


def transfer(preset, tdir, **kw):
    """Write the folders of files (A:\\DRIVERS, A:\\NET) and the CONFIG.ADD / AUTOEXEC.ADD files
    for this preset in tdir."""
    files, config_add, auto_add = plan(preset, **kw)
    for folder, name, src in files:
        os.makedirs(os.path.join(tdir, folder), exist_ok=True)
        dst = os.path.join(tdir, folder, name)
        if isinstance(src, bytes):
            open(dst, "wb").write(src)
        else:
            shutil.copy(src, dst)
    for name, lines in (("CONFIG.ADD", config_add), ("AUTOEXEC.ADD", auto_add)):
        text = "".join(f"{l}\r\n" for l in ["REM - added by the image builder"] + lines) if lines else ""
        open(os.path.join(tdir, name), "wb").write(text.encode("cp437"))


def apply(e, floppy, prompt=r"C:\\>\s*$", startup=("CONFIG.SYS", "AUTOEXEC.BAT")):
    """At a C:\\> prompt, put the transfer floppy in A:, copy its folders and append the lines to
    the startup files (FreeDOS's are FDCONFIG.SYS and FDAUTO.BAT).

    Each file is combined into a new one, then renamed over the old: COPY /Y only exists from DOS
    6.2 on, and DOS 6.2 asks before overwriting. Combining files with + copies in ASCII mode, which
    drops the end-of-file mark between them. An empty .ADD file appends nothing.
    """
    e.fdd(0, floppy)
    e.step(1000)
    tdir = os.path.join(os.path.dirname(floppy), "transfer")    # what build.py made the floppy from
    folders = sorted(d for d in os.listdir(tdir) if os.path.isdir(os.path.join(tdir, d)))
    cmds = []
    for d in folders:
        cmds += [f"MD C:\\{d}", f"COPY A:\\{d}\\*.* C:\\{d}"]
    for name, add in zip(startup, ("CONFIG.ADD", "AUTOEXEC.ADD")):
        cmds += [f"COPY C:\\{name}+A:\\{add} C:\\BUILDER.TMP", f"DEL C:\\{name}",
                 f"REN C:\\BUILDER.TMP {name}"]
    for cmd in cmds:
        e.line(cmd, after_ms=1500)
        e.wait_any([prompt], 60000)
    e.fdd(0, None)


XT_TYPES = ("MACHINE_TYPE_8088", "MACHINE_TYPE_8086", "MACHINE_TYPE_186")


def drop_xt_memory(e, preset, prompt=r"C:\\>\s*$"):
    """On an 8088/8086 preset installed on a 386+ donor, take HIMEM and DOS=HIGH out of the
    CONFIG.SYS Setup wrote there: an XT boots with "ERROR: HIMEM.SYS requires an 80x86-based
    machine" otherwise."""
    if M.MACHINES[preset["machine"]]["type"] not in XT_TYPES:
        return
    for word in ("HIMEM", "DOS=HIGH", "EMM386"):
        for cmd in (f'C:\\DOS\\FIND /V "{word}" < C:\\CONFIG.SYS > C:\\BUILDER.TMP',
                    "DEL C:\\CONFIG.SYS", "REN C:\\BUILDER.TMP CONFIG.SYS"):
            e.line(cmd, after_ms=1500)
            e.wait_any([prompt], 60000)


def plain_welcome(e, preset, prompt=r"C:\\>\s*$"):
    """On a Hercules or MDA preset, take FreeDOS's WELCOME.BAT out of FDAUTO.BAT: its VECHO /G
    writes straight into video memory, at the wrong rows and columns on these cards, so the
    screen at power-on came out scrambled. plan() adds the same welcome as an ECHO."""
    if preset.get("video") not in MONO:
        return
    for cmd in ('C:\\FREEDOS\\BIN\\FIND /V "WELCOME.BAT" < C:\\FDAUTO.BAT > C:\\BUILDER.TMP',
                "DEL C:\\FDAUTO.BAT", "REN C:\\BUILDER.TMP FDAUTO.BAT"):
        e.line(cmd, after_ms=1500)
        e.wait_any([prompt], 60000)


def append(e, name, add, prompt=r"C:\\>\s*$"):
    """Append the file <add> (e.g. A:\\WIN.ADD) to C:\\<name>, the way apply() does."""
    for cmd in (f"COPY C:\\{name}+{add} C:\\BUILDER.TMP", f"DEL C:\\{name}", f"REN C:\\BUILDER.TMP {name}"):
        e.line(cmd, after_ms=1500)
        e.wait_any([prompt], 60000)


BOOT_ERRORS = (r"(?i)\berror\b|\bunable to\b|\bnot installed\b|bad command or file\s?name|"
               r"(?<!h: )(?<!h:  )\bnot found\b|\binvalid\b|abort, retry|\bnot loaded\b")
# (an XT-IDE BIOS lists the drives it didn't find, "Slave  at 1F0h: not found": not an error)


def check_boot(e, preset, boot, prompt=r"C:\\>\s*$", running=None, **kw):
    """Raise if a driver plan() added isn't working: MSCDEX names its drive on the boot screen
    <boot>; CuteMouse is asked by its exit code."""
    e.shot("boot")      # what a user sees at power-on, kept with the master
    # Nothing at power-on may complain: HIMEM's "ERROR: Unable to control A20 line!" once
    # passed unnoticed (the master then ran with DOS loaded low).
    bad = re.search(BOOT_ERRORS, boot)
    if bad:
        e.shot("boot-error")
        raise RuntimeError(f"the boot screen says {bad.group(0)!r}:\n{boot}")
    if running is not None and M.net_card(running) is None:
        kw = dict(kw, net=False)        # a donor with no NIC: the target's boot checks the network
    lines = added(preset, **kw)
    if any("MSCDEX" in l for l in lines) and not re.search(r"Drive \w: = Driver CDROM001", boot):
        e.shot("driver-missing")
        raise RuntimeError(f"the CD-ROM driver didn't load; boot screen:\n{boot}")
    if any("CTMOUSE" in l for l in lines):
        # Run again, CuteMouse resets its resident part and exits with 2 or 3; not resident, it
        # would install itself and exit with 0 or 1. (/B exits with 5 here, not the 4 its manual
        # gives.)
        e.line("C:\\DRIVERS\\CTMOUSE.EXE > NUL", after_ms=2000)
        e.wait_any([prompt], 60000)
        e.line("IF ERRORLEVEL 2 IF NOT ERRORLEVEL 4 ECHO MOUSE-RESIDENT", after_ms=1500)
        if e.wait_any([r"(?m)^MOUSE-RESIDENT"], 10000, fail=False) < 0:
            e.shot("driver-missing")
            raise RuntimeError(f"CuteMouse isn't resident; boot screen:\n{boot}")
    if any("DHCP.EXE" in l for l in lines):
        check_network(e, boot, prompt)


def check_network(e, boot, prompt=r"C:\\>\s*$"):
    """The packet driver is up and DHCP got a lease at boot (mTCP writes it into MTCP.CFG), and the
    emulator's gateway answers a ping."""
    e.line("TYPE C:\\NET\\MTCP.CFG", after_ms=1500)
    if e.wait_any([r"IPADDR\s+10\.0\.2\.\d+"], 10000, fail=False) < 0:
        e.shot("network-missing")
        raise RuntimeError(f"DHCP got no lease at boot; boot screen:\n{boot}\nnow:\n{e.screen_text()}")
    e.line("CLS", after_ms=500)
    e.line("PING -count 2 10.0.2.2", after_ms=3000)
    if e.wait_any([r"Replies received: [12]"], 30000, fail=False) < 0:
        e.shot("network-missing")
        raise RuntimeError(f"the gateway doesn't answer a ping:\n{e.screen_text()}")
    e.wait_any([prompt], 30000)
