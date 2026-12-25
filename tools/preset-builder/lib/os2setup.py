"""OS/2 Warp 3 and 4, installed from their own diskettes and CD and answered from the screens.

No response file: RSPINST.EXE and SAMPLE.RSP are packed (OS/2 PACK2) inside the CD's diskette
images, which only OS/2's own UNPACK opens.

The text-mode part is the same on both:
  1. the diskettes up to "Welcome to OS/2", Advanced Installation > Accept predefined
     installation partition (the whole disk), restart: Easy Installation refuses a disk with no
     partition ("Drive C Too Small");
  2. the diskettes again, Easy Installation: files from the CD, "Remove the diskette", restart.
The graphical part differs (recipes/os2_warp3.py, os2_warp4.py).

The Desktop is driven from the keyboard: Ctrl+Esc (Window List) > Desktop, Ctrl+\\ (select
nothing, so Shift+F10 opens the Desktop's own menu), a letter selects the first icon with it.
OS/2 reopens the folders that were open at shutdown, so whatever the builder opens it closes.
"""
import re

from lib import win9xsetup
from lib.emu import wait_ocr

SAFE = r"safe\s*to\s*turn\s*off"


def diskettes(e, disks):
    """Boot disk in A: at power on; each "Insert the OS/2 Diskette N" gets disks[N], until the
    choice of Easy or Advanced Installation."""
    for n in range(1, len(disks)):
        e.wait_any([rf"Insert the OS/2 Diskette {n}\b"], 300000)
        e.fdd(0, disks[n])
        e.step(1000)
        e.press("enter", after_ms=5000)
    # Warp 4 (and Warp Connect) show a Welcome! page first.
    if e.wait_any([r"1\. Easy Installation", r"Welcome!"], 300000) == 1:
        e.press("enter", after_ms=5000)
        e.wait_any([r"1\. Easy Installation"], 120000)
    e.step(2000)


def text_mode(e, disks):
    """Partition, restart, Easy Installation, the files from the CD; returns at the restart into
    the graphical part."""
    diskettes(e, disks)
    e.press("down", after_ms=500)                    # Advanced: it partitions an empty disk
    e.press("enter", after_ms=5000)
    e.wait_any([r"Accept predefined installation partition"], 120000)
    e.press("enter", after_ms=5000)
    e.wait_any([r"partitioning is complete"], 120000)
    e.fdd(0, disks[0])
    e.step(1000)
    e.press("enter", after_ms=5000)
    diskettes(e, disks)
    e.press("enter", after_ms=10000)                 # Easy Installation
    e.wait_any([r"Remove the diskette from drive A\.\s+Then, press Enter",
                r"Remove the diskette and\s+press Enter to restart"], 3600000)
    e.fdd(0, None)
    e.step(1000)
    e.press("enter", after_ms=30000)


def answer_pages(e, pages, until, timeout_ms=3 * 3600 * 1000, label="setup"):
    """pages: (regex, name, action) in screen order; each is answered once, when OCR shows it
    (the last match wins: dialogs open over the page they come from). Returns when until
    matches."""
    done, waited = set(), 0
    while waited < timeout_ms:
        # OCR reads some spaces as "_" ("IDo_not install default printer").
        text = " ".join(e.ocr_text().replace("_", " ").split())
        if re.search(until, text, re.I):
            return text
        hit = None
        for pat, name, action in pages:
            if name not in done and re.search(pat, text, re.I):
                hit = (name, action)
        if hit:
            e.log(f"  {label}: {hit[0]}")
            e.shot(hit[0])
            done.add(hit[0])
            hit[1](e)
            e.step(15000)
            waited += 15000
            continue
        e.step(10000)
        waited += 10000
    raise RuntimeError(f"OS/2 Setup didn't reach /{until}/ in {timeout_ms} ms")


def desktop(e):
    """Focus the Desktop with nothing selected."""
    e.press("ctrl", "esc", after_ms=2500)
    e.press("home", after_ms=500)                    # Desktop - Icon View
    e.press("enter", after_ms=2500)
    e.press("ctrl", "\\", after_ms=1000)


def shutdown(e, tries=3):
    for _ in range(tries):
        desktop(e)
        e.press("shift", "f10", after_ms=3000)
        e.type("d")                                  # Shut down...
        if wait_ocr(e, r"Are\s*you\s*sure|shutdown\s*your", 20000, "shutdown", fail=False):
            break
        e.log("  shutdown: no confirmation box; again")
        e.press("esc", after_ms=1000)
        e.press("esc", after_ms=1000)
        e.step(15000)
    else:
        raise RuntimeError("OS/2's Shut down box didn't open")
    e.press("enter", after_ms=10000)
    wait_ocr(e, SAFE, 300000, "shutdown")
    e.log("  shutdown: safe to turn off")


def open_icon(e, letters, opened, refocus=None, tries=3):
    """In the focused folder, select the icon reached by typing letters (one per press), open
    it, and wait for OCR to show opened (a word of the window it opens). Keys pressed while the
    Desktop is still busy after boot get lost, hence the tries."""
    for _ in range(tries):
        if refocus:
            refocus(e)
        e.press("ctrl", "\\", after_ms=500)
        for ch in letters:
            e.type(ch)
            e.step(700)
        e.press("enter", after_ms=6000)
        if wait_ocr(e, opened, 30000, "open", fail=False):
            return
        e.log(f"  {letters!r} didn't open /{opened}/: again")
        e.shot("open-retry")
        e.press("esc", after_ms=1000)
        e.step(15000)
    raise RuntimeError(f"OS/2: {letters!r} didn't open /{opened}/")


def check_network(e, gateway="10.0.2.2"):
    """OS/2 System > Command Prompts > OS/2 Full Screen (text mode, read without OCR): the
    lan0 address and a ping of the gateway. The two folders are closed again."""
    open_icon(e, "o", r"Command\s*Prompts|System\s*Setup", refocus=desktop)    # OS/2 System
    open_icon(e, "c", r"Full\s*Screen|DOS\s*Window")                # Command Prompts
    e.press("ctrl", "\\", after_ms=500)
    e.type("o")                                                   # OS/2 Window,
    e.step(700)
    e.type("o")                                                   # OS/2 Full Screen
    e.step(700)
    e.press("enter", after_ms=6000)
    e.wait_any([r"\[C:\\\]"], 60000)
    e.line("ifconfig lan0", after_ms=3000)
    e.line(f"ping {gateway} 56 3", after_ms=15000)
    rows = e.screen()
    text = "\n".join(rows or [])
    e.log("  network: " + " | ".join(r.strip() for r in (rows or []) if r.strip())[:400])
    e.line("exit", after_ms=5000)
    e.press("alt", "f4", after_ms=3000)              # Command Prompts
    e.press("alt", "f4", after_ms=3000)              # OS/2 System
    if not re.search(r"\b[1-9]\d* packets received", text):
        raise RuntimeError(f"the gateway doesn't answer a ping from OS/2:\n{text}")


def verify(e, desktop_re, unclean_re, check_net=False):
    """Two boots to a desktop with nothing to answer; the network on the first."""
    for boot in (1, 2):
        win9xsetup.power_on(e)
        wait_ocr(e, desktop_re, 900000, "desktop")
        e.step(60000)                                # the Desktop's folders open after it
        text = " ".join(e.ocr_text().split())
        if re.search(unclean_re, text):
            e.shot("prompt")
            raise RuntimeError(f"the desktop isn't clean at boot {boot}: {text[:200]}")
        e.shot("desktop")
        if check_net and boot == 1:
            check_network(e)
        shutdown(e)
