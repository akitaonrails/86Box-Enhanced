"""Red Hat Linux 6.2 (2000) from its CD 1 (archive.org item in manifest.json, id redhat-62),
installed by kickstart.

The CD's own boot floppy (images/boot.img, taken from the pinned ISO) boots "linux ks=floppy",
with ks.cfg added to it (lib/fatdisk.add_to_floppy: it has 2.5 KB free). The answer file: the
whole disk (a small /boot first, so LILO's files sit below cylinder 1024), the "Networked
Workstation" packages from the CD, the network by DHCP on the card the installer finds (pcnet32
for the PCnet cards), US keyboard, the preset's mouse for gpm, no X (the console is the system's
own text mode, and works on every card). The master boots to a text login: root, password 86box
(README).

verify logs in as root, checks that eth0 got an address from DHCP and pings the gateway, and
halts the machine.
"""
import os
import re
import subprocess

from lib import fatdisk, machine as M

OS_ID = "linux-90s"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "redhat-62"
ROOT_PASSWORD = "86box"
LOGIN = r"(?m)^\S+ login:\s*$"
SHELL = r"\[root@\S+ /?\S*\]#\s*$"


def ks_cfg(preset):
    # The mouse lib/machine.write_vm gives the preset: PS/2 where the board has the port.
    ps2 = preset.get("mouse", "ps2" if "PS2ports" in M.MACHINES[preset["machine"]]["buses"].split() else "msserial") == "ps2"
    mouse = "genericps/2" if ps2 else "microsoft --device ttyS0"
    lines = [
        "lang en_US", "keyboard us", "network --bootproto dhcp", "cdrom",
        "zerombr yes", "clearpart --all",
        "part /boot --size 30", "part swap --size 128", "part / --size 800 --grow",
        "install", f"mouse {mouse}", "timezone --utc UTC", "skipx",
        f"rootpw {ROOT_PASSWORD}", "auth --useshadow --enablemd5", "lilo --location mbr",
        "%packages", "@ Networked Workstation",
        "%post",
        # No graphical login (there is no X), and no "Press I to enter interactive startup".
        "sed -e 's/^PROMPT=yes/PROMPT=no/' /etc/sysconfig/init > /tmp/init && cat /tmp/init > /etc/sysconfig/init",
        # LILO boots at once (Shift still gives its prompt): its 5 s timeout never runs out on the
        # FIC VA-503+'s BIOS, which leaves the machine at "LILO boot:".
        "sed -e '/^prompt/d' -e '/^timeout/d' /etc/lilo.conf > /tmp/lilo.conf && cat /tmp/lilo.conf > /etc/lilo.conf && /sbin/lilo",
    ]
    return "".join(f"{l}\n" for l in lines)


def install(e, ctx):
    iso = os.path.join(ctx.media, "rh62-cd1.iso")
    boot = os.path.join(ctx.vmdir, "rh-boot.img")
    with open(boot, "wb") as f:
        subprocess.run(["7z", "e", "-so", iso, "images/boot.img"], stdout=f, check=True)
    # ks.cfg on the boot floppy itself (FAT is case-blind: the installer finds KS.CFG). A second
    # floppy swapped in once the kernel runs races the installer on fast machines.
    fatdisk.add_to_floppy(boot, "KS.CFG", ks_cfg(ctx.preset).encode("ascii"))
    e.fdd(0, boot)
    e.cd(0, iso)
    ctx.bios_setup(e)
    e.wait_text("boot:", 300000)
    e.line("linux ks=floppy", after_ms=2000)
    waited, seen = 0, ""
    while waited < 7200000:
        e.step(10000)
        waited += 10000
        scr = e.screen_text() or ""
        text = " ".join(scr.split())
        if text[:200] != seen:
            e.log(f"  install: {text[:200]}")
            seen = text[:200]
        if "Bad Partition Table" in scr:          # the blank disk has no MBR: Initialize (the default)
            e.press("enter", after_ms=3000)
            continue
        if "Congratulations" in scr:
            e.shot("complete")
            e.fdd(0, None)
            e.cd(0, None)
            e.press("enter", after_ms=5000)
            return
        if re.search(r"(?i)error|failed|cannot|could not|not found", text) and re.search(r"(?i)\bOK\b|Reboot|Back", text) \
                and not re.search(r"(?i)Installing|Formatting|Package", text):
            e.shot("install-error")
            raise RuntimeError(f"the installer stopped:\n{scr}")
    e.shot("install-timeout")
    raise RuntimeError("the Red Hat install didn't finish in 2 hours")


def login(e):
    e.wait_any([LOGIN], 900000)
    e.line("root", after_ms=2000)
    e.wait_text("Password:", 30000)
    e.line(ROOT_PASSWORD, after_ms=3000)
    e.wait_any([SHELL], 60000)


def verify(e, ctx):
    from lib import win9xsetup
    win9xsetup.power_on(e)
    scr = e.wait_any([LOGIN], 900000) and e.screen_text()
    boot_log = scr or ""
    if re.search(r"FAILED|\[\s*FAIL", boot_log):
        e.shot("boot-failed")
        raise RuntimeError(f"a service failed at boot:\n{boot_log}")
    e.shot("login")
    login(e)
    e.line("clear; /sbin/ifconfig eth0 | grep 'inet addr'; ping -c 3 10.0.2.2", after_ms=8000)
    e.wait_any([r"packet loss[\s\S]*" + SHELL], 60000)
    scr = e.screen_text()
    e.shot("network")
    # Any reply will do: SLIRP drops the odd first packet while it learns the guest's address.
    if not re.search(r"inet addr:10\.0\.2\.\d+", scr) or not re.search(r"\b[1-9]\d* packets received", scr):
        raise RuntimeError(f"the network isn't up:\n{scr}")
    e.line("clear; history -c; halt", after_ms=2000)
    if not e.wait_poweroff(180000):
        e.wait_any([r"System halted|Power down"], 60000)
