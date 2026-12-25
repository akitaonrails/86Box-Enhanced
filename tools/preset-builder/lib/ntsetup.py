"""Windows NT 4.0, 2000 and XP from their CDs, unattended with a WINNT.SIF answer file.

Setup is started from DOS, not by booting the CD, so it works on every board whatever its BIOS
can boot: the Windows 95 OSR2 startup floppy (manifest id win95: DOS 7.1, the CD on R:) runs
FDISK and FORMAT C: (FAT32 for 2000 and XP, which keep it; FAT16 for NT 4.0, which can't read
FAT32), the answer file and BUILDER.REG go to C:\\, and R:\\I386\\WINNT.EXE copies the CD to the
hard disk and restarts into text-mode Setup. Text mode, the graphical part and the first logon
then run without a question.

The answer file keys are the ones of the Windows 2000 deployment guide (UNATTEND.DOC in the CD's
SUPPORT\\TOOLS\\DEPLOY.CAB): Administrator (password 86box: Windows 2000 turns autologon off after one logon
with a blank one) logs on automatically, TCP/IP
with DHCP on the card Setup detects, WORKGROUP, 800x600 in 16 bits where the display driver can.
"""
import os
import re
import subprocess

from lib import config, win9xsetup
from lib.emu import EmuError, wait_ocr

PROMPT = win9xsetup.PROMPT
OSR2_ISO = os.path.join(config.MEDIA, "win95", "windows95osr2.iso")
# The desktop icons as OCR reads them; 2000 and XP name the network one "My Network Places".
DESKTOP_ICONS = r"My\s*Comp|R?ecyc\w*\s*Bin|Take\s*a\s*tour|My\s*Netw\w*\s*Pla|My\s*Docu|Network\s*Neig"
FIRST_RUN = (r"Getting Started|Network Identification Wizard|Found New Hardware|Welcome to Windows|"
             r"(?i:automatic\s*updates|Activate\s*Windows|tour\s*Windows)")

# Imported at the first desktop: Administrator logs on at every start without a password (the
# answer file's AutoLogon logs on once, and Winlogon turns AutoAdminLogon off once its
# AutoLogonCount runs out, so that goes), no Getting Started window, and no Automatic Updates
# (2000 SP4's "Stay current" balloon; Windows Update has nothing for these versions any more).
BUILDER_REG = """REGEDIT4

[HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Winlogon]
"AutoAdminLogon"="1"
"DefaultUserName"="Administrator"
"DefaultPassword"="86box"
"DefaultDomainName"="PC86BOX"
"AutoLogonCount"=-

[HKEY_LOCAL_MACHINE\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsUpdate\\AU]
"NoAutoUpdate"=dword:00000001

[HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\WindowsUpdate\\Auto Update]
"AUOptions"=dword:00000001

[HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Tips]
"Show"=hex:00,00,00,00

[HKEY_CURRENT_USER\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Network\\Location Awareness]
"ShowNotification"=dword:00000000
"""


def winnt_sif(key, extra=None, target="\\WINNT"):
    """The answer file. key: the product key (ProductID in 2000's guide, ProductKey in XP's;
    both read either). extra: {section: [lines]} added or appended."""
    sections = {
        "Data": ["AutoPartition=0", 'MsDosInitiated="1"', 'UnattendedInstall="Yes"'],
        "Unattended": ["UnattendMode=FullUnattended", "OemSkipEula=Yes", "OemPreinstall=No",
                       f"TargetPath={target}", "FileSystem=LeaveAlone", "WaitForReboot=No",
                       "NoWaitAfterTextMode=1", "NoWaitAfterGUIMode=1", "DriverSigningPolicy=Ignore",
                       "NonDriverSigningPolicy=Ignore", "Repartition=No", "UnattendSwitch=Yes"],
        "GuiUnattended": ["AdminPassword=86box", "AutoLogon=Yes",
                          "OEMSkipRegional=1", "OemSkipWelcome=1", "TimeZone=085"],
        "UserData": ['FullName="86Box User"', 'OrgName="86Box"', "ComputerName=PC86BOX",
                     f'ProductID="{key}"', f'ProductKey="{key}"'],
        "Display": ["BitsPerPel=16", "XResolution=800", "YResolution=600", "VRefresh=60"],
        "Networking": ["InstallDefaultComponents=Yes"],
        "Identification": ["JoinWorkgroup=WORKGROUP"],
    }
    for sec, lines in (extra or {}).items():
        sections.setdefault(sec, []).extend(lines)
    return "".join(f"[{s}]\r\n" + "".join(f"{l}\r\n" for l in ls) for s, ls in sections.items())


def boot_floppy(boot, vmdir):
    """A copy of the startup floppy whose CD driver is named CDROM1, not banana: DOS takes a
    device name for a file of that name in every folder, and Windows 2000's I386 has a
    BANANA.AN_, which WINNT.EXE then can't copy ("Invalid device request writing device
    BANANA"). Both names have six letters, so the two files' sizes stay the same."""
    data = open(boot, "rb").read()
    if data.count(b"banana") != 9:
        raise RuntimeError(f"{boot}: not the startup floppy this expects (9 'banana's)")
    path = os.path.join(vmdir, "boot-nt.img")
    open(path, "wb").write(data.replace(b"banana", b"CDROM1"))
    return path


def install(e, ctx, boot, key, fat32=True, sif_extra=None, target="\\WINNT", timeout_ms=10800000, answers=()):
    from lib import machine as M
    boot = boot_floppy(boot, ctx.vmdir)
    # SMARTDRV from the Windows 95 OSR2 CD (the startup floppy's own DOS 7.1): without a cache
    # WINNT.EXE's copy of a few thousand files crawls (XP's hangs for over an hour before its
    # first file). It goes on the transfer floppy next to the answer file.
    tdir = os.path.join(ctx.vmdir, "transfer-b")      # write_transfer's folder: on the floppy too
    os.makedirs(tdir, exist_ok=True)
    with open(os.path.join(tdir, "SMARTDRV.EXE"), "wb") as f:
        subprocess.run(["7z", "e", "-so", OSR2_ISO, "win95/smartdrv.exe"], stdout=f, check=True)
    files = {"WINNT.SIF": winnt_sif(key, sif_extra, target), "BUILDER.REG": BUILDER_REG}
    transfer = win9xsetup.write_transfer(ctx.vmdir, M.period_fdds(ctx.preset)[0], files)
    e.fdd(0, boot)
    e.cd(0, None)                         # see win9xsetup.install: the CD goes in at the prompt
    ctx.bios_setup(e)
    e.wait_any([PROMPT], 300000)
    fdisk(e, fat32)
    e.cd(0, ctx.iso)
    e.step(3000)
    win9xsetup.format_c(e)
    e.fdd(0, transfer)
    e.step(1500)
    e.line("COPY A:\\*.* C:\\", after_ms=2000)
    e.wait_any([r"file\(s\) copied\s*\n" + PROMPT], 60000)
    e.fdd(0, boot)
    e.step(1500)
    # Read caching only (/X): WINNT.EXE restarts the machine itself, with nothing left unwritten.
    # No CD-ROM caching (/U): through MSCDEX and this CD driver it hands back other files'
    # sectors (XP's CONTROLS.MAN came out as CONTROLS.CAT's start: "Manifest Parse Error").
    e.line("C:\\SMARTDRV.EXE /X /U", after_ms=3000)
    e.wait_any([PROMPT], 60000)
    e.line("R:\\I386\\WINNT.EXE /s:R:\\I386 /u:C:\\WINNT.SIF", after_ms=10000)
    run_setup(e, timeout_ms, answers, no_acpi=ctx.preset.get("machine") in NO_ACPI)


def fdisk(e, fat32):
    """win9xsetup.fdisk, but FAT16 (no large disk support, at most 2 GB) for NT 4.0."""
    if fat32:
        return win9xsetup.fdisk(e)
    e.line("FDISK", after_ms=3000)
    key = lambda k: (lambda em, m: em.press(k, after_ms=1500))   # noqa: E731
    win9xsetup.text_steps(e, [
        (r"large disk support.*\[[YN]\]\s*$", lambda em, m: em.line("N", after_ms=1500)),
        (r"Do you wish to use the maximum.*\[Y\]", key("enter")),
        (r"(?s)Create Primary DOS Partition.*Enter choice: \[1\]", key("enter")),
        (r"(?s)FDISK Options.*Enter choice: \[1\]", key("enter")),
        (r"Press any key when ready|Insert Windows startup disk", key("enter")),
        (r"Press Esc to continue", key("esc")),
        (r"Press Esc to exit FDISK", key("esc")),
    ], 600000, done=lambda s: re.search(PROMPT, s) and "FDISK" not in s[-200:])
    e.cmd("reset hard")
    e.step(5000)
    e.wait_any([PROMPT], 300000)


# Boards whose ACPI BIOS Windows 2000 and XP stop on (STOP 0xA5, "The ACPI BIOS in this
# system is not fully compliant"): F7 at the loader's "Press F6..." prompt installs the
# Standard PC HAL instead (power-off by APM).
NO_ACPI = {"bl440zx"}
LOADER = r"(?i)Setup is inspecting|Setup is loading files|Press F6"


def run_setup(e, timeout_ms, answers=(), no_acpi=False):
    """WINNT.EXE's copy (DOS), its restart into text-mode Setup, the graphical part and its
    restart, to the first desktop. The floppy and CD come out once WINNT.EXE is copying: every
    restart from then on boots the hard disk, and Setup reads the copy it made there.

    no_acpi: from the copy on, look every second for the loader of text-mode Setup and press F7
    through it (its F6/F7 prompt is up only for a few seconds)."""
    waited, ejected, seen, same = 0, False, "", 0
    f7 = None if no_acpi else "done"
    while waited < timeout_ms:
        step = 1000 if ejected and f7 != "done" else 10000
        e.step(step)
        waited += step
        rows = e.screen()
        if rows is not None:
            scr = "\n".join(rows)
            text = " ".join(scr.split())
            if step == 1000:
                if re.search(LOADER, text):
                    if f7 is None:
                        e.log("  text-mode loader: F7 (no ACPI)")
                    f7 = "pressing"
                    e.press("f7")
                elif f7 == "pressing":
                    f7 = "done"
            if text[:200] != seen:
                e.log(f"  setup: {text[:200]}")
                seen, same = text[:200], 0
            else:
                same += step
            if not ejected and re.search(r"(?i)copying files|Setup is copying|please wait while Setup copies", scr):
                e.fdd(0, None)
                ejected = True
                e.log("  WINNT.EXE is copying: floppy out")
            # WINNT.EXE without SmartDrive asks whether to go on (slow, but fine).
            if re.search(r"(?i)SmartDrive", scr) and re.search(r"(?i)ENTER", scr):
                e.press("enter", after_ms=3000)
            if re.search(r"(?i)press ENTER to restart|ENTER=Restart Computer", scr):
                e.fdd(0, None)
                e.cd(0, None)
                ejected = True
                e.press("enter", after_ms=5000)
            # Above the status bar only: it names the file being copied (acterror.htm).
            body = "\n".join(scr.rstrip().splitlines()[:-1])
            if re.search(r"(?i)\b(unable to|could not|cannot|is not|error|failed)\b", body) and same >= 60000:
                e.shot("setup-error")
                raise RuntimeError(f"text-mode Setup stopped:\n{scr}")
            continue
        if not ejected:
            e.fdd(0, None)
            ejected = True
        e.cd(0, None)
        text = " ".join(e.ocr_text().split())
        if text[:300] != seen:
            e.log(f"  setup screen: {text[:300]}")
            e.shot("setup")
            seen = text[:300]
        for pattern, action in answers:
            if re.search(pattern, text):
                action(e, text)
                break
        else:
            if desktop(text):
                return
    e.shot("setup-timeout")
    raise RuntimeError(f"Windows Setup didn't reach the desktop in {timeout_ms} ms")


def desktop(text):
    labels = {m.group(0)[:6].lower().replace(" ", "") for m in re.finditer(DESKTOP_ICONS, text)}
    return len(labels) >= 2 or (labels and re.search(r"\bStart\b", text))


def first_desktop(e):
    """The first desktop: let the first logon settle, close what it opened, import BUILDER.REG,
    shut down."""
    e.step(60000)
    for _ in range(3):
        text = " ".join(e.ocr_text().split())
        m = re.search(FIRST_RUN, text)
        if not m:
            break
        e.log(f"  first logon: closing {m.group(0)}")
        # A window closes with Alt+F4; a balloon has no focus, and Alt+F4 there would be the
        # desktop's own: the Shut Down dialog.
        if re.search(r"(?i)automatic\s*updates|Activate", m.group(0)):
            e.press("esc", after_ms=4000)
        else:
            e.press("alt", "f4", after_ms=4000)
    run(e, "regedit /s C:\\BUILDER.REG", after_ms=8000)
    run(e, "cmd /c del C:\\WINNT.SIF C:\\BUILDER.REG C:\\SMARTDRV.EXE", after_ms=5000)
    e.shot("first-desktop")
    shutdown(e)


def run(e, cmd, after_ms=3000, tries=3):
    """The Run box by Win+R: XP's Start menu has several entries on R, so the letter only moves
    between them. The command is typed once the box shows (a busy first start drops keys)."""
    for _ in range(tries):
        e.press("lwin", "r", after_ms=2500)
        if re.search(r"(?i)Type the name of a program|\bOpen\s*:", " ".join(e.ocr_text().split())):
            break
        e.log("  the Run box didn't open: again")
        e.press("esc", after_ms=800)
        e.step(10000)
    e.type(cmd)
    e.press("enter", after_ms=after_ms)


def turn_off(e):
    """Start > Shut Down. 2000's dialog defaults to "Shut down" (Enter); XP's Turn Off Computer
    has Stand By focused, so there it is Turn Off's U (OCR reads that dialog's title, not its
    buttons)."""
    e.press("ctrl", "esc", after_ms=1500)
    e.type("u")
    e.step(4000)
    e.shot("shutdown")
    if re.search(r"(?i)Turn\s*off\s*computer|Stand\s*By", " ".join(e.ocr_text().split())):
        e.type("u")
    else:
        e.press("enter", after_ms=0)


def check_network(e, tries=2):
    """DHCP's address and a ping of the emulator's gateway, read in Notepad."""
    for attempt in range(tries):
        run(e, "cmd /c ping -n 2 10.0.2.2 > C:\\PING.TXT", after_ms=15000)
        run(e, "notepad C:\\PING.TXT", after_ms=6000)
        ok = wait_ocr(e, r"(?i)Reply\s*fr\w*\s*10\.0\.2\.2|bytes=32|TTL=255", 20000, "ping", fail=False)
        e.shot("network")
        e.press("alt", "f4", after_ms=2000)
        if ok:
            run(e, "cmd /c del C:\\PING.TXT", after_ms=5000)
            return
        e.step(30000)
    raise RuntimeError("the gateway doesn't answer a ping from Windows")


def shutdown(e, timeout_ms=300000):
    """Start > Shut Down, whose default is "Shut down": until 86Box exits (ACPI or APM power-off)
    or Windows says the machine can be turned off."""
    try:
        turn_off(e)
        waited = 0
        while waited < timeout_ms:
            e.step(5000)
            waited += 5000
            text = " ".join(e.ocr_text().split()) if e.screen() is None else " ".join(e.screen_text().split())
            if re.search(r"(?i)safe to turn off|now safe to", text):
                return
            if waited % 60000 == 0 and re.search(DESKTOP_ICONS, text):
                e.log("  shutdown: still on the desktop: again")
                e.press("esc", after_ms=1000)
                turn_off(e)
    except EmuError as err:
        if "closed the socket" not in str(err):
            raise
        e.log("  shutdown: the machine powered off")
        if e.proc is not None:
            e.proc.wait(timeout=60)
        e.close()
        return
    e.shot("shutdown-timeout")
    raise RuntimeError(f"Windows didn't shut down within {timeout_ms} ms")


def verify(e, check_net=True):
    """Boot to the desktop with nothing to answer, check the network, shut down; then once more,
    since Winlogon turns autologon off at a logon it doesn't like (a blank DefaultPassword on
    2000), which only the boot after shows."""
    for boot in (1, 2):
        win9xsetup.power_on(e)
        wait_ocr(e, DESKTOP_ICONS + r"|Log On to Windows", 1200000, "desktop")
        e.step(45000)
        text = " ".join(e.ocr_text().split())
        if re.search(FIRST_RUN + r"|Log On to Windows|Press Ctrl.Alt.Del", text):
            e.shot("prompt")
            raise RuntimeError(f"the desktop isn't clean at boot {boot}: {text[:200]}")
        e.shot("desktop")
        if check_net and boot == 1:
            check_network(e)
        shutdown(e)
