"""The probe floppy: a boot sector that prints whether the BIOS sees a hard disk (lib/probe.asm).

tools/bios_nvr.py boots it after setting up a BIOS, since a BIOS that has given up looking for a
boot device may have done so with its diskette or disk controller switched off.
"""

# nasm -f bin lib/probe.asm, without the zero padding and the 55 AA signature.
CODE = bytes.fromhex(
    "fa31c08ed88ed0bc007cfbcd1124303c30b803007502b007cd10be507ce82100b408b28031ff8ec7cd13be617c720c84"
    "d2740880e13f7403be597ce80300f4ebfdac84c07409b40ebb0700cd10ebf2c3383650524f424520004844204f4b0d0a"
    "004e4f2048440d0a")
SECTOR = CODE.ljust(510, b"\0") + b"\x55\xaa"

# The image size for each 86Box floppy drive type, so the drive can read it.
IMAGE_SIZE = {"525_1dd": 163840, "525_2dd": 368640, "525_2qd": 737280, "525_2hd": 1228800,
              "525_2hd_dualrpm": 1228800, "35_1dd": 368640, "35_2dd": 737280, "35_2hd": 1474560,
              "35_2hd_2mode": 1474560, "35_2hd_3mode": 1474560, "35_2ed": 2949120,
              "35_2ed_dualrpm": 2949120}

RESULT = r"86PROBE (HD OK|NO HD)"


def make(path, fdd_type):
    """Write a probe floppy image for a drive of fdd_type."""
    size = IMAGE_SIZE.get(fdd_type, 1474560)
    with open(path, "wb") as f:
        f.write(SECTOR)
        f.truncate(size)
    return path
