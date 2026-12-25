"""IBM PS/2 Micro Channel setup: what a PS/2 owner did once with the Reference Diskette.

A Micro Channel PS/2 has no setup in ROM. With a blank CMOS its POST stops at 161 (battery) or 162
(configuration), 163 (date and time) and 165 (adapter configuration); the Reference Diskette's
automatic configuration then reads each adapter's description file (@<id>.ADF), assigns resources
and writes the CMOS, and "Set features / Set date and time" clears 163.

setup() boots a copy of the model's Reference Diskette (manifest id ps2-reference) and answers its
screens by their text until both are done, then restarts with the disk that was in A: before. The
copy is writable (the program refuses a write-protected one) and gets the ADFs of the preset's cards
that the disk lacks: the EtherNext/MC network card's comes from the patched Model 50/60 disk. 86Box keeps the result in
the machine's .nvr, which tools/bios_nvr.py ships as for any other preset.
"""
import os
import re
import shutil

from . import config
from .emu import EmuError
from .fatdisk import Floppy12

MEDIA = os.path.join(config.MEDIA, "ps2-reference")
# The Reference Diskette of each machine. The Model 50/60 one is the patched disk (the original
# stops at 164 under emulation); the 70/80 one is IBM's v1.11.
DISKS = {"ibmps2_m50": "ref-50-60.img", "ibmps2_m70_type4": "ref-70-80.img", "ibmps2_m80_type3": "ref-70-80.img"}
# Adapter description files a disk may lack, and the disk that has them. A fixed date keeps a
# copy byte for byte the same from run to run.
ADFS = {"@611F.ADF": "ref-50-60.img"}          # NetWorth EtherNext/MC (machine.net_card)
FAT_EPOCH = 644241600                          # 1990-06-01

# Screens, by what they say, and the key that goes on from each. Checked in order.
FAIL = [r"description file for the adapter in\s+slot \d", r"is write\s+protected"]
LOGO = r"Press Enter .{0,6}to continue"
RESTORE = r"attempt to restore the"                 # "...restore the configuration": no, configure anew
AUTO_DONE = r"[Aa]utomatic configuration (program is )?complete"
MORE = r"F8=Fwd"
ERROR_PAGE = r"- 0016\d"                            # "Battery Error - 00161", "... - 00163": Enter
MAIN = r"Main Menu"
FEATURES = r"Set Features"
CONFIG_MENU = r"Set Configuration"
DATE = r"Type in the current date and time"
DATE_SET = r"date and time have been\s+updated"
RESTART = r"Press Enter to restart the\s+computer"
POST_ERRORS = r"(?m)^\s*16\d\s*$"               # on the raw screen, one code a row


def flat(text):
    """Screen text as one line, without the boxes' frame characters, which split a dialog's
    sentences across rows."""
    return " ".join(re.sub(r"[\u2500-\u257f]", " ", text).split())


def reference_disk(preset, vmdir):
    """A writable copy of the machine's Reference Diskette in vmdir, with the ADFs it lacks."""
    name = DISKS.get(preset["machine"])
    if name is None:
        raise EmuError(f"no Reference Diskette for {preset['machine']} (lib/bios_ps2.py DISKS)")
    src = os.path.join(MEDIA, name)
    if not os.path.exists(src):
        raise EmuError("the PS/2 Reference Diskettes are missing: run tools/fetch.py ps2-reference")
    path = os.path.join(vmdir, "reference.img")
    shutil.copy(src, path)
    disk = Floppy12(path)
    for adf, other in ADFS.items():
        if disk._find(adf) is None:
            disk.add(adf, Floppy12(os.path.join(MEDIA, other)).read(adf), mtime=FAT_EPOCH)
    return path


def menu_choice(text, label):
    """The number of "<n>. <label>" in a Reference Diskette menu."""
    m = re.search(r"(\d)\.\s+" + label, text)
    if not m:
        raise EmuError(f"no '{label}' in the menu:\n{text}")
    return m.group(1)


def setup(e, preset, timeout_s=900):
    e.log("BIOS: IBM PS/2 Micro Channel: the Reference Diskette's automatic configuration")
    ref = reference_disk(preset, e.vmdir)
    before = e.floppies.get(0, (None, True))        # the disk the recipe put in A: to boot next
    # POST on a blank CMOS: 161/162, 163, then F1 to go on (to the diskette).
    for _ in range(90):
        if re.search(POST_ERRORS, e.screen_text() or ""):
            break
        e.step(1000)
    else:
        raise EmuError(f"no POST error codes on a blank CMOS:\n{e.any_text()}")
    e.fdd(0, ref, wp=False)
    e.press("f1", after_ms=5000)
    auto_done = date_done = False
    last, same = None, 0
    for _ in range(timeout_s // 2):
        raw = e.screen_text() or ""
        text = flat(raw)
        for pat in FAIL:
            if re.search(pat, text):
                raise EmuError(f"Reference Diskette:\n{raw}")
        if re.search(RESTART, text):                 # leaving the Main Menu
            e.fdd(0, before[0], wp=before[1])
            e.press("enter", after_ms=2000)
            e.log("  PS/2: configured, date and time set; restarting")
            return
        if re.search(AUTO_DONE, text):
            e.log("  PS/2: automatic configuration complete")
            auto_done = True
            e.press("enter", after_ms=5000)          # restarts, from the Reference Diskette again
        elif re.search(DATE_SET, text):
            date_done = True
            e.press("enter", after_ms=2000)
        elif re.search(DATE, text):
            e.press("enter", after_ms=2000)          # the date and time shown: 86Box's clock
        elif re.search(RESTORE, text):
            e.press("esc", after_ms=3000)
        elif re.search(MORE, text):
            e.press("f8", after_ms=1500)
        elif re.search(ERROR_PAGE, text) or re.search(LOGO, text):
            e.press("enter", after_ms=3000)
        elif re.search(FEATURES, text):
            e.press(menu_choice(text, "Set date and time") if not date_done else "f3", after_ms=3000)
        elif re.search(CONFIG_MENU, text):
            e.press("f3", after_ms=3000)
        elif re.search(MAIN, text):
            if not auto_done:
                # A CMOS that passed POST: run the automatic configuration from the menus.
                e.press(menu_choice(text, "Set configuration"), after_ms=3000)
                e.press(menu_choice(flat(e.screen_text() or ""), "Run automatic configuration"), after_ms=3000)
                e.press("y", after_ms=3000)
                continue
            e.press(menu_choice(text, "Set features") if not date_done else "f3", after_ms=3000)
        else:
            e.step(2000)
        same = same + 1 if text == last else 0
        last = text
        if same > 30:
            raise EmuError(f"Reference Diskette: stuck on\n{raw}")
    raise EmuError(f"Reference Diskette: not done after {timeout_s} s:\n{e.any_text()}")
