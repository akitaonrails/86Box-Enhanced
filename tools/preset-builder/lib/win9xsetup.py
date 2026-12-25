"""Windows 95, 98 and Me from their CDs, unattended with an MSBATCH.INF answer file.

The machine boots the OS's own startup floppy in A: (CD-ROM driver and MSCDEX included); a transfer
floppy holds MSBATCH.INF. From the floppy's prompt: FDISK (one primary partition,
FAT32 where the OS has it), FORMAT C:, the CD's setup folder copied to C:\\<folder> (so Setup and
later driver installs never ask for the CD), then SETUP with the answer file. The floppies come out
once Setup's graphical part starts, so its restarts boot from the hard disk. The first start asks
for a logon once: a blank password, after which Windows starts without asking.

The answer file keys are the Windows 95 Resource Kit's (chapter 5, "Custom, Automated, and Push
Installations") and the Windows 98 Resource Kit's MSBATCH.INF reference.
"""
import os
import re

from lib import fatdisk, machine as M
from lib.emu import wait_ocr
from lib.emu import EmuError

# Imported after the first logon (Setup ignores an answer file's AddReg): Windows Logon as the
# primary logon, so a blank password never asks again; no Welcome screen (Windows 95's tips); and
# Internet Explorer's Internet Connection Wizard marked done (Windows Me opens it at the first start).
BUILDER_REG = """REGEDIT4

[HKEY_LOCAL_MACHINE\\Network\\Logon]
"PrimaryProvider"=""

[HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Tips]
"Show"=hex:00,00,00,00

[HKEY_CURRENT_USER\\Software\\Microsoft\\Internet Connection Wizard]
"Completed"=hex:01,00,00,00
"""
USER = "User"

PROMPT = r"[A-Z]:\\[^>\n]*>\s*$"


def msbatch(key=None, timezone="GMT", extra=""):
    """The answer file: Express setup, no startup disk, Client for Microsoft Networks and TCP/IP
    with DHCP on the detected card, a named machine in WORKGROUP, and no Welcome screen.

    key: the ProductKey line (Windows 98 and Me). Windows 95 takes ProductID, documented as digits
    only: with an OEM key there Setup drops the whole script, so its recipe types the key into the
    Certificate of Authenticity page instead. [Network] names are unquoted (quotes become part of
    the name, which Windows then rejects; Microsoft KB 170846).
    """
    lines = [
        # Setup reads an INF only with the Windows 9x signature; [BatchSetup] is what BATCH.EXE writes.
        "[BatchSetup]", "Version=3.0 (32-bit)",
        "[Version]", 'Signature="$CHICAGO$"',
        "[Setup]", "Express=1", "ShowEula=0", "NoDirWarn=1", 'InstallDir="C:\\WINDOWS"', "InstallType=1",
        "EBD=0", "ChangeDir=0", "OptionalComponents=1", "Network=1", "System=0", "CCP=0",
        "CleanBoot=0", "Display=0", "PenWinWarning=0", "Uninstall=0", "VRC=0", "NoPrompt2Boot=1",
        f'TimeZone="{timezone}"', "Restart=1"] + ([f'ProductKey="{key}"'] if key else []) + [
        "[NameAndOrg]", 'Name="86Box User"', 'Org="86Box"', "Display=0",
        "[Network]", "ComputerName=PC86BOX", "Workgroup=WORKGROUP", "Description=86Box",
        "Display=0", "Protocols=MSTCP", "IgnoreDetectedNetCards=0", "Security=share",
        "[MSTCP]", "DHCP=1",
        "[Printers]",                       # present and empty: no Add Printer Wizard
    ]
    return "".join(f"{l}\r\n" for l in lines) + extra


def write_transfer(vmdir, fdd_type, files):
    """A transfer floppy holding files {name: text}."""
    tdir = os.path.join(vmdir, "transfer-b")
    os.makedirs(tdir, exist_ok=True)
    for name, text in files.items():
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")
        open(os.path.join(tdir, name), "wb").write(text.encode("cp437"))
    path = os.path.join(vmdir, "transfer-b.img")
    fatdisk.make_floppy(tdir, path, fdd_type)
    return path


def text_steps(e, rules, timeout_ms, done):
    """Answer text-mode prompts (each rule: regex over the screen, action) until done(screen)."""
    waited, last = 0, None
    while waited <= timeout_ms:
        scr = e.screen_text() or ""
        if done(scr):
            return scr
        for pat, action in rules:
            m = re.search(pat, scr, re.S)
            if m and scr != last:
                e.log(f"  prompt: {m.group(0)[-60:]!r}")
                last = scr
                action(e, m)
                break
        e.step(1000)
        waited += 1000
    e.shot("text-timeout")
    raise RuntimeError(f"no end to the prompts in {timeout_ms} ms:\n{e.screen_text()}")


def vm_shape(preset):
    """Windows 95 Setup doesn't detect a plain NE2000 and installs no network at all: ISA-only
    boards get a 3Com EtherLink III (3C509B) in Plug and Play mode, which Windows 95, 98 and Me
    find and have a driver for (NET3COM.INF, ISAPNP\\TCM5094). PCI boards keep the PCnet."""
    if M.net_card(preset) == "ne2k":
        return dict(preset=dict(net="3c509b"))
    return {}


def install(e, ctx, boot, folder, files, switches, answers=(), at_prompt=lambda e: None,
            cd_drive=lambda e: "R", name_filled=False, after=()):
    """The whole install: boot the startup floppy (boot, with the CD in), FDISK, FORMAT C:, copy
    the CD's <folder> and the transfer files (files: {name: text}) to C:\\<folder>, run Setup to
    the first desktop, then after_setup(), which also runs the commands in after. at_prompt(e)
    runs after each start of the floppy (a boot menu, say) and leaves it at its prompt;
    cd_drive(e) names the CD's drive letter then."""
    from lib import machine as M, win9xdrivers
    # A card Windows has no driver for: the vendor's goes into Setup's folder, which the answer
    # file's DevicePath=1 makes Setup search, and the desktop starts at 800x600 in 16 bits.
    drv_iso = win9xdrivers.driver_iso(ctx, win9xdrivers.setup_names(ctx.iso, folder))
    if drv_iso:
        files = dict(files)
        files["MSBATCH.INF"] = files["MSBATCH.INF"].replace("NoPrompt2Boot=1\r\n", "NoPrompt2Boot=1\r\nDevicePath=1\r\n")
        assert "DevicePath=1" in files["MSBATCH.INF"]
        files["BUILDER.REG"] = files["BUILDER.REG"] + win9xdrivers.DISPLAY_REG
        e.log(f"  display driver: {win9xdrivers.driver(ctx.preset, ctx.os_id)[0]}")
    transfer = write_transfer(ctx.vmdir, M.period_fdds(ctx.preset)[0], files)
    # The CD goes in at the floppy's prompt, not before: BIOSes that boot a CD first (IBM Aptiva,
    # Sony VAIO) start the Windows 98 CD's own menu, whose default boots the empty hard disk.
    e.fdd(0, boot)
    e.cd(0, None)
    ctx.bios_setup(e)
    at_prompt(e)
    e.wait_any([PROMPT], 300000)
    fdisk(e, at_prompt)
    e.cd(0, ctx.iso)                     # MSCDEX loaded with the drive empty; R: sees it now
    e.step(3000)
    format_c(e)
    copy_setup(e, f"{cd_drive(e)}:\\{folder}", folder, boot, transfer)
    if drv_iso:
        e.cd(0, drv_iso)
        e.step(4000)
        e.line(f"COPY {cd_drive(e)}:\\*.* C:\\{folder}", after_ms=3000)
        e.wait_any([r"file\(s\) copied\s*\n" + PROMPT], 300000)
        e.cd(0, ctx.iso)
        e.step(3000)
    run_setup(e, folder, switches=switches, answers=answers, name_filled=name_filled)
    after_setup(e, folder, after)


def fdisk(e, at_prompt=lambda e: None):
    """One primary partition over the whole disk, FAT32 if FDISK offers it, then a restart (from
    the floppy still in A:)."""
    e.line("FDISK", after_ms=3000)
    key = lambda k: (lambda em, m: em.press(k, after_ms=1500))   # noqa: E731
    text_steps(e, [
        (r"large disk support.*\[[YN]\]\s*$", lambda em, m: em.line("Y", after_ms=1500)),
        (r"Do you wish to use the maximum.*\[Y\]", key("enter")),
        (r"(?s)Create Primary DOS Partition.*Enter choice: \[1\]", key("enter")),
        (r"(?s)FDISK Options.*Enter choice: \[1\]", key("enter")),
        (r"Press any key when ready|Insert Windows startup disk", key("enter")),
        (r"Press Esc to continue", key("esc")),
        (r"Press Esc to exit FDISK", key("esc")),
    ], 600000, done=lambda s: "Starting Windows" in s or re.search(PROMPT, s) and "FDISK" not in s[-200:])
    e.cmd("reset hard")                  # the new partition gets its drive letter at the next boot
    e.step(5000)
    at_prompt(e)
    e.wait_any([PROMPT], 300000)


def format_c(e):
    e.line("FORMAT C:", after_ms=3000)
    text_steps(e, [
        (r"Proceed with Format \(Y/N\)\?\s*$", lambda em, m: em.line("Y", after_ms=3000)),
        (r"Volume label.*\?\s*$", lambda em, m: em.press("enter", after_ms=3000)),
    ], 3600000, done=lambda s: re.search(r"bytes available on disk[\s\S]*" + PROMPT, s))


def copy_setup(e, src, folder, boot, transfer):
    """Copy the CD's setup folder (e.g. R:\\WIN95) to C:\\<folder>, then the transfer floppy's
    files, swapped into A: for the copy (a BIOS may report one floppy drive, which
    makes B: the same drive)."""
    e.line(f"MD C:\\{folder}", after_ms=1500)
    e.line(f"COPY {src}\\*.* C:\\{folder}", after_ms=5000)
    e.wait_any([r"file\(s\) copied\s*\n" + PROMPT], 3600000)
    e.fdd(0, transfer)
    e.step(1500)
    e.line(f"COPY A:\\*.* C:\\{folder}", after_ms=2000)     # MSBATCH.INF, BUILDER.REG
    e.wait_any([r"file\(s\) copied\s*\n" + PROMPT], 60000)
    e.fdd(0, boot)                       # COMMAND.COM reloads from A:
    e.step(1500)


def run_setup(e, folder, switches="/IS", timeout_ms=7200000, answers=(), name_filled=False):
    """Start Setup with the answer file; take the floppies out once its graphical part runs;
    wait for the desktop, answering the first logon. answers: (regex, action(e, text)) for any
    dialog Setup stops at."""
    e.line(f"C:\\{folder}\\SETUP.EXE C:\\{folder}\\MSBATCH.INF {switches}", after_ms=10000)
    waited, seen, ejected, blank, last = 0, "", False, 0, None
    hw_same, hw_resets = 0, 0
    while waited < timeout_ms:
        e.step(10000)
        waited += 10000
        rows = e.screen()
        if rows is not None:                             # DOS, or a text-mode boot
            # Some boards hang on a (nearly) blank screen when Setup restarts them, after it has
            # written everything out: a FIC VA-502 on an empty screen, an Intel AL440LX on "??".
            # Power-cycle them, as a person would.
            content = "".join(rows).strip()
            stuck = ejected and len(content) <= 10 and content == last
            blank, last = (blank + 10000 if stuck else 0), content
            if blank >= 90000:
                e.log(f"  stuck at Setup's restart for 90 s ({content!r}): hard reset")
                e.cmd("reset hard")
                blank = 0
            continue
        blank = 0
        if not ejected:
            e.fdd(0, None)
            # Setup runs from C:\<folder> and needs no CD. Left in, it boots first at each of
            # Setup's restarts on a BIOS that boots CDs first (Compaq Presario 4500), whose El
            # Torito floppy emulation keeps INT 13h/40h hooked after the CD menu's "Boot from
            # Hard Disk": when hsflop.pdr loads, Windows aborts a test INT 13h halfway through
            # that hook, and the next INT 40h crashes in it.
            e.cd(0, None)
            ejected = True
        text = " ".join(e.ocr_text().split())
        changed = text[:300] != seen
        if changed:
            e.log(f"  setup screen: {text[:300]}")
            e.shot("setup")
            seen = text[:300]
        # "If your computer stops responding for a long time, turn it off and then back on": a
        # device's detection can hang (the SiS boards: Compaq Presario K6-2, ME99), so can a
        # start on its logo (Compaq Presario 4500). Setup's Safe Recovery then skips what hung.
        hw_same = 0 if changed else hw_same + 10000
        if hw_same >= 600000 and hw_resets < 3:
            e.log("  Setup's screen unchanged for 10 min: power-cycle (Safe Recovery)")
            e.cmd("reset hard")
            hw_same, hw_resets = 0, hw_resets + 1
            continue
        if re.search(r"(?i)Enter Network Password|network\s*passw\w*\s*for|Welcome to Windows.*password|Windows Logon|"
                     r"Type a user name and password|Enter Windows Password|name to identi\w* yourself", text):
            logon(e, name_filled)
            continue
        for pattern, action in answers:
            if re.search(pattern, text):
                action(e, text)
                break
        else:
            if desktop(text):
                return
    e.shot("setup-timeout")
    raise RuntimeError(f"Windows Setup didn't reach the desktop in {timeout_ms} ms")


# The desktop icons' labels, as OCR reads them on the teal background ("MyComputer", "RecyeBin").
DESKTOP_ICONS = r"My\s*Comp|Recy\w*\s*Bin|Network\s*Neig|My\s*Netw"


def desktop(text):
    """The desktop is up: its icons and Start button, or the first start's Welcome window, which
    only opens on the desktop (OCR can lose the icon labels on the teal background then)."""
    if re.search(r"Welcome to Windows", text) and re.search(r"Windows Tour|Did you know|What.s New|Register Now|Discover Windows", text):
        return True
    if re.search(DESKTOP_ICONS, text) and re.search(r"\bStart\b", text):
        return True
    # At 800x600 and above OCR can miss the small Start button: two icon labels do.
    labels = {m.group(0)[:5].lower().replace(" ", "") for m in re.finditer(DESKTOP_ICONS, text)}
    return len(labels) >= 2


def logon(e, name_filled=False):
    """The first logon: a user name and a blank password, which Windows asks to confirm once
    when it makes the password file. Windows 95 leaves the name empty with the focus on it;
    Windows 98 fills it in from [NameAndOrg] and puts the focus on the password (name_filled).
    The dialog's labels have no mnemonics."""
    e.log("  logon: blank password")
    if not name_filled:
        e.press("home")
        e.press("shift", "end")
        e.type(USER)
    e.press("enter", after_ms=4000)
    text = " ".join(e.ocr_text().split())
    if re.search(r"(?i)confirm", text):
        e.press("enter", after_ms=4000)


def identify(e, text=""):
    """First start, "You must provide computer and workgroup names": Setup applies an answer
    file's [Network] only when it detected the card itself, and a PCI card is found later, at
    the first start. Name the machine and add TCP/IP (DHCP is its default) in the Network
    dialog that follows the message."""
    e.press("enter", after_ms=5000)
    wait_ocr(e, r"Computer name|Identification|Workgroup", 60000, "identification")
    e.type("PC86BOX")
    e.press("tab")
    e.type("WORKGROUP")
    e.press("tab")
    e.type("86Box")
    e.press("ctrl", "shift", "tab", after_ms=2000)        # to Configuration
    e.press("alt", "a", after_ms=3000)                    # Add...
    wait_ocr(e, r"Component Type|type of network component|Adapter.*Protocol", 30000, "component-type")
    e.type("p")                                           # Protocol
    e.press("enter", after_ms=4000)
    wait_ocr(e, r"Network Protocol|Manufacturers|Have Disk", 30000, "protocols")
    e.type("m")                                           # Microsoft
    e.press("tab", after_ms=500)
    e.type("t")                                           # TCP/IP
    e.step(1000)
    e.shot("tcpip")
    e.press("enter", after_ms=5000)
    e.shot("network")
    e.press("enter", after_ms=5000)                       # Close


def run(e, cmd, after_ms=3000, tries=3):
    """Start > Run. Windows busy at a first start can drop the keys, and an R that misses the
    Start menu opens the Recycle Bin: the command is typed only once the Run box shows."""
    for _ in range(tries):
        e.press("ctrl", "esc", after_ms=1500)
        e.type("r")
        e.step(2000)
        if re.search(r"(?i)Type the name of a program|\bOpen\s*:", " ".join(e.ocr_text().split())):
            break
        e.log("  Start > Run didn't open: again")
        for _ in range(2):
            e.press("esc", after_ms=800)
        if re.search(r"File\s+Edit\s+View", " ".join(e.ocr_text().split())):
            e.press("alt", "f4", after_ms=1500)        # the folder window the R opened
        e.step(10000)
    e.type(cmd)
    e.press("enter", after_ms=after_ms)


def after_setup(e, folder, after=()):
    """At the first desktop, once Setup's first start has settled: close the Welcome screen,
    import BUILDER_REG, run the recipe's own commands (after), shut down.

    Windows 98's Welcome screen takes no Esc, only its Close button (Alt+C)."""
    e.step(30000)
    if re.search(r"(?i)Show\s*this\s*screen", " ".join(e.ocr_text().split())):
        e.press("alt", "c", after_ms=3000)
    else:
        e.press("esc", after_ms=3000)
    run(e, f"regedit /s C:\\{folder}\\BUILDER.REG", after_ms=5000)
    for cmd in after:
        run(e, cmd, after_ms=10000)
    shutdown(e)                          # writes the registry out before the next start


def check_network(e, tries=2):
    """Ping the emulator's gateway from Windows (TCP/IP got its address from DHCP). Typed while
    Windows is still busy starting, the Run box can lose the command: then Notepad finds no
    PING.TXT, and the ping runs again."""
    for attempt in range(tries):
        run(e, "command /c ping -n 2 10.0.2.2 > C:\\PING.TXT", after_ms=15000)
        run(e, "notepad C:\\PING.TXT", after_ms=6000)
        ok = wait_ocr(e, r"(?i)Reply\s*fr\w*\s*10\.0\.2\.2|bytes=32|TTL=255", 20000, "ping", fail=False)
        e.shot("network")
        if ok:
            e.press("alt", "f4", after_ms=2000)
            run(e, "command /c del C:\\PING.TXT", after_ms=5000)
            return
        missing = re.search(r"(?i)Cannot find", " ".join(e.ocr_text().split()))
        if not missing:
            e.press("alt", "f4", after_ms=2000)
            break
        e.press("alt", "n", after_ms=3000)                # No, don't create it
        if re.search(r"Untitled\s*-\s*Notepad", " ".join(e.ocr_text().split())):
            e.press("alt", "f4", after_ms=2000)
        e.step(30000)
    raise RuntimeError("the gateway doesn't answer a ping from Windows")


def shutdown(e, timeout_ms=300000):
    """Shut Windows down, until it says the machine can be turned off or powers it off (Windows
    98 on an ACPI board; 86Box exits then): a master shut down any other way starts with
    ScanDisk. RUNDLL32 USER.EXE,ExitWindows rather than the Shut Down dialog, which on Windows 98
    lags behind the keyboard and defaults to Stand by."""
    try:
        def resets():
            st = e.cmd("info")
            return st["hard_resets"] + st["soft_resets"]
        run(e, "rundll32 user.exe,ExitWindows", after_ms=0)
        waited, hung, idle = 0, 0, 0
        resets0 = resets()
        while waited < timeout_ms:
            # One-second steps, to stop within a second of a reset: a few seconds later the BIOS
            # (Compaq Presario 4500) has started Windows again, and a start cut short there
            # makes the next one Safe mode.
            restarted = False
            for _ in range(5):
                e.step(1000)
                if resets() != resets0:
                    restarted = True
                    break
            waited += 5000
            text = " ".join(e.ocr_text().split())
            if re.search(r"(?i)safe to turn off", text):
                return
            # A board whose power-off 86Box turns into a reset (Compaq Presario 4500): Windows
            # has shut down and written its disks.
            if restarted:
                e.log("  shutdown: the machine restarted instead of powering off: turn it off")
                e.stop()
                e.close()
                return
            # Windows still busy after its first start can drop the Start > Run keys (Compaq
            # Presario 4500): the plain desktop a minute later means ask again.
            idle = idle + 5000 if re.search(DESKTOP_ICONS, text) and not re.search(r"(?i)shutting|Run\b", text) else 0
            if idle >= 60000:
                # Or Windows 95 took RUNDLL32's arguments for a log-off (Compaq Presario 4500):
                # then its Shut Down dialog, whose default there is "Shut down the computer?".
                e.press("esc", after_ms=1000)
                e.press("ctrl", "esc", after_ms=1500)
                e.type("u")
                e.step(4000)
                dlg = " ".join(e.ocr_text().split())
                if re.search(r"(?i)Are you sure you want to|down the computer\?", dlg) and not re.search(r"(?i)Stand\s*by", dlg):
                    e.log("  shutdown: still on the desktop after a minute: the Shut Down dialog")
                    e.press("alt", "s", after_ms=1000)          # "Shut down the computer?"
                    e.press("enter", after_ms=0)
                else:
                    e.log("  shutdown: still on the desktop after a minute: again")
                    e.press("esc", after_ms=1000)
                    e.press("esc", after_ms=1000)
                    run(e, "rundll32 user.exe,ExitWindows", after_ms=0)
                idle = 0
            # Windows 98 on a board whose APM power-off 86Box doesn't do (Sony VAIO PCV-90)
            # stays on its "shutting down" screen, after the disks are written out (the next
            # start runs no ScanDisk): turn it off.
            hung = hung + 5000 if re.search(r"(?i)shutting\s*down", text) else 0
            if hung >= 60000:
                e.log("  shutdown: still at 'Windows is shutting down' after 60 s: power off")
                e.stop()
                e.close()
                return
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


def power_on(e):
    """Start the machine again from its hard disk: reset it, or start 86Box if Windows powered it
    off. The drives are emptied first (86Box starts held, so before anything runs): a BIOS that
    boots CDs first would start the install CD."""
    if not e.alive():
        e.start(detach=getattr(e, "detached", True))
    e.fdd(0, None)
    e.cd(0, None)
    e.cmd("reset hard")


def verify(e, check_net=True):
    """Boot to the desktop with nothing to answer, check the network, shut down."""
    power_on(e)
    text = wait_ocr(e, DESKTOP_ICONS + r"|Enter Network Password|Welcome", 900000, "desktop")
    e.step(30000)                        # what starts with Windows has opened by then
    text = " ".join(e.ocr_text().split())
    clean_desktop(e, text)
    e.shot("desktop")
    if check_net:
        check_network(e)
        clean_desktop(e, " ".join(e.ocr_text().split()))   # nothing opened meanwhile, either
    shutdown(e)


def clean_desktop(e, text):
    if re.search(r"Enter Network Password|Welcome to Windows|Did you know|Internet Connection Wizard", text):
        e.shot("prompt")
        raise RuntimeError(f"the desktop isn't clean at boot: {text[:200]}")
