"""Windows NT Workstation 3.51 from its CD (archive.org item in manifest.json, id winnt-351),
unattended with an UNATTEND.TXT, started from DOS like 2000 and XP (lib/ntsetup.py) on a FAT16 C:
(NT 3.51 can't read FAT32).

NT 3.51's CD has no SETUPP.INI, so Setup asks for no product key. The answer file is the older
format of the CD's own I386\\UNATTEND.TXT: express, the detected hardware, the AMD PCnet PCI
driver (AMDPCI, from oemnadap.inf) with TCP/IP by DHCP, WORKGROUP. Setup then runs with no
question but the PCnet driver's options (OK).

What the answer file can't do is done at the first logon (Administrator, blank password):
the display driver Setup detected gets 800x600 (Display Settings comes up by itself; Restart
Now), REGINI.EXE (from the CD's DRVLIB\\VIDEO\\X86\\ART35) writes Winlogon's autologon values,
Administrator gets the password 86box, and BOOT.INI's 30 s menu goes to 0. WINNT.EXE writes the
disk directly, which DOS 7.1 allows only after LOCK C:.
"""
import glob
import os
import re
import subprocess

from lib import config, ntsetup, win9xsetup
from lib.emu import EmuError, wait_ocr

OS_ID = "winnt-351"
DISK_MB = None            # the Wizard's size for the preset (FAT16 caps C: at 2 GB)
MEDIA = "winnt-351"
BOOT = os.path.join(config.MEDIA, "win95", "boot.img")
NETCARDS = {"pcnetpci": "AMDPCI"}
REGINI = "DRVLIB/VIDEO/X86/ART35/REGINI.EXE"
PASSWORD = "86box"
LOGON = r"C\w{0,3}\W{0,3}Alt\W{0,3}Del|to\s*log\s*on"         # OCR reads "Cul+Alt+Del"
PROGMAN = r"Program\s*Manager"

AUTOLOG_INI = f"""\\Registry\\Machine\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon
    AutoAdminLogon = 1
    DefaultUserName = Administrator
    DefaultDomainName = PC86BOX
    DefaultPassword = {PASSWORD}
"""
BOOT_INI = """[boot loader]
timeout=0
default=multi(0)disk(0)rdisk(0)partition(1)\\WINNT
[operating systems]
multi(0)disk(0)rdisk(0)partition(1)\\WINNT="Windows NT Workstation Version 3.51"
multi(0)disk(0)rdisk(0)partition(1)\\WINNT="Windows NT Workstation Version 3.51 [VGA mode]" /basevideo /sos
"""


def unattend(preset):
    from lib import machine as M
    sections = {
        "Unattended": ["Method = express", "ConfirmHardware = no", "NtUpgrade = no",
                       "Win31Upgrade = no", "TargetPath = \\WINNT", "OverwriteOemFilesOnUpgrade = no"],
        "GuiUnattended": ['!TimeZone = "(GMT) Greenwich Mean Time; Dublin, Edinburgh, London"',
                          "!SetupNetwork = YES", "!SetupApplications = NO"],
        "UserData": ['!FullName = "86Box User"', '!OrgName = "86Box"', "!ComputerName = PC86BOX"],
        "NetworkAdapterData": [f"!AutoNetOption = {NETCARDS[M.net_card(preset)]}"],
        "TransportData": ["!InstallNWLink = 0", "!InstallNetBEUI = 0", "!InstallTCPIP = 1"],
        "DomainData": ["!AutoWorkGroup = WORKGROUP"],
    }
    return "".join(f"[{s}]\n" + "".join(f"{l}\n" for l in ls) for s, ls in sections.items())


def ocr(e):
    return " ".join(e.ocr_text().split())


def run(e, cmd, after_ms=8000):
    """Program Manager's File > Run."""
    e.press("alt", "f", after_ms=1000)
    e.type("r")
    e.step(2500)
    e.type(cmd)
    e.press("enter", after_ms=after_ms)


def logon(e, password=""):
    """The Welcome box keeps the last user name and puts the cursor in Password, so both fields
    are filled by their Alt keys."""
    e.press("ctrl", "alt", "del", after_ms=4000)
    e.press("alt", "u", after_ms=500)
    e.press("end", after_ms=200)
    e.press("shift", "home", after_ms=200)
    e.type("Administrator")
    e.press("alt", "p", after_ms=500)
    if password:
        e.type(password)
    e.press("enter", after_ms=20000)


def install(e, ctx):
    from lib import machine as M
    iso = glob.glob(os.path.join(ctx.media, "*.iso"))[0]
    boot = ntsetup.boot_floppy(BOOT, ctx.vmdir)
    tdir = os.path.join(ctx.vmdir, "transfer-b")
    os.makedirs(tdir, exist_ok=True)
    for name, src, member in (("SMARTDRV.EXE", ntsetup.OSR2_ISO, "win95/smartdrv.exe"), ("REGINI.EXE", iso, REGINI)):
        with open(os.path.join(tdir, name), "wb") as f:
            subprocess.run(["7z", "e", "-so", src, member], stdout=f, check=True)
    transfer = win9xsetup.write_transfer(ctx.vmdir, M.period_fdds(ctx.preset)[0], {
        "UNATTEND.TXT": unattend(ctx.preset), "AUTOLOG.INI": AUTOLOG_INI, "BOOTINI.NEW": BOOT_INI})
    e.fdd(0, boot)
    e.cd(0, None)
    ctx.bios_setup(e)
    e.wait_any([ntsetup.PROMPT], 300000)
    ntsetup.fdisk(e, fat32=False)
    e.cd(0, iso)
    e.step(3000)
    win9xsetup.format_c(e)
    e.fdd(0, transfer)
    e.step(1500)
    e.line("COPY A:\\*.* C:\\", after_ms=2000)
    e.wait_any([r"file\(s\) copied\s*\n" + ntsetup.PROMPT], 60000)
    e.fdd(0, boot)
    e.step(1500)
    e.line("C:\\SMARTDRV.EXE /X /U", after_ms=3000)     # see ntsetup.install
    e.wait_any([ntsetup.PROMPT], 60000)
    # WINNT.EXE writes the disk directly, which DOS 7.1 refuses ("Windows has disabled direct
    # disk access to protect your long filenames") until C: is locked.
    e.line("LOCK C:", after_ms=2000)
    e.wait_text("(Y/N)", 30000)
    e.line("Y", after_ms=2000)
    e.wait_any([ntsetup.PROMPT], 30000)
    # /B: no boot floppies (NT 3.51's WINNT makes three by default).
    e.line("R:\\I386\\WINNT.EXE /B /S:R:\\I386 /U:C:\\UNATTEND.TXT", after_ms=10000)
    e.fdd(0, None)            # WINNT runs from the CD and restarts into text mode from C:
    waited, seen = 0, ""
    while waited < 3 * 3600 * 1000:
        e.step(10000)
        waited += 10000
        rows = e.screen()
        text = " ".join(("\n".join(rows) if rows is not None else e.ocr_text()).split())
        if text[:200] != seen:
            e.log(f"  setup: {text[:300]}")
            e.shot("setup")
            seen = text[:200]
        if rows is None and re.search(r"Full\s*Duplex|Bus\s*Timer", text):     # the PCnet driver's options
            e.press("enter", after_ms=5000)
        if rows is None and re.search(LOGON, text):
            break
    else:
        raise RuntimeError("NT 3.51 Setup didn't reach the logon in 3 hours")
    e.cd(0, None)
    first_logon(e)


def first_logon(e):
    logon(e)
    # Display Settings, with the driver Setup detected: 800x600, tested, kept; Restart Now.
    wait_ocr(e, r"Detected\s*Display|found\s*the\s*following\s*video", 120000, "display")
    e.press("enter", after_ms=3000)
    e.press("alt", "d", after_ms=800)
    e.press("right", after_ms=1500)
    e.press("alt", "t", after_ms=3000)
    e.press("enter", after_ms=12000)                 # "Please press OK and then wait 5 seconds"
    wait_ocr(e, r"test\s*bitmap", 60000, "display test")
    e.type("y")
    e.step(3000)
    e.press("alt", "o", after_ms=4000)
    wait_ocr(e, r"Restart\s*Now|settings\s*have\s*changed", 30000, "display restart")
    e.press("alt", "r", after_ms=10000)
    wait_ocr(e, LOGON, 900000, "logon")
    logon(e)
    wait_ocr(e, PROGMAN, 120000, "Program Manager")
    e.shot("first-desktop")
    run(e, "C:\\REGINI.EXE C:\\AUTOLOG.INI")
    run(e, f"net user Administrator {PASSWORD}", after_ms=10000)
    run(e, "cmd /c attrib -r -s -h C:\\BOOT.INI & copy C:\\BOOTINI.NEW C:\\BOOT.INI & attrib +r +s +h C:\\BOOT.INI")
    run(e, "cmd /c del C:\\UNATTEND.TXT C:\\REGINI.EXE C:\\AUTOLOG.INI C:\\BOOTINI.NEW C:\\SMARTDRV.EXE")
    shutdown(e)


def shutdown(e):
    """Program Manager's File > Shutdown (its default is Shutdown), until it says the machine
    can be turned off."""
    try:
        e.press("alt", "f", after_ms=1000)
        e.type("s")
        e.step(3000)
        e.press("enter", after_ms=0)
        wait_ocr(e, r"safe\s*to\s*turn\s*off", 300000, "shutdown")
        e.log("  shutdown: safe to turn off")
    except EmuError as err:
        if "closed the socket" not in str(err):
            raise


def check_network(e):
    run(e, "cmd /c ipconfig > C:\\PING.TXT & ping -n 2 10.0.2.2 >> C:\\PING.TXT", after_ms=20000)
    run(e, "notepad C:\\PING.TXT", after_ms=6000)
    ok = wait_ocr(e, r"(?i)Reply\s*fr\w*\s*10\.0\.2\.2|bytes=32|TTL=255", 20000, "ping", fail=False)
    e.shot("network")
    e.press("alt", "f4", after_ms=2000)
    if not ok:
        raise RuntimeError("the gateway doesn't answer a ping from NT 3.51")
    run(e, "cmd /c del C:\\PING.TXT", after_ms=5000)


def verify(e, ctx):
    """Two boots straight to Program Manager (autologon), the network on the first."""
    for boot in (1, 2):
        win9xsetup.power_on(e)
        text = wait_ocr(e, PROGMAN + "|" + LOGON, 900000, "desktop")
        e.step(20000)
        if re.search(LOGON, ocr(e)):
            e.shot("prompt")
            raise RuntimeError(f"NT 3.51 asks for a logon at boot {boot}: {text[:200]}")
        e.shot("desktop")
        if boot == 1:
            check_network(e)
        shutdown(e)
