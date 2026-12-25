"""Write a valid IBM PC/AT CMOS for machines with no setup program in ROM.

The IBM PC/AT, the Compaq Deskpro 386 and similar machines expect their diagnostics floppy to set
up the CMOS. Without it the BIOS stops at "162-System Options Not Set". The standard AT layout is
documented and simple, so the builder writes it straight into the 86Box nvr file instead.

Layout (offsets in the 64-byte RTC/CMOS):
  0x0A-0x0D  RTC status: 0x26, 0x02, 0x00, 0x80 (valid RAM and time)
  0x0E       POST diagnostic status (0 = all good)
  0x10       floppy types, A: in the high nibble: 1 = 360K, 2 = 1.2M, 3 = 720K, 4 = 1.44M
  0x12       hard disk types (0: none, as the XTIDE BIOS handles the disk)
  0x14       equipment: bits 7-6 floppies-1, bits 5-4 display (00 EGA/VGA, 01 CGA40,
             10 CGA80, 11 mono), bit 1 FPU, bit 0 floppy present
  0x15-0x16  base memory in KB; 0x17-0x18 and 0x30-0x31 extended memory in KB
  0x2E-0x2F  checksum of 0x10-0x2D, high byte first
  0x32       century in BCD
"""
FDD = {"525_2dd": 1, "525_2hd": 2, "35_2dd": 3, "35_2hd": 4, "35_2ed": 4, "none": 0, None: 0}
MONO = ("mda", "hercules", "herculesplus", "incolor")
CGA = ("cga", "compaq_cga", "compaq_cga_2")

# Machines whose setup lives on a floppy, not in ROM.
NO_ROM_SETUP = {"ibmat", "ibmxt286", "deskpro386", "portableii", "portableiii", "portableiii386"}


def at_cmos(regs, fdd_types, base_kb, ext_kb, video, fpu=False, century=0x19):
    r = bytearray(regs)
    r[0x0A], r[0x0B], r[0x0C], r[0x0D] = 0x26, 0x02, 0x00, 0x80
    r[0x0E] = 0
    r[0x0F] = 0
    a, b = (list(fdd_types) + [None, None])[:2]
    r[0x10] = (FDD[a] << 4) | FDD[b]
    r[0x12] = 0
    n = sum(1 for t in (a, b) if FDD[t])
    disp = 0b11 if video in MONO else 0b10 if video in CGA else 0b00
    r[0x14] = ((max(n, 1) - 1) << 6) | (disp << 4) | (2 if fpu else 0) | (1 if n else 0)
    r[0x15], r[0x16] = base_kb & 0xFF, base_kb >> 8
    r[0x17], r[0x18] = ext_kb & 0xFF, (ext_kb >> 8) & 0xFF
    r[0x30], r[0x31] = r[0x17], r[0x18]
    s = sum(r[0x10:0x2E])
    r[0x2E], r[0x2F] = (s >> 8) & 0xFF, s & 0xFF
    r[0x32] = century
    return bytes(r)


# IBM's PS/2-style CMOS check, which the IBM PS/1 2121's POST uses instead of the AT checksum at
# 2Eh-2Fh: a CRC over registers 10h-33h, stored at 32h-33h, as its Customize program writes it.
# A bad one sets 40h in register 0Eh ("161", "162" or "163" at POST). The routine is the BIOS's
# own (F000:E0D3 in the 2121's ROM); lib/bios.py:ps1_2121_setup uses it.


def ps_crc(regs):
    """IBM's CMOS CRC over regs[0x10:0x34], the BIOS's register juggling and all: 0 when the
    stored CRC at 0x32-0x33 is right."""
    rol = lambda v, n: ((v << n) | (v >> (16 - n))) & 0xFFFF   # noqa: E731
    ror = lambda v, n: ((v >> n) | (v << (16 - n))) & 0xFFFF   # noqa: E731
    dx, ah = 0xFFFF, 0
    for reg in range(0x10, 0x34):
        dx ^= regs[reg] << 8                                    # xor dh, al
        ax = (ah << 8) | (dx >> 8)                              # mov al, dh
        ax = rol(ax, 4)
        dx ^= ax
        ax = rol(ax, 1)
        dx = ((dx & 0xFF) << 8) | (dx >> 8)                     # xchg dh, dl
        dx ^= ax
        ax = ror(ax, 4)
        ax &= 0xFFE0
        dx ^= ax
        ax = ror(ax, 1)
        dx ^= (ax & 0xFF) << 8                                  # xor dh, al
        ah = ax >> 8
    return dx


def set_ps_crc(regs):
    """regs with the CRC at 0x32-0x33 that makes ps_crc() 0."""
    r = bytearray(regs)
    for crc in range(0x10000):
        r[0x32], r[0x33] = crc >> 8, crc & 0xFF
        if ps_crc(r) == 0:
            return bytes(r)
    raise ValueError("no CMOS CRC fits")


def memory_split(preset):
    """(base KB, extended KB) as the BIOS will count them."""
    total = preset["ram_kb"] + preset.get("isamem_kb", 0)
    base = min(640, total)
    if preset.get("isamem") == "ibmat":
        # The card's size includes what it adds below 640 KB; the rest is extended memory.
        size = preset.get("isamem_kb", 512)
        base, ext = 640, max(0, size - (640 - min(640, preset["ram_kb"])))
    elif preset.get("isamem"):
        ext = 0
    else:
        ext = max(0, preset["ram_kb"] - 1024)
    return base, ext


# Machines whose BIOS times the RTC against a delay loop. Builds run far faster than real time, so
# a host-synced RTC looks stopped to them ("Error: Faulty real time clock" on the Amstrads); they
# are built with the RTC on emulated time (time_sync = disabled). Everything else keeps the host's
# clock: with emulated time a new nvr starts at 1980-01-01, which BIOSes such as Intel's 1995 one
# reject at every boot ("CMOS Time & Date Not Set").
RTC_EMULATED = {"pc1512", "pc1640", "pc200", "ppc512", "pc2086", "pc3086"}


def build_time_sync(machine):
    return "disabled" if machine in RTC_EMULATED else "local"


# Setups that save an extended memory size their own POST then rejects: the Packard Bell PB300's
# Phoenix 1.10 stores 1280 KB in 0x17-0x18 with 2 MB fitted, counts 1408 KB into 0x30-0x31 and
# stops every boot at "Invalid configuration information".
EXT_MEMORY_FIX = {"pbl300sx"}


def sync_ext_memory(path):
    """Copy the counted extended memory (0x30-0x31) over the configured one (0x17-0x18), clear the
    POST status byte and redo the AT checksum."""
    d = bytearray(open(path, "rb").read())
    d[0x17], d[0x18] = d[0x30], d[0x31]
    d[0x0E] = 0
    c = sum(d[0x10:0x2E])
    d[0x2E], d[0x2F] = c >> 8, c & 0xFF
    open(path, "wb").write(d)
