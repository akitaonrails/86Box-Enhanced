"""Windows 3.1 and Windows for Workgroups 3.11 on a DOS master, with Setup's batch mode.

Every install disk is copied into C:\\WININST first, so Setup never asks for a disk, then
"SETUP /H:BUILDER.SHH" installs without a question (the disks carry a sample SETUP.SHH; ours has its
own name). The system settings file (Windows 3.1
Resource Kit, "Automated Setup") names the machine, display, mouse, keyboard, user and what to do
at the end. The keys are SETUP.INF's own ([machine], [display], [pointing.device],
[keyboard.types]). Afterwards C:\\WININST is deleted and WIN is added to AUTOEXEC.BAT.
"""
import os
import re

from lib import dosextras, dossetup
from lib.emu import wait_ocr

# The newest DOS each preset has a master for, in order of preference.
DOS_BASES = ["msdos-622", "msdos-500", "pcdos-330", "msdos-330"]
PROMPT = r"C:\\[A-Z0-9\\]*>\s*$"


def base_for(preset):
    for b in DOS_BASES:
        if b in preset["os"]:
            return b
    raise ValueError(f"{preset['id']}: no DOS master to install Windows on ({preset['os']})")


def shh(user="86Box User", company="", display="vga", mouse="ps2mouse", wfw=False):
    """The system settings file. Mouse: SETUP.INF's 'ps2mouse' is Microsoft's MOUSE.DRV, which
    drives the PS/2 and the Microsoft serial mice the presets have. wfw: Windows for Workgroups'
    own network (WINNET.INF's wfwnet, version 3.11), with Setup finding the card."""
    lines = ["[sysinfo]", "showsysinfo=no",
             "[configuration]", "machine=ibm_compatible", f"display={display}", f"mouse={mouse}",
             "keyboard=t4s0enha", "language=enu"]
    if wfw:
        lines += ["network=wfwnet/00026000"]
    lines += ["[windir]", "C:\\WINDOWS",
              "[userinfo]", f'"{user}"', f'"{company}"']
    if wfw:
        lines += ["[network]", "MultiNet=", "UserName=USER", "WorkGroup=WORKGROUP",
                  "ComputerName=PC86BOX", "ShowNames=no", "MakeProtocol=no"]
    lines += ["[endinstall]", "configfiles=modify", "endopt=exit"]
    return "".join(f"{l}\r\n" for l in lines)


def transfer(preset, tdir, wfw=False):
    open(os.path.join(tdir, "BUILDER.SHH"), "wb").write(shh(wfw=wfw).encode("cp437"))
    open(os.path.join(tdir, "WIN.ADD"), "wb").write(b"WIN\r\n")


def card_settings(irq, io):
    """Answers for the network card dialogs of Windows for Workgroups Setup ("Please confirm the
    following setting"), for a card at irq and io (lib/machine.NIC_RESOURCES). A key selects the
    first entry of the list that starts with it: "1" is IRQ 10, the first of 10, 11, 12 and 15.
    The port list starts at Setup's own guess, 300h, where the NE2000 and 3C503 sit. OCR can't
    read the highlighted value, so these go by the dialog's text alone."""
    if irq not in (2, 3, 4, 5, 7, 9, 10) or io != 0x300:
        raise ValueError(f"no answer for a card at IRQ {irq}, port {io:#x}")
    def pick(key):
        def act(e, text):
            if key:
                e.press("home", after_ms=300)   # the search starts after the selected entry
                e.type(key)
                e.step(500)
            e.press("enter", after_ms=3000)
        return act
    def keep(e, text):
        e.type("n")                         # "Do you want to select a different setting?" No
        e.step(3000)
    # Setup warns that IRQ 10 is "used by another card or device": nothing in these machines is.
    # And that IRQ 3 is COM2's: the 3C503 sits there, and these machines have no COM2 device.
    return [(r"(?i)being used by another card|is associated with COM\d", keep),
            (r"confirm the following setting.{0,40}(?i:i\w*rupt)", pick(str(irq)[0])),
            (r"confirm the following setting", pick(None))]


def copy_disks(e, disks, drive=0):
    """From the C:\\> prompt: every install disk into C:\\WININST, so Setup never asks for one.
    drive: the floppy drive that reads them (1, B:, for 3.5" disks where A: is a 5.25" drive)."""
    e.wait_any([dossetup.PROMPT_C], 300000)
    e.line("MD C:\\WININST", after_ms=1500)
    for d in disks:
        e.fdd(drive, d)
        e.step(1000)
        e.line(f"COPY {'AB'[drive]}:*.* C:\\WININST", after_ms=3000)
        e.wait_any([r"(?i)\d+ File\(s\) copied\s*\n.*" + PROMPT], 1800000)
    e.fdd(drive, None)


def drive_for_35(fdds):
    """The drive (0 for A:, 1 for B:) that reads 3.5" disks."""
    for n, t in enumerate(fdds):
        if t and t.startswith("35"):
            return n
    raise ValueError(f"no 3.5-inch floppy drive among {fdds}")


def remove_wininst(e):
    e.line("CD \\", after_ms=1000)
    e.line("DEL C:\\WININST\\*.*", after_ms=1500)
    e.dialog([(r"(?i)are you sure \(Y/N\)\?\s*$", lambda em, m: (em.type("Y"), em.press("enter", after_ms=5000), "done")[2])],
             timeout_ms=60000)
    e.wait_any([dossetup.PROMPT_C], 300000)
    e.line("RD C:\\WININST", after_ms=1500)


def run(e, ctx, disks, timeout_ms=3600000, answers=()):
    """From the base master's C:\\> prompt: copy the disks, run Setup in batch mode, clean up.
    answers: (regex, action(e, ocr_text)) for dialogs Setup stops at in its graphical part."""
    copy_disks(e, disks)
    e.fdd(0, ctx.transfer_floppy)
    e.step(1000)
    e.line("COPY A:\\BUILDER.SHH C:\\WININST", after_ms=1500)
    e.wait_any([PROMPT], 60000)
    e.fdd(0, None)
    e.line("C:", after_ms=500)
    e.line("CD \\WININST", after_ms=1000)
    e.line("SETUP /H:BUILDER.SHH", after_ms=5000)
    # Batch Setup copies, switches to its graphical part, and returns to the prompt at the end.
    # Done when it is back at a DOS prompt (it ends in C:\\WINDOWS) after its graphical part.
    waited, graphical, seen = 0, False, ""
    while waited < timeout_ms:
        e.step(5000)
        waited += 5000
        if e.screen() is None:
            graphical = True
            if waited % 10000 == 0:
                text = " ".join(e.ocr_text().split())
                if text[:300] != seen:      # what Setup shows, in the log, when it changes
                    e.log(f"  setup screen: {text[:300]}")
                    e.shot("setup")
                    seen = text[:300]
                for pattern, action in answers:
                    if re.search(pattern, text):
                        action(e, text)
                        break
        elif graphical and e.wait_any([PROMPT], 1000, fail=False) == 0:
            break
    else:
        e.shot("setup-timeout")
        raise RuntimeError(f"Windows Setup didn't return to DOS in {timeout_ms} ms:\n{e.any_text()}")
    e.shot("setup-done")
    remove_wininst(e)
    e.fdd(0, ctx.transfer_floppy)
    e.step(1000)
    dosextras.append(e, "AUTOEXEC.BAT", "A:\\WIN.ADD")
    e.fdd(0, None)


def verify(e, ctx):
    """Boot: AUTOEXEC.BAT starts Windows; wait for Program Manager (OCR of the desktop)."""
    e.fdd(0, None)
    e.cmd("reset hard")
    waited = 0
    while waited < 600000:
        e.step(5000)
        waited += 5000
        if e.screen() is None and "Program Manager" in e.ocr_text():
            return
    e.shot("no-program-manager")
    raise RuntimeError("Windows didn't reach Program Manager:\n" + e.any_text())


def drop_dos_network(e):
    """Take the base master's packet driver and DHCP out of AUTOEXEC.BAT (every line naming
    C:\\NET\\), for a Windows whose own network drives the card."""
    for cmd in ('FIND /V "C:\\NET\\" < C:\\AUTOEXEC.BAT > C:\\BUILDER.TMP', "DEL C:\\AUTOEXEC.BAT",
                "REN C:\\BUILDER.TMP AUTOEXEC.BAT"):
        e.line(cmd, after_ms=1500)
        e.wait_any([dossetup.PROMPT_C], 60000)


# ------------------------------------------------------------------ Windows for Workgroups 3.11
def first_logon(e):
    """The first start asks for a network logon: a blank password, saved in a new password file,
    after which Windows starts without asking."""
    wait_ocr(e, r"(?i)logon name", 600000, "logon")
    e.press("enter", after_ms=3000)                     # blank password
    wait_ocr(e, r"(?i)password-list file", 60000, "logon")
    e.press("enter", after_ms=3000)                     # Yes, create one
    wait_ocr(e, r"(?i)confirm.{0,20}password", 60000, "logon")
    e.press("enter", after_ms=3000)                     # blank, confirmed
    wait_ocr(e, r"Program Manager", 120000, "logon")


def run_program(e, command):
    """File, Run in Program Manager."""
    e.press("alt", "f", after_ms=800)
    e.press("r", after_ms=1500)
    e.type(command)
    e.press("enter", after_ms=3000)


def add_tcpip32(e, floppy):
    """Network Setup, from Program Manager: add Microsoft TCP/IP-32 3.11b (manifest id tcp32b,
    on the floppy in A:) to the card, with DHCP; Setup then restarts the machine."""
    e.fdd(0, floppy)
    run_program(e, "WINSETUP.EXE")
    wait_ocr(e, r"Windows Setup|Display:|Network:", 60000, "tcpip")
    e.press("alt", "o", after_ms=1000)
    e.press("n", after_ms=3000)                          # Change Network Settings
    wait_ocr(e, r"Network Setup|Network Settings|Network Drivers:", 60000, "tcpip")
    e.press("alt", "d", after_ms=3000)                   # Drivers
    wait_ocr(e, r"Add Adapter|Add Protocol|Network Drivers", 60000, "tcpip")
    e.press("alt", "p", after_ms=3000)                   # Add Protocol
    wait_ocr(e, r"Unlisted or Updated|Add Network Protocol|protocol to add", 60000, "tcpip")
    e.press("enter", after_ms=3000)                      # Unlisted or Updated, the first entry
    wait_ocr(e, r"Install Driver|vendor-provided|driver disk in", 60000, "tcpip")
    e.press("enter", after_ms=4000)                      # from A:\
    wait_ocr(e, r"TCP/IP-32|Unlisted or Updated Protocol\s+Protocols", 60000, "tcpip")
    e.press("enter", after_ms=5000)
    wait_ocr(e, r"Network Drivers.*TCP/IP|Set As Default", 60000, "tcpip")
    e.press("enter", after_ms=3000)                      # Close
    e.press("enter", after_ms=6000)                      # OK: Setup copies the files
    wait_ocr(e, r"TCP/IP Configuration|Automatic DHCP|Primary WINS", 120000, "tcpip")
    e.press("alt", "e", after_ms=3000)                   # Enable Automatic DHCP Configuration
    wait_ocr(e, r"(?i)enable DHCP|DHCP protocol will", 60000, "tcpip")
    e.press("enter", after_ms=2000)                      # Yes
    e.press("enter", after_ms=6000)                      # OK
    wait_ocr(e, r"(?i)modified your|SYSTEM\.000|PROTOCOL\.000", 120000, "tcpip")
    e.press("enter", after_ms=4000)
    wait_ocr(e, r"(?i)Restart your computer|Restart Computer|quit Windows and restart", 60000, "tcpip")
    e.fdd(0, None)
    e.press("enter", after_ms=5000)                      # Restart Computer


def check_tcpip(e, prompt=r"C:\\>\s*$"):
    """In Windows: IPCONFIG and a ping of the emulator's gateway, into files; then exit to DOS
    and read them. Raises unless DHCP gave an address and the gateway answered."""
    # Windows' own restart doesn't reset every board (the AMI 486 of os2-warp3-workstation): it
    # then asks for Ctrl+Alt+Del, as on real hardware.
    text = wait_ocr(e, r"Program Manager|Press Ctrl-Alt-Del again", 600000, "net")
    if "Ctrl-Alt-Del" in text:
        e.log("  Windows' restart didn't reset the machine: Ctrl+Alt+Del")
        e.press("ctrl", "alt", "del", after_ms=2000)
        wait_ocr(e, r"Program Manager", 600000, "net")
    run_program(e, "COMMAND /C IPCONFIG > C:\\IPCFG.TXT")
    e.step(10000)
    run_program(e, "COMMAND /C PING 10.0.2.2 > C:\\PING.TXT")
    e.step(15000)
    e.press("alt", "f4", after_ms=2000)
    e.press("enter", after_ms=8000)                      # end the Windows session
    e.wait_any([prompt], 60000)
    e.line("CLS", after_ms=500)
    e.line("TYPE C:\\IPCFG.TXT", after_ms=1500)
    e.line("TYPE C:\\PING.TXT", after_ms=1500)
    text = e.screen_text()
    e.shot("network")
    if not re.search(r"IP Address[ .:]*10\.0\.2\.\d+", text) or "Reply from 10.0.2.2" not in text:
        raise RuntimeError(f"TCP/IP-32 isn't working:\n{text}")
    e.line("DEL C:\\IPCFG.TXT", after_ms=1000)
    e.line("DEL C:\\PING.TXT", after_ms=1000)
