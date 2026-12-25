"""First-boot BIOS setup: 86Box starts with an empty CMOS, so each new VM has to be set up once.

The result is saved by 86Box in <vm>/nvr/<machine>.nvr and shipped with the image.
"""
import collections
import re

from . import cmos
from .emu import EmuError


# Floppy drive types as the setup programs print them (regex).
FDD_LABELS = {
    "35_2hd": r"1\.44\s*MB", "35_2ed": r"2\.88\s*MB", "35_2dd": r"720\s*KB",
    "525_2hd": r"1\.2\s*MB", "525_2dd": r"360\s*KB", "none": r"Not Installed", None: r"Not Installed",
}


def detect(e, timeout_ms=90000):
    # Voodoo3 and Banshee video BIOSes take about 20 s of emulated time before anything shows.
    # Video card BIOSes show first and can be by Phoenix too ("Phoenix S3 TRIO64 Enhanced VGA
    # BIOS"), so a Phoenix match only counts on a screen without a video BIOS banner.
    i = e.wait_any([r"Award (Modular )?BIOS|AWARD SOFTWARE", r"AMIBIOS|American Megatrends",
                    r"(?s)\A(?!.*(VGA|Video|VIDEO)).*Phoenix", r"DTK .*ROM BIOS|Datatech Enterprises"],
                   timeout_ms)
    return ["award", "ami", "phoenix", "dtk"][i]


# ------------------------------------------------------------------ Award Modular BIOS 4.5x (text mode)
AWARD_HL = 0x4F   # white on red: the highlighted item / value


def _award_hl(e):
    return [t for t in e.highlighted(AWARD_HL)]


def _award_menu(e, label):
    """Highlight a main-menu item and open it. The menu has two columns, and how Down behaves at
    the bottom of a column (wrap or stop) differs between versions, so go to the label's column
    first, then walk down it."""
    def hl():
        return [t for _, _, t in _award_hl(e)]
    rows = e.screen()
    where = [r.index(label) for r in rows if label in r]
    if not where:
        raise EmuError(f"Award: menu item {label!r} not on screen")
    right = where[0] >= 40
    e.press("right" if right else "left", after_ms=400)
    for _ in range(12):
        if any(label in t for t in hl()):
            e.press("enter", after_ms=1500)
            return
        e.press("down", after_ms=400)
    raise EmuError(f"Award: menu item {label!r} not found")


def _award_field(e, label, value, max_moves=20, max_values=40):
    rows = e.screen()
    row = next((i for i, r in enumerate(rows) if label in r), None)
    if row is None:
        raise EmuError(f"Award: field {label!r} not on screen")
    col = rows[row].index(label)
    for _ in range(max_moves):
        if any(r == row and c > col for r, c, _ in _award_hl(e)):
            break
        e.press("down", after_ms=300)
    else:
        raise EmuError(f"Award: could not reach field {label!r}")
    pat = re.compile(re.escape(label) + r"(\([^)]*\))?\s*:\s*" + re.escape(value) + r"(?!\w)")
    for _ in range(max_values):
        if pat.search(e.screen()[row]):
            return
        e.press("pgdn", after_ms=300)
    raise EmuError(f"Award: value {value!r} never came up for {label!r}")


def award_setup(e, ide_detect=True, boot="A,C", numlock_off=True, extra=None, cpu=None):
    """Award Modular 4.5x text setups. cpu: (MHz, bus MHz) for ABIT's CPU SOFT MENU, which
    otherwise keeps its 233(66) default and stops every boot with "CPU is unworkable or has been
    changed"."""
    e.wait_any([r"DEL to enter SETUP", r"Press F1 to continue"], 60000)
    for attempt in range(3):
        e.step(1500)                        # the prompt shows before the BIOS reads the keyboard
        e.press("del", after_ms=3000)
        if e.wait_text("CMOS SETUP UTILITY", 8000, fail=False):
            break
    else:
        raise EmuError(f"Award setup did not open:\n{e.screen_text()}")
    award_configure(e, ide_detect, boot, numlock_off, extra, cpu)


def award_configure(e, ide_detect=True, boot="A,C", numlock_off=True, extra=None, cpu=None):
    """In the Award 4.5x main menu: CPU soft menu, IDE detection, boot order, NumLock; save."""
    if "CPU SOFT MENU" in e.screen_text() and cpu:
        _award_menu(e, "CPU SOFT MENU")
        _award_field(e, "CPU Operating Speed", f"{cpu[0]}({cpu[1]})")
        e.press("esc", after_ms=1500)
    if ide_detect and "IDE HDD AUTO DETECTION" not in e.screen_text():
        e.log("  no IDE HDD AUTO DETECTION menu: this BIOS detects drives at POST")
        ide_detect = False
    if ide_detect:
        _award_menu(e, "IDE HDD AUTO DETECTION")
        def answer(em, m):
            em.press("y" if m.group(1) == "Primary Master" else "n", after_ms=300)
            em.press("enter", after_ms=1000)
        def back(em, m):
            return "done"
        # The answer prompt sits on a row of its own inside the box; poll the whole screen.
        for _ in range(4):
            i = e.wait_any([r"Select (Primary Master|Primary Slave|Secondary Master|Secondary Slave)\s+Option",
                            r"STANDARD CMOS SETUP\s+│"], 60000)
            if i == 1:
                break
            drive = re.search(r"Select (Primary Master|Primary Slave|Secondary Master|Secondary Slave)",
                              e.screen_text()).group(1)
            answer(e, re.match(r"(.*)", drive))
        e.wait_any([r"STANDARD CMOS SETUP\s+│"], 30000)
    if boot or numlock_off or extra:
        _award_menu(e, "BIOS FEATURES SETUP")
        if boot:
            _award_field(e, "Boot Sequence", boot)
        if numlock_off:
            _award_field(e, "Boot Up NumLock Status", "Off")
        for k, v in (extra or {}).items():
            _award_field(e, k, v)
        e.press("esc", after_ms=1000)
    e.press("f10", after_ms=1000)
    # Under load the dialog can come up after a key sent blind; wait for it.
    if not e.wait_text("(Y/N)", 10000, fail=False):
        raise EmuError(f"Award: no save prompt after F10:\n{e.screen_text()}")
    for _ in range(4):                  # the prompt echoes the Y once it has read it
        e.step(800)
        e.press("y", after_ms=500)
        if re.search(r"\(Y/N\)\?\s*[Yy]", e.screen_text()):
            break
    for _ in range(4):                  # and can miss an Enter right after it, too
        e.press("enter", after_ms=2000)
        if "(Y/N)" not in e.screen_text():
            break


# ------------------------------------------------------------------ AMI 1990-91 ("AMI BIOS SETUP UTILITIES")
def ami_classic_setup(e, disk, fdds, video=None, boot="A:, C:", numlock_off=True):
    """AMI 1989-92 text setups. See lib/notes/bios-ami-1990.md.

    Grey (E0) arrows move, keypad PgUp/PgDn change values. The 1989 BIOS opens a small menu
    (EXIT FOR BOOT / RUN CMOS SETUP / RUN XCMOS SETUP) and saves with Esc; the 1990-92 ones open
    "BIOS SETUP UTILITIES" and save with F10.
    """
    # A blank CMOS always stops POST with an F1 prompt. "Hit <DEL>" shows earlier, while POST is
    # still running, and pressing DEL there isn't reliable, so wait for the F1 prompt.
    i = e.wait_any([r"Press <F1> to RESUME"], 30000, fail=False)
    style = None
    for attempt in range(3):
        e.step(1500)                                 # the prompt shows before the BIOS reads keys
        e.press("f1" if i == 0 else "del", after_ms=4000)
        j = e.wait_any([r"BIOS SETUP UTILITIES", r"RUN CMOS SETUP"], 8000, fail=False)
        if j >= 0:
            style = ("1990", "1989")[j]
            break
    else:
        raise EmuError(f"AMI setup did not open:\n{e.screen_text()}")

    def warning():
        if e.wait_text("Any other Key to Continue", 3000, fail=False):
            e.press("space", after_ms=2000)

    if style == "1989":
        e.press("gdown", after_ms=800)               # EXIT FOR BOOT -> RUN CMOS SETUP
        e.press("enter", after_ms=3000)
        e.wait_text("CMOS SETUP", 10000)
    else:
        e.press("enter", after_ms=2000)              # STANDARD CMOS SETUP is selected first
        warning()
        e.wait_text("STANDARD CMOS SETUP", 10000)

    rows = e.screen_text()
    if disk:
        cyl, hpc, spt = disk
        row = goto_row(e, "Hard disk C: type")
        cycle_value(e, row, "Hard disk C: type", "47 = USER TYPE", key="pgup")
        for v in (cyl, hpc, 65535, cyl - 1, spt):   # Cyln, Head, WPcom (none), LZone, Sect
            e.type(str(v), char_ms=60)
            e.press("enter", after_ms=800)
    else:
        set_field(e, "Hard disk C: type", "Not Installed", key="pgdn")
    row = goto_row(e, "Hard disk D: type")
    cycle_value(e, row, "Hard disk D: type", "Not Installed", key="pgdn")
    for drive, t in zip("AB", (list(fdds) + [None, None])[:2]):
        row = goto_row(e, f"Floppy drive {drive}:")
        cycle_value(e, row, f"Floppy drive {drive}:", FDD_LABELS[t], key="pgup", regex=True)
    if re.search(r"Primary display\s*:\s*Not Installed", rows, re.I):
        mono = video in ("mda", "hercules")
        set_field(e, "Primary display", "Monochrome" if mono else "VGA", key="pgup")
    if re.search(r"Keyboard\s*:\s*Not Installed", rows, re.I):
        set_field(e, "Keyboard", "Installed", key="pgup")

    if style == "1989":
        e.press("esc", after_ms=2000)
        e.wait_text("Write data into CMOS and exit (Y/N)?", 5000)
        e.type("y")
        e.press("enter", after_ms=3000)
        return

    e.press("esc", after_ms=1500)
    if boot or numlock_off:
        e.press("gdown", after_ms=800)
        e.press("enter", after_ms=2000)
        warning()
        e.wait_text("ADVANCED CMOS SETUP", 10000)
        if numlock_off:
            set_field(e, "System Boot Up Num Lock", "Off", optional=True)
        if boot:
            set_field(e, "System Boot Up Sequence", boot, optional=True)
        e.press("esc", after_ms=1500)
    e.press("f10", after_ms=1500)
    e.wait_text("Write to CMOS and Exit (Y/N)", 5000)
    e.type("y")
    e.press("enter", after_ms=3000)


# ------------------------------------------------------------------ Intel (AMI core, 1995: Endeavor, Plato, ...)
def intel_setup(e):
    """Intel's own setup on AMI-based boards. Disks and CD-ROMs are auto-detected and A: boots
    first by default, so opening setup and saving is enough to make the CMOS valid.
    See lib/notes/bios-intel-1995.md."""
    e.wait_text("Press <F1> for Setup", 60000)
    for attempt in range(3):
        e.step(1500)
        e.press("f1", after_ms=4000)
        if e.wait_text("Main   Advanced", 8000, fail=False):
            break
    else:
        raise EmuError(f"Intel setup did not open:\n{e.screen_text()}")
    e.press("f10", after_ms=2000)
    e.wait_text("Exit Saving Changes?", 5000)
    e.press("enter", after_ms=3000)


# ------------------------------------------------------------------ DTK / Datatech 1990 (ROM SETUP 2.0)
DTK_FDD = {None: 0, "525_2dd": 1, "525_2hd": 2, "35_2dd": 3, "35_2hd": 4}


def dtk_setup(e, disk, fdds):
    """DTK 386sx BIOS 4.26 setup: numbered menus. A typed digit replaces a field's value, and
    Enter accepts it. See lib/notes/bios-dtk-1990.md."""
    e.wait_text("Press F1 key to enter SETUP", 60000)
    e.step(1000)
    e.press("f1", after_ms=3000)
    e.wait_text("ROM SETUP PROGRAM", 10000)

    def item(n, expect):
        e.press("backspace", after_ms=200)
        e.type(str(n))
        e.press("enter", after_ms=1500)
        e.wait_text(expect, 8000)

    def value(v, after=800):
        e.press("backspace", after_ms=200)
        e.type(str(v), char_ms=60)
        e.press("enter", after_ms=after)

    if disk:
        cyl, hpc, spt = disk
        item(5, "USER TYPE 48")                       # 5. SET UP USER-DEFINED HARD DISK TYPE
        item(1, "SECTOR/TRACK")
        for v in (cyl, hpc, 0, cyl - 1, spt):         # cylinders, heads, precomp, landing zone, sectors
            value(v)
        e.wait_text("SELECTION", 8000)
        item(3, "CHOOSE ITEM NUMBER")                 # 3. EXIT
    item(1, "SET UP SYSTEM CONFIGURATION")
    item(6, "SELECT DRIVE A:")
    a, b = (list(fdds or []) + [None, None])[:2]
    value(DTK_FDD[a], after=1200)
    e.wait_text("SELECT DRIVE B:", 5000)
    value(DTK_FDD[b], after=1500)
    if disk:
        item(7, "HOW MANY FIXED DISKS")
        value(1, after=1500)
        e.wait_text("CODING", 5000)
        e.press("enter", after_ms=1500)               # MFM/RLL: skipped for a user type
        e.wait_text("SELECT DRIVE C TYPE", 5000)
        value(48, after=1500)                         # shows the type 48 values; Enter accepts
        e.press("enter", after_ms=1500)
        e.wait_text("48 / OTHER", 5000)
    item(9, "IS ALL THIS CORRECT")
    e.press("enter", after_ms=3000)                   # Y is the default: saves and reboots


XT_TYPES = ("MACHINE_TYPE_8088", "MACHINE_TYPE_8086", "MACHINE_TYPE_186")


# ------------------------------------------------------------------ menu-bar setups and the rest
# Award 6.0 (ASUS), Phoenix 4.0 Release 6, AMIBIOS 8 and others with a menu bar and [value]
# fields, and BIOSes whose POST is a graphics logo. They detect disks by themselves and boot A:
# first by default, so the floppy drive types and a save are all they need.
# Signs that POST is over and the BIOS is looking for something to boot (the disk is blank).
BOOTING = (r"BOOT FAILURE|[Ii]nsert (a )?(BOOT|boot|system|System)|No boot|NO ROM BASIC|Non-System|"
           r"[Bb]oot device|Operating [Ss]ystem not found|Missing operating system|A»FDD|"
           r"No bootable|Basic Version|BASIC [VC]|ROM BASIC|Boot disk|boot disk|[Bb]oot [Ff]ailure|"
           r"IBM Personal Computer Basic|Insert bootable media|Drive Not Ready|No system diskette present|"
           r"strike F1 to retry boot|"
           # Quadtel (Amstrad MegaPC): its INT 18h, nothing to boot, not a diskette fault
           r"Diskette error - Press any key|"
           # IBM PS/1 and PS/2: a picture of a diskette going into the drive, over the F-keys
           r"F1\s+F2\s+F3\s+F4\s+F5\s+F6\s+F7\s+F8\s+F9\s+F10\s+F11\s+F12")
SETUP_KEY = [
    (r"DEL to (enter|run) S[Ee][Tt][Uu][Pp]|Press DEL|<DEL>|<Del>", "del"),
    (r"F2.{0,4}(to|=|for) (enter |run )?(the )?[Ss]etup|<F2> to Setup|F2 to run the setup", "f2"),
    (r"F1.{0,4}(to|for) ([Rr]un |enter |run )?S[Ee][Tt][Uu][Pp]|F1 Key if you want to run SETUP", "f1"),
    (r"Press Enter to run the Configuration Utility", "enter"),
]
IN_SETUP = (r"Setup Utility|SETUP UTILITY|SETUP Utility|\S Setup\s+BIOS Version|BIOS Setup|Main\s+Advanced|CMOS Setup|SETUP PROGRAM|"
            r"Setup Program|Configuration Utility|BIOS SETUP|Security\s+Power\s+Boot|Advanced\s+Power\s+Boot|"
            # OCR of Phoenix 4.0 menu bars drawn in graphics modes: "Iten Specific Help", "fdvanced"
            r"Ite[mn] Specific Help|[Aaf]dvanced\s+Security|<Tab>, <Shift-Tab>|Setup Defaults|Save & Exit|"
            r"Extended BIOS Software|Extended BIOS Setup|Save Values to CMOS")
FDD_VALUE = {"35_2hd": r"1\.44", "35_2ed": r"2\.88", "35_2dd": r"720", "525_2hd": r"1\.2",
             "525_2dd": r"360", "none": r"None|Disabled|Not Installed", None: r"None|Disabled|Not Installed"}


def enter_setup(e, timeout_ms=120000):
    """Open setup: with the key the prompt names, or through a graphics logo with DEL and F2.
    Returns the setup's screen: text, or OCR of it when the setup runs in a graphics mode."""
    waited, n = 0, 0
    while waited < timeout_ms:
        scr = e.any_text()
        # The last prompt on screen is the one the BIOS waits on ("Press DEL to run Setup" shows
        # at the top of an AMIBIOS 8 POST that then stops at "Press F1 to Run SETUP"). A prompt
        # goes first: "Press Enter to run the Configuration Utility" names the setup too.
        key = next((k for line in reversed(scr.splitlines()) for pat, k in SETUP_KEY
                    if re.search(pat, line)), None)
        if key is None and re.search(IN_SETUP, scr):
            e.step(1500)
            return e.any_text()
        if key is None and re.search(BOOTING, scr):
            return None                     # it boots without stopping: the defaults are fine
        if key is None:
            key = ("del", "f2")[n % 2]       # a logo: these two cover Award, AMI and Phoenix
        n += 1
        e.press(key, after_ms=200)
        e.step(800)
        waited += 1000
    raise EmuError(f"setup did not open; screen:\n{e.screen_text()}")


def bracket_selected(e):
    """Rows of [value] fields whose value is highlighted."""
    r = e.cmd("text")
    rows = [bytes.fromhex(c).decode("cp437", "replace") for c in r["chars"]]
    attrs = [bytes.fromhex(a) for a in r["attrs"]]
    cand = [(i, attrs[i][row.index("[") + 1]) for i, row in enumerate(rows)
            if "[" in row and "]" in row[row.index("["):] and row.index("[") > 2]
    # The highlight is the one attribute no other field shares (submenu rows have a colour of
    # their own, but there are several of them).
    count = collections.Counter(a for _, a in cand)
    return [i for i, a in cand if count[a] == 1]


def bracket_set(e, label, value, max_moves=30, max_values=20, key="kpplus"):
    """Set a "Label   [value]" field; False when the screen has no such field."""
    rows = e.screen()
    target = next((i for i, r in enumerate(rows) if re.search(label, r) and "[" in r), None)
    if target is None:
        return False
    for _ in range(max_moves):
        sel = bracket_selected(e)
        if sel == [target]:
            break
        e.press("down" if not sel or sel[0] < target else "up", after_ms=400)
    else:
        raise EmuError(f"could not move to {label!r}:\n{e.screen_text()}")
    for _ in range(max_values):
        val = re.search(r"\[([^\]]*)\]", e.screen()[target]).group(1)
        if re.search(value, val):
            return True
        e.press(key, after_ms=400)
    raise EmuError(f"value {value!r} never came up for {label!r}: {e.screen()[target]}")


def highlighted_rows(e, cols=slice(0, 80)):
    """Rows with a partly highlighted cell run: a background colour that most of the screen's
    body does not use, on part of the row (whole-row bars are titles and status lines)."""
    r = e.cmd("text")
    bgs = [[b >> 4 for b in bytes.fromhex(a)[cols]] for a in r["attrs"]]
    common = collections.Counter(b for row in bgs for b in row).most_common(1)[0][0]
    return [i for i, row in enumerate(bgs) if 0 < sum(b != common for b in row) < len(row) * 3 // 4]


def hl_goto(e, label, nth=0, down="gdown", up="gup", cols=slice(0, 80), max_moves=30, settle_ms=500):
    """Move the highlight to the nth row matching label; its row, or None if there is none."""
    rows = [i for i, r in enumerate(e.screen()) if re.search(label, r[cols])]
    if len(rows) <= nth:
        return None
    target = rows[nth]
    for _ in range(max_moves):
        hl = highlighted_rows(e, cols)
        if target in hl:
            return target
        e.press(down if not hl or hl[0] < target else up, after_ms=settle_ms)
    raise EmuError(f"could not move to {label!r}:\n{e.screen_text()}")


def hl_set(e, label, value, change="gright", cols=slice(0, 80), max_values=60, settle_ms=500, **kw):
    """Set a field in a setup that marks the current field with a highlight and changes values
    in place (Dell's Phoenix setups). label, value: regexes; value is matched after the label."""
    target = hl_goto(e, label, cols=cols, settle_ms=settle_ms, **kw)
    if target is None:
        return False
    for _ in range(max_values):
        row = e.screen()[target][cols]
        if re.search(label + r".*?(" + value + ")", row):
            return True
        e.press(change, after_ms=settle_ms)
    raise EmuError(f"value {value!r} never came up for {label!r}: {e.screen()[target]}")


def save_and_exit(e):
    e.press("f10", after_ms=1500)
    i = e.wait_any([r"\(Y/N\)|\[Y/N\]|Y/N", r"(?i)\[\s*Yes\s*\]|\[OK\]|Yes\s+No|\bYes\b"], 10000)
    if i == 0:
        e.press("y", after_ms=300)
    e.press("enter", after_ms=3000)


def phoenix1995_menu(e, label, max_moves=15):
    """Open an item of a Phoenix Setup 1995 menu (Main Menu, Fixed Disk Setup): no [value]s,
    the selected item is drawn in bright white (1Fh) where the others are grey (17h)."""
    def selected():
        r = e.cmd("text")
        rows = [bytes.fromhex(c).decode("cp437", "replace") for c in r["chars"]]
        attrs = [bytes.fromhex(a) for a in r["attrs"]]
        # The first letter of each item in the box, below its title (and the ├── under it).
        top = next((i for i, row in enumerate(rows) if "├" in row), 0)
        items = [(i, attrs[i][m.start(1)]) for i, row in enumerate(rows) if i > top
                 for m in [re.search(r"│\W*?(\w)", row)] if m]
        count = collections.Counter(a for _, a in items)
        return rows, [i for i, a in items if count[a] == 1]

    rows, sel = selected()
    target = next((i for i, row in enumerate(rows) if label in row), None)
    if target is None:
        raise EmuError(f"Phoenix: no {label!r} in this menu:\n{e.screen_text()}")
    for _ in range(max_moves):
        if sel == [target]:
            break
        e.press("down" if not sel or sel[0] < target else "up", after_ms=600)
        rows, sel = selected()
    else:
        raise EmuError(f"Phoenix: could not move to {label!r}:\n{e.screen_text()}")
    title = e.screen()[1:8]
    e.press("enter", after_ms=1500)
    if e.screen()[1:8] == title:
        raise EmuError(f"Phoenix: {label!r} did not open:\n{e.screen_text()}")


def phoenix1995_setup(e, disk, fdds):
    """Phoenix Setup 1995 (PhoenixBIOS 4.04, Compaq Presario 7100): a Main Menu of pages whose
    [value]s change with PgDn, Esc back to the menu, F10 saves. It doesn't detect IDE disks by
    itself: a blank CMOS has every IDE drive at None, so DOS Setup finds no hard disk (INT 13h
    reads fail with AH=01). Autotype on the drive's page fills in its geometry.
    See lib/notes/bios-phoenix-1995.md."""
    phoenix1995_menu(e, "System Setup")
    for drive, t in zip("AB", fdds or []):
        bracket_set(e, rf"Diskette Drive {drive}:", FDD_VALUE.get(t, FDD_VALUE[None]), key="pgdn")
    e.press("esc", after_ms=1500)
    if disk:
        cyl = disk[0]
        phoenix1995_menu(e, "Fixed Disk Setup")
        phoenix1995_menu(e, "IDE Adapter 0 Master")
        bracket_set(e, r"Autotype Fixed Disk:", r"Press Enter")
        e.press("enter", after_ms=2000)
        if e.wait_any([r"Type:\s+\[User\]"], 10000, fail=False) < 0:
            raise EmuError(f"Phoenix: Autotype found no disk on IDE Adapter 0 Master:\n{e.screen_text()}")
        # Past 1024 cylinders INT 13h needs the BIOS's LBA translation.
        bracket_set(e, r"LBA Mode Control:", r"Enabled" if cyl > 1024 else r"Disabled", key="pgdn")
        e.press("esc", after_ms=1500)
        e.press("esc", after_ms=1500)
    # F10 asks "Save before exiting? [Yes] [No]" with No selected: Space moves the selection
    # (drawn black on grey, 70h), Enter accepts it.
    e.press("f10", after_ms=1500)
    e.wait_text("Save before exiting?", 10000)
    for _ in range(4):
        r = e.cmd("text")
        row = next(i for i, c in enumerate(r["chars"]) if b"[Yes]" in bytes.fromhex(c))
        chars, attrs = bytes.fromhex(r["chars"][row]), bytes.fromhex(r["attrs"][row])
        if attrs[chars.index(b"Yes")] == 0x70:
            break
        e.press("space", after_ms=800)
    else:
        raise EmuError(f"Phoenix: could not select Yes to save:\n{e.screen_text()}")
    e.press("enter", after_ms=3000)


def dell_setup(e, fdds):
    """Dell's own Phoenix setup (OptiPlex GX1, 1998): changes take effect at once, the arrow keys
    are the grey ones, "a" on an IDE drive sets it to Auto, and Esc saves and reboots.
    See lib/notes/bios-dell.md."""
    # A blank CMOS has every integrated device off, the diskette and IDE controllers too, so the
    # first boot found no drive at all. Alt-F loads Dell's defaults, which turn them on.
    e.press("alt", "f", after_ms=2500)
    c = slice(0, 44)
    for drive, t in zip("AB", fdds or []):
        hl_set(e, rf"Diskette Drive {drive}:", FDD_VALUE.get(t, FDD_VALUE[None]), cols=c)
    for nth in (0, 1):                              # Primary and Secondary Drive 0
        if hl_goto(e, r"Drive 0:", nth=nth, cols=c) is not None:
            e.press("a", after_ms=1500)
    hl_set(e, r"Num Lock:", r"Off", cols=c)
    e.press("esc", after_ms=3000)


def phoenix1990_setup(e, disk, fdds, video=None):
    """Phoenix SETUP Utility 1.00 (1990; Packard Bell): one page, slow to react. Floppies, the
    disk as user type 48, the video card. Esc, then F4 saves and reboots.
    See lib/notes/bios-phoenix-1990.md."""
    kw = dict(change="kpplus", cols=slice(3, 76), settle_ms=1800)
    for drive, t in zip("AB", fdds or []):
        hl_set(e, rf"Diskette {drive}:", FDD_VALUE.get(t, FDD_VALUE[None]), **kw)
    if disk:
        cyl, hpc, spt = disk
        hl_set(e, r"Hard Disk 1:", r"Type 48\b", **{**kw, "change": "kpminus"})
        for v in (cyl, hpc, 0, cyl - 1, spt):       # Cyl, Hd, Pre, LZ, Sec
            e.press("gdown", after_ms=1800)
            e.type(str(v), char_ms=300)
            e.step(1500)
        e.press("gdown", after_ms=1800)
        row = next(r for r in e.screen() if "Hard Disk 1:" in r)
        if not re.search(rf"Type 48\s+{cyl}\s+{hpc}\s+0\s+{cyl - 1}\s+{spt}\b", row):
            raise EmuError(f"Phoenix: the disk did not take: {row}")
    # A video type that does not match the card is "Invalid configuration information".
    hl_set(e, r"Video Card:", "MONO" if video in cmos.MONO else "CGA80" if video in cmos.CGA
           else "VGA/EGA", **kw)
    e.press("esc", after_ms=2000)
    e.wait_text("Exiting SETUP", 10000)
    e.press("f4", after_ms=3000)


def graphics_setup(e):
    """A setup drawn in a graphics mode (Intel's Phoenix 4.0 R6 and AMI-based boards): read by
    OCR only. The defaults a bad checksum loaded are what a blank disk needs (IDE auto, A: first),
    so just save them. Function keys differ by board (F10 is "Previous Values" on the Sony
    PCV-90, F9 unbound on the Packard Bell), but every one has an Exit menu at the right end
    of the menu bar whose first item saves. See lib/notes/bios-graphics-setups.md."""
    text = e.ocr_text()
    if re.search(r"Save (&|and) Exit", text):
        # Intel's AMI-based setup (Packard Bell): the key legend says F10 Save & Exit.
        e.log("  BIOS: setup in a graphics mode: F10 Save & Exit (OCR)")
        # Its white-on-red "Exit Saving Changes? Press Enter to Continue" doesn't OCR well; the
        # boot checks after setup show whether the save took.
        e.press("f10", after_ms=200)
        e.step(2500)
        e.press("enter", after_ms=3000)
        return
    e.log("  BIOS: setup in a graphics mode: save through the Exit menu (OCR)")
    for _ in range(3):
        e.press("gleft", after_ms=200)               # from Main, wraps to Exit
        e.step(2500)
        if re.search(r"Exit Discarding|Discard Changes|save all configuration", e.ocr_text(), re.I):
            break
    else:
        raise EmuError(f"no Exit menu found; OCR:\n{e.ocr_text()}")
    e.press("enter", after_ms=200)                   # "Exit Saving Changes", the first item
    e.step(2500)
    if not re.search(r"Save configuration|exit now|Save changes", e.ocr_text(), re.I):
        raise EmuError(f"no save confirmation; OCR:\n{e.ocr_text()}")
    e.press("enter", after_ms=3000)                  # [Yes]


def cursor_goto(e, label, nth=0, width=26, max_moves=40, walk=False):
    """Move the text cursor onto the field after the nth label on screen (setups whose current
    field is where the cursor is, moved with the grey arrows). walk: setups whose down arrow
    steps through every field in turn (Quadtel): just keep pressing it."""
    hits = [(r, m.start()) for r, row in enumerate(e.screen()) for m in re.finditer(label, row)]
    if len(hits) <= nth:
        raise EmuError(f"field {label!r} not on screen:\n{e.screen_text()}")
    r, c = hits[nth]
    for _ in range(max_moves):
        cy, cx = cursor(e)
        if cy == r and c <= cx <= c + width:
            return r, c
        # Across to the field's column first: up and down stay within a column of boxes.
        if walk:
            key = "gdown"
        elif not c <= cx <= c + width:
            key = "gright" if cx < c else "gleft"
        else:
            key = "gdown" if cy < r else "gup"
        e.press(key, after_ms=600)
    raise EmuError(f"could not move to {label!r}; cursor at {cursor(e)}")


TANDY_FDD = {"35_2hd": "1.44MB", "35_2dd": "720KB", "525_2hd": "1.2MB", "525_2dd": "360KB"}


def tandy_setup(e, fdds):
    """Tandy 1000 RSX / Sensation II ROM setup ("SETUP PROGRAM 01.10"): the cursor marks the
    field, Space steps a value, a disk field opens a type list (AUTO on top), F2 saves and
    reboots. See lib/notes/bios-tandy.md."""
    r, c = cursor_goto(e, r"C:\s+\[")
    e.press("space", after_ms=1500)
    e.wait_text("TYPE  HEAD  CYLINDER", 5000)
    for _ in range(40):
        rows = e.screen()
        attrs = [bytes.fromhex(a) for a in e.cmd("text")["attrs"]]
        common = collections.Counter(a[0] for a in attrs).most_common(1)[0][0]
        hl = [i for i, a in enumerate(attrs) if a[0] != common and rows[i].strip()]
        auto = next(i for i, row in enumerate(rows) if row.strip() == "AUTO")
        if hl and hl[0] == auto:
            break
        e.press("gup" if not hl or hl[0] > auto else "gdown", after_ms=500)
    e.press("enter", after_ms=1500)
    for drive, t in zip("AB", fdds or []):
        r, c = cursor_goto(e, rf"{drive}:\s+\[")
        want = TANDY_FDD.get(t, "None")
        for _ in range(8):
            if re.match(rf"{drive}:\s+\[{re.escape(want)}\b", e.screen()[r][c:]):
                break
            e.press("space", after_ms=700)
        else:
            raise EmuError(f"Tandy: {want} never came up for {drive}:")
    e.press("f2", after_ms=3000)


def quadtel_setup(e, disk):
    """Quadtel (Phoenix) Extended BIOS Setup, 1989-91 (Amstrad MegaPC): a menu, then one form.
    F9 "Automatic Configuration" enables the onboard floppy and IDE and counts memory; the disk
    is a user type typed in. F10 saves. See lib/notes/bios-quadtel.md."""
    if "Extended BIOS Software" in e.screen_text():
        e.press("enter", after_ms=3000)              # "Setup" is the first item
    e.wait_text("Extended BIOS Setup", 5000)
    e.press("f9", after_ms=4000)
    e.wait_text("Configuration complete", 5000)
    _dismiss(e)
    if disk:
        cyl, hpc, spt = disk
        r, c = cursor_goto(e, r"Fixed Disk 0: Type:\[", width=30, walk=True)
        for _ in range(60):
            if re.search(r"Fixed Disk 0: Type:\[\s*(User|47)", e.screen()[r]):
                break
            e.press("f5", after_ms=600)
        else:
            raise EmuError(f"Quadtel: no user disk type: {e.screen()[r]}")
        # Right from Type steps through CY, HD, ST, LZ, WP; typing replaces a field's value.
        for v in (cyl, hpc, spt, cyl - 1, 0):
            e.press("gright", after_ms=600)
            e.type(str(v), char_ms=100)
            e.step(600)
        row = e.screen()[r]
        if not re.search(rf"User\]\s*CY:\[\s*{cyl}\]\s*HD:\[\s*{hpc}\]\s*ST:\[\s*{spt}\]", row):
            raise EmuError(f"Quadtel: the disk did not take: {row}")
    e.press("f10", after_ms=3000)
    e.wait_text("Changes have been saved", 5000)
    _dismiss(e)
    for _ in range(3):                              # out of the form, then out of the menu
        e.press("esc", after_ms=2000)
        if "Quadtel" not in e.screen_text():
            break


def _dismiss(e):
    """Close a "Press <any key>" notice; it can miss a key sent too early."""
    for _ in range(5):
        e.press("space", after_ms=1500)
        if "Press <any key>" not in e.screen_text():
            return


def ami_simple_setup(e):
    """AMIBIOS Simple Setup Utility 1.21 (2000; the VIA Apollo Pro 133 M790MR). It finds the
    disks and floppy itself; its defaults boot IDE-0 first, so once FDISK makes the partition
    active the install floppy would never start again. Advanced Setup: boot floppy, disk,
    CD-ROM; NumLock off. Fields change with PgUp/PgDn in place."""
    hl_goto(e, r"Advanced Setup", cols=slice(0, 40))
    e.press("enter", after_ms=2000)
    e.wait_text("ADVANCED SETUP", 10000)
    left = slice(0, 80)     # the highlight fills the left pane: measured on the whole row
    for label, value in ((r"1st Boot Device", r"FLOPPY"), (r"2nd Boot Device", r"IDE-0"),
                         (r"3rd Boot Device", r"CDROM"), (r"BootUp Num-Lock", r"Off")):
        hl_set(e, label, value, change="pgdn", cols=left)
    e.press("esc", after_ms=2000)
    save_and_exit(e)


DELL_SETUP = "Tab,Shift-Tab change fields"
MENU_BAR = r"AwardBIOS Setup Utility|BIOS SETUP UTILITY|Main\s+Advanced"


def menu_setup(e, fdds, cpu=None, disk=None, video=None):
    scr = enter_setup(e)
    if scr is None:
        e.log("  BIOS: boots on its defaults without stopping; nothing to set up")
        return
    if e.screen() is None:
        return graphics_setup(e)
    if DELL_SETUP in scr:
        e.log("  BIOS: Dell setup")
        return dell_setup(e, fdds)
    if "Quadtel" in scr:
        e.log("  BIOS: Quadtel Extended BIOS Setup")
        return quadtel_setup(e, disk)
    if "SETUP PROGRAM" in scr and "Save setup and exit" in scr:
        e.log("  BIOS: Tandy SETUP PROGRAM")
        return tandy_setup(e, fdds)
    if "Esc = Save/Exit" in scr and "Configuration Utility" in scr:
        e.log("  BIOS: IBM PS/1 Configuration Utility: it detects everything; save")
        e.press("esc", after_ms=2000)
        e.wait_text("save your changes", 10000)
        e.press("enter", after_ms=3000)
        return
    if "Phoenix SETUP Utility (Version 1.00)" in scr:
        e.log("  BIOS: Phoenix SETUP Utility 1.00")
        return phoenix1990_setup(e, disk, fdds, video)
    if "Fixed Disk Setup" in scr and "Save Values to CMOS" in scr:
        e.log("  BIOS: Phoenix Setup 1995 (Main Menu of pages)")
        return phoenix1995_setup(e, disk, fdds)
    if "AMIBIOS SIMPLE SETUP UTILITY" in scr:
        e.log("  BIOS: AMIBIOS Simple Setup (2000)")
        return ami_simple_setup(e)
    if "CMOS SETUP UTILITY" in scr and ("STANDARD CMOS SETUP" in scr or "CPU SOFT MENU" in scr):
        e.log("  BIOS: Award 4.5x setup (after a graphics logo)")
        return award_configure(e, cpu=cpu)
    e.log("  BIOS: menu-bar setup; setting the floppy drives, then saving")
    for drive, t in zip("AB", fdds or []):
        bracket_set(e, rf"(Legacy )?(Diskette|Floppy|Drive) {drive}\b", FDD_VALUE.get(t, FDD_VALUE[None]))
    save_and_exit(e)


# Machines with no message when they find nothing to boot, and what their screen shows while
# they still want setting up: the Mindset's logo just waits for a disk (tools/bios_nvr.py then
# checks the boot with its probe floppy).
NO_BOOT_MESSAGE = {"mindset": r"Configuration|Diagnostics|Power Fail"}


def mindset_setup(e):
    """The Mindset's own configuration screen (graphics, OCR), shown while its battery-backed
    registers are blank ("Power Fail"): Space picks Monitor instead of TV on the first item, and
    Alt-Reset (Alt+F12 in 86Box, src/device/keyboard_mindset.c) saves and leaves it."""
    for _ in range(60):
        e.step(1000)
        if re.search(r"Mindset System|restart config|Alt-Rese", e.ocr_text()):
            break
    else:
        raise EmuError(f"Mindset: no configuration screen:\n{e.ocr_text()}")
    e.press("space", after_ms=1000)
    e.press("alt", "f12", hold_ms=300, after_ms=1000)
    e.log("BIOS: Mindset configuration: Monitor, Alt-Reset")


def t3100e_setup(e, disk):
    """The Toshiba T3100e's setup in ROM, which it runs when Fn is held through POST (86Box's
    T3100e takes Right Alt or Right Ctrl for Fn, src/device/kbc_at_ctrl.c, command BBh). Its
    defaults fit the preset; F10 and Y record them and restart. The disk must be one of its drive types
    (it has no user type): machine.FIXED_GEOMETRY gives it type 11, 615/4/17."""
    e.cmd("key down 0x138")
    e.cmd("reset hard")                         # Fn must be down from the start of POST
    try:
        if e.wait_any([r"Error in CMOS|Check system\. Then, press \[F1\]", r"System setup"], 60000) == 0:
            e.press("f1", after_ms=3000)        # past the blank-CMOS errors, on into setup
        e.wait_text("System setup", 30000)
    finally:
        e.cmd("key up 0x138")
    e.step(1000)
    if disk and not re.search(rf"Cyl=\s*{disk[0]}, H=\s*{disk[1]}, S/T=\s*{disk[2]}\b", e.screen_text()):
        raise EmuError(f"T3100e setup: the hard disk type isn't {disk}:\n{e.screen_text()}")
    e.press("f10", after_ms=1000)
    e.wait_text("ARE YOU SURE", 10000)
    e.press("y", after_ms=2000)                 # records them and restarts
    # Its setup leaves the century register (32h) at 19h, and 86Box keeps a saved century
    # (nvr_at.c): DOS then reads 1926 from the RTC and starts at 1-01-1980.
    cmos_write(e, 0x32, 0x20)
    e.log("BIOS: Toshiba T3100e setup: defaults recorded (F10, Y)")


def cmos_read(e, reg):
    e.cmd(f"iow 0x70 1 {reg | 0x80:#x}")
    return e.cmd("ior 0x71 1")["values"][0]


def cmos_write(e, reg, val):
    e.cmd(f"iow 0x70 1 {reg | 0x80:#x}")
    e.cmd(f"iow 0x71 1 {val:#x}")


def ps1_2121_setup(e, fdds):
    """The IBM PS/1 2121 without its ROM drive has no setup to run: its Customize program lives on
    the ROM drive, and the BIOS stops at 161/162/163 until the CMOS has a valid CRC
    (lib/cmos.py:ps_crc). Past the error (F1) the BIOS has filled in what it found (memory, the
    equipment byte); this keeps that, sets the diskette types, clears the POST status and writes
    the CRC, through the RTC's ports as Customize would."""
    e.wait_any([r"(?m)^\s*16[1-4]\s*$"], 60000)
    e.press("f1", after_ms=1000)
    e.wait_any([BOOTING], 60000)
    regs = bytearray(cmos_read(e, r) for r in range(0x40))
    a, b = (list(fdds or []) + [None, None])[:2]
    regs[0x10] = (cmos.FDD[a] << 4) | cmos.FDD[b]
    regs[0x0E] = 0
    regs = cmos.set_ps_crc(regs)
    for r in (0x0E, 0x10, 0x32, 0x33):
        cmos_write(e, r, regs[r])
    e.log(f"BIOS: IBM PS/1 2121: the BIOS's own CMOS, diskettes {a}/{b}, CRC {regs[0x32]:02X}{regs[0x33]:02X}")
    e.cmd("reset hard")


def setup(e, preset, disk=None, fdds=None, **kw):
    from . import machine as M
    if preset["machine"] == "ibmps1_2121":
        return ps1_2121_setup(e, fdds)
    if preset["machine"] == "mindset":
        return mindset_setup(e)
    if preset["machine"] == "t3100e":
        return t3100e_setup(e, disk)
    if M.MACHINES[preset["machine"]]["type"] in XT_TYPES:
        e.log("BIOS: XT class, no CMOS setup")
        return
    if M.mca(preset):
        from . import bios_ps2
        return bios_ps2.setup(e, preset)
    if preset["machine"] in cmos.NO_ROM_SETUP:
        e.step(15000)
        if e.wait_any([r"RESUME = .F1. KEY|Run Setup|Options Not Set"], 5000, fail=False) >= 0:
            raise EmuError(f"POST error with the CMOS written by lib/cmos.py:\n{e.screen_text()}")
        e.log("BIOS: no ROM setup; CMOS was written directly")
        return
    if (preset.get("hdc") or "").startswith("xtide") or preset.get("scsi"):
        # The XT-IDE or SCSI card's ROM drives the disk itself; the BIOS must not see one
        # (AMI's 1994 BIOS stops at "HDD controller failure" for a disk type with no IDE).
        disk = None
        kw["ide_detect"] = False
    try:
        kind = detect(e)
    except EmuError:
        e.log("BIOS: no text banner (a graphics logo)")
        return menu_setup(e, fdds, cpu=M.cpu_bus(preset), disk=disk, video=preset["video"])
    if kind == "ami":
        # Tell the AMI-based setups apart by the prompt a blank CMOS stops at.
        j = e.wait_any([r"<F1> for Setup, <ESC> to Boot", r"Press <F1> to RESUME"], 60000, fail=False)
        kind = {0: "intel", 1: "ami-classic"}.get(j, "ami")
    e.log(f"BIOS: {kind}")
    try:
        if kind == "award":
            return award_setup(e, cpu=M.cpu_bus(preset), **kw)
        if kind == "ami-classic":
            return ami_classic_setup(e, disk, fdds, video=preset.get("video"))
        if kind == "intel":
            return intel_setup(e)
        if kind == "dtk":
            return dtk_setup(e, disk, fdds)
    except EmuError:
        # The banner names the BIOS core, not whose setup it is: a Dell setup on an Intel/AMI
        # board, Award's Medallion menus, or a board that never stops at all.
        scr = e.any_text()
        if re.search(BOOTING, scr):
            e.log("  BIOS: boots on its defaults without stopping; nothing to set up")
            return
        if not (DELL_SETUP in scr or re.search(MENU_BAR, scr)):
            raise
        e.log(f"  BIOS: not the {kind} setup this script expected; trying the generic one")
        return menu_setup(e, fdds, cpu=M.cpu_bus(preset), disk=disk, video=preset["video"])
    e.log(f"BIOS: {kind}, no script of its own: generic menu setup")
    return menu_setup(e, fdds, cpu=M.cpu_bus(preset), disk=disk, video=preset["video"])


# ------------------------------------------------------------------ cursor-driven setup screens
def cursor(e):
    r = e.cmd("text")
    return tuple(r["cursor"])


def selected_rows(e, col):
    """Rows whose attribute at this column differs from the column's usual one (a highlight bar)."""
    r = e.cmd("text")
    attrs = [bytes.fromhex(a)[col] for a in r["attrs"]]
    chars = [bytes.fromhex(c).decode("cp437", "replace") for c in r["chars"]]
    half = slice(0, 40) if col < 40 else slice(40, 80)
    field = re.compile(r"[A-Za-z][^:]*:\s*\S")
    body = [i for i in range(len(attrs)) if chars[i][col:col + 1].isalnum() and field.search(chars[i][half])]
    common = collections.Counter(attrs[i] for i in body).most_common(1)[0][0]
    return [i for i in body if attrs[i] != common]


def where(e, col):
    """The selected row: the text cursor if the setup shows one, else the highlight bar."""
    cy, cx = cursor(e)
    if (cy, cx) not in ((0, 0), (-1, -1)):
        return cy, cx
    sel = selected_rows(e, col)
    return (sel[0], col) if len(sel) == 1 else (-1, -1)


def goto_row(e, label, down="gdown", up="gup", max_moves=40, settle_ms=700):
    """Move the text cursor to the row holding label (setups that mark the field with the cursor)."""
    low = label.lower()

    def find():
        rows = e.screen()
        return rows, [i for i, r in enumerate(rows) if low in r.lower()]

    rows, targets = find()
    # Long lists scroll: walk down, then back up, until the label shows.
    for key in (down, up):
        n = 0
        while not targets and n < max_moves:
            e.press(key, after_ms=settle_ms)
            rows, targets = find()
            n += 1
    if not targets:
        raise EmuError(f"field {label!r} not on screen:\n{e.screen_text()}")
    row = targets[0]
    col = rows[row].lower().index(low)
    half = col >= 40
    for _ in range(max_moves):
        cy, cx = where(e, col)
        if cy == row and (cx >= 40) == half:
            return row
        e.press(down if cy < row or (cy == row and not half) else up, after_ms=settle_ms)
    raise EmuError(f"could not move to {label!r}; selection at {where(e, col)}")


def cycle_value(e, row, label, value, key="pgdn", max_values=60, settle_ms=500, regex=False):
    pat = re.compile(re.escape(label) + r"\s*:\s*" + (value if regex else re.escape(value)), re.I)
    for _ in range(max_values):
        if pat.search(e.screen()[row]):
            return
        e.press(key, after_ms=settle_ms)
    raise EmuError(f"value {value!r} never came up for {label!r}: {e.screen()[row]}")


def set_field(e, label, value, optional=False, **kw):
    """Set a "label : value" field. With optional=True, a missing field is skipped (returns False)."""
    try:
        row = goto_row(e, label)
    except EmuError:
        if optional:
            e.log(f"  BIOS has no {label!r}; left as is")
            return False
        raise
    cycle_value(e, row, label, value, **kw)
    return True
