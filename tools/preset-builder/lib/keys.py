"""Set-1 scancodes for typing ASCII text and pressing named keys (US layout)."""

SHIFT = 0x2A
CTRL = 0x1D
ALT = 0x38

_ROWS = [
    ("1234567890-=", 0x02), ("qwertyuiop[]", 0x10), ("asdfghjkl;'`", 0x1E), ("zxcvbnm,./", 0x2C),
]
_SHIFTED_ROWS = [
    ("!@#$%^&*()_+", 0x02), ("QWERTYUIOP{}", 0x10), ('ASDFGHJKL:"~', 0x1E), ("ZXCVBNM<>?", 0x2C),
]

CHARS = {}
for row, base in _ROWS:
    for i, ch in enumerate(row):
        CHARS[ch] = (base + i, False)
for row, base in _SHIFTED_ROWS:
    for i, ch in enumerate(row):
        CHARS[ch] = (base + i, True)
CHARS["\\"] = (0x2B, False)
CHARS["|"] = (0x2B, True)
CHARS[" "] = (0x39, False)
CHARS["\n"] = (0x1C, False)
CHARS["\t"] = (0x0F, False)

NAMED = {
    "esc": 0x01, "enter": 0x1C, "tab": 0x0F, "space": 0x39, "backspace": 0x0E,
    "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E, "f5": 0x3F, "f6": 0x40, "f7": 0x41, "f8": 0x42,
    "f9": 0x43, "f10": 0x44, "f11": 0x57, "f12": 0x58,
    # Keypad codes (no E0 prefix): old BIOSes and DOS programs ignore the E0 grey keys.
    "up": 0x48, "down": 0x50, "left": 0x4B, "right": 0x4D,
    "home": 0x47, "end": 0x4F, "pgup": 0x49, "pgdn": 0x51, "ins": 0x52, "del": 0x53,
    "gup": 0x148, "gdown": 0x150, "gleft": 0x14B, "gright": 0x14D, "gpgup": 0x149, "gpgdn": 0x151,
    "kpplus": 0x4E, "kpminus": 0x4A,
    "shift": SHIFT, "ctrl": CTRL, "alt": ALT, "lwin": 0x15B,
}
for ch, (code, shifted) in list(CHARS.items()):
    if not shifted and len(ch) == 1 and ch.isalnum():
        NAMED.setdefault(ch, code)


def code_of(name):
    if isinstance(name, int):
        return name
    if name in NAMED:
        return NAMED[name]
    if len(name) == 1 and name in CHARS:
        return CHARS[name][0]
    raise KeyError(f"unknown key {name!r}")
