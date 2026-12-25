"""OS/2 Warp 4 (8.x, English) from its CD and its three boot diskettes (archive.org item in
manifest.json, id os2-warp4). The CD is High Sierra, not ISO 9660: OS/2 reads it; 7-Zip doesn't.

lib/os2setup.py does the text-mode part. The graphical part, from the keyboard (on each page
the focus starts on the selected radio button or the first field):
  System Configuration (two pages), no printer, the default multimedia settings (VGA, the sound
  card); Type of Activities: Connect directly to a LAN; no File and Print Client (it would log
  on at every boot), no NetWare Client; TCP/IP Services for LAN; DHCP; host name pc86box (with
  every field empty Setup warns that TCP/IP isn't configured); the detected adapter (AMD PCnet
  Family, for 86Box's PCnet cards); Install.
Setup restarts by itself into the desktop with "Welcome to OS/2" open: Remove this window, Close.
"""
import os
import shutil

from lib import os2setup

OS_ID = "os2-warp4"
DISK_MB = None            # the Wizard's size for the preset
MEDIA = "os2-warp4"
DISKS = [f"ibm-os2-warp-version-4-disk{i}.img" for i in range(3)]
ISO = "ibm-os2-warp-version-4.iso"
HOST = "pc86box"
DESKTOP = r"Shredder|\d\d:\d\d:\d\d\s*[AP]M|OS/2\s*System"   # the WarpCenter clock: OCR misses the icon labels
WELCOME = r"Remove\s*this\s*window|easiest\s*way\s*to\s*a\s*connected"


def keys(*seq):
    """An action pressing keys in turn: a str is typed, a tuple is one chord."""
    def act(e):
        for k in seq:
            if isinstance(k, tuple):
                e.press(*k, after_ms=1000)
            else:
                e.type(k)
                e.step(1000)
    return act


NEXT = ("alt", "n")
# Matched by a few words each, the ones OCR gets right on these pages (it misreads the titles,
# "System configurarion", and much of the small print: "File and Prirt Client").
PAGES = [
    (r"hardware\s*and\s*country\s*choices", "config", keys(("enter",))),
    (r"Additional\s*Hardware\s*Support", "config2", keys(("enter",))),
    (r"not\s*install\s*default\s*printer|PSCRIPT\.DRV", "printer", keys(("enter",))),
    (r"install\s*the\s*default\s*settings", "multimedia", keys(("enter",))),
    (r"Connect\s*directly|Type\s*of\s*Activ|remotely\s*using", "activities",
     keys(("tab",), ("down",), ("space",), NEXT)),
    (r"File\s*and\s*Pri\w*\s*Client|Install\s*sharing", "file-print",
     keys(("down",), ("down",), ("space",), NEXT)),
    # OCR has read "Hovell Hetware", "Movell Metware", "Met'v/are".
    (r"[NHM]ovel|[NHM]et\W{0,2}t?\W{0,2}(?:w|v/)?\W{0,2}are|install\s*[NHM]et", "netware", keys(("down",), ("space",), NEXT)),
    (r"modem\s*support", "tcpip", keys(NEXT)),
    (r"DHCP|DDNS", "dhcp", keys(("space",), NEXT)),
    (r"administrator\s*for\s*the|Router|Subnet\s*Mask|Host\s*[NM]ame\b", "host", keys(("tab",), HOST, NEXT)),
    (r"did\s*not\s*configure", "tcpip-warning", keys(("enter",))),
    (r"Change\s*adapter|following\s*network\s*adapter", "adapter", keys(NEXT)),
    (r"factory\s*defaults|switch\s*settings", "adapter-switches", keys(NEXT)),
    (r"Ready\s*to\s*Install|Change\s*drives", "ready", keys(("alt", "i"))),
]


def install(e, ctx):
    disks = []
    for name in DISKS:
        disks.append(os.path.join(ctx.vmdir, name))
        shutil.copy(os.path.join(ctx.media, name), disks[-1])
    e.fdd(0, disks[0])
    e.cd(0, os.path.join(ctx.media, ISO))
    ctx.bios_setup(e)
    os2setup.text_mode(e, disks)
    os2setup.answer_pages(e, PAGES, until=WELCOME)
    e.cd(0, None)
    e.step(20000)
    # Welcome to OS/2: Registration, Tutorial, Close, Remove this window (the 4th tab stop).
    for _ in range(4):
        e.press("tab", after_ms=800)
    e.press("space", after_ms=1000)
    e.press("shift", "tab", after_ms=800)            # Close
    e.press("enter", after_ms=8000)
    e.shot("first-desktop")
    os2setup.shutdown(e)


def verify(e, ctx):
    os2setup.verify(e, DESKTOP, WELCOME + r"|CHKDSK|error", check_net=True)


# Boards where Setup's second stage (MPTS and TCP/IP, "updating the system configuration")
# never finishes, whatever the network and video cards: the 5SG100 (SiS 5511, Pentium 166).
# The installed system runs there, so the install goes on pentium-pro-200's board and the
# disk is then verified, ping included, on the preset's own machine.
DONOR_BOARDS = {"5sg100"}


def vm_shape(preset):
    if preset.get("machine") in DONOR_BOARDS:
        return dict(install_on=dict(machine="vs440fx", cpu=["pentiumpro", 200000000]))
    return {}
