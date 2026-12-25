"""Windows 2.x Setup (Windows 2.03, Windows/386 2.11): a text-mode program of lists and keys.

Every install disk is copied to C:\\WININST first (lib/win3setup.copy_disks), so Setup never asks
for one; the recipes then answer its screens with pick() and keys. Setup leaves CONFIG.SYS and
AUTOEXEC.BAT alone when asked to; the builder adds the Windows folder to the PATH and the start
command to AUTOEXEC.BAT (transfer(), finish()).
"""
import collections
import os
import re

from lib import dosextras, machine as M, win3setup
from lib.emu import wait_ocr

# Setup's display list entries, by the preset's card.
VGA = r"VGA \(Video Graphics Array\)"
EGA = r"EGA \(> 64K\) with Enhanced Color"
CGA = r"CGA \(Color/Graphics Adapter\)"
HERC = r"Hercules Adapter"
DISPLAYS = {"ega": EGA, "cga": CGA, "hercules": HERC, "mda": HERC}
INTERNAL = {"pc1640": EGA,          # its Paradise EGA
            "t3100e": CGA}          # its plasma display runs CGA software


def display(preset):
    card = preset["video"].split(":")[0]
    if card == "internal":
        return INTERNAL[preset["machine"]]
    return DISPLAYS.get(card, VGA)


def mouse(preset):
    m = preset.get("mouse") or ("ps2" if "PS2ports" in M.MACHINES[preset["machine"]]["buses"].split() else "msserial")
    return r"Microsoft Mouse connected to PS/2" if m == "ps2" else r"Microsoft Mouse \(Bus or Serial\)"


def transfer(tdir, folder="WINDOWS", start="WIN"):
    open(os.path.join(tdir, "WIN.ADD"), "wb").write(f"PATH %PATH%;C:\\{folder}\r\n{start}\r\n".encode())


def highlighted(e):
    """The list row Setup highlights: of the rows that start at column 1 (the list's entries),
    the one whose first cell's colour differs from the others'. (bios.highlighted_rows doesn't
    do: an entry 66 characters long is highlighted across most of the row, like a title bar.)"""
    r = e.cmd("text")
    rows = [(i, bytes.fromhex(a)[1]) for i, (c, a) in enumerate(zip(r["chars"], r["attrs"]))
            if bytes.fromhex(c).decode("cp437", "replace")[1:2].strip() and bytes.fromhex(c)[0:1] == b" "]
    colours = collections.Counter(a for _, a in rows)
    if len(colours) < 2:
        return None
    rare = min(colours, key=colours.get)
    return next(i for i, a in rows if a == rare)


def pick(e, label, max_moves=30):
    """Move the list's highlight to label and confirm it."""
    e.wait_any([label], 120000)
    target = next(i for i, row in enumerate(e.screen()) if re.search(label, row))
    for _ in range(max_moves):
        hl = highlighted(e)
        if hl == target:
            e.press("enter", after_ms=4000)
            return
        e.press("gdown" if hl is None or hl < target else "gup", after_ms=500)
    raise RuntimeError(f"could not move to {label!r}:\n{e.screen_text()}")




def finish(e, ctx):
    """Back at the DOS prompt after Setup: remove C:\\WININST, add WIN.ADD to AUTOEXEC.BAT."""
    e.line("CD \\", after_ms=1000)
    win3setup.remove_wininst(e)
    e.fdd(0, ctx.transfer_floppy)
    e.step(1000)
    dosextras.append(e, "AUTOEXEC.BAT", "A:\\WIN.ADD")
    e.fdd(0, None)


def verify(e):
    """Boot: AUTOEXEC.BAT starts Windows; wait for the MS-DOS Executive (OCR reads its title as
    "MS-D0S" or "M5-D0S5" in EGA's font, so only "Executive" counts)."""
    e.fdd(0, None)
    e.cmd("reset hard")
    wait_ocr(e, r"Execut\w*\s*(File|$)|Executive", 600000, "desktop")
