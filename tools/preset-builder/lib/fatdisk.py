"""A small hard disk image with one FAT16 partition, or a FAT12 floppy, holding a host folder:
a "transfer disk".

The builder attaches it as a second hard disk, and the guest copies files from it with its own
tools (XCOPY D:\\ C:\\ /S). That is how a recipe adds software to a finished master without a
floppy-sized limit and without any host tools beyond Python.

Names must already be DOS 8.3 names (upper case, no spaces); anything else is an error, because
a guest without long file name support would see something else. Files are written in one
contiguous run each; the volume is never written to after it is made.
"""
import os
import struct
import time

from . import machine as M

SECTOR = 512
ROOT_ENTRIES = 512
VALID = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'()-@^_`{}~")


def short_name(name):
    """'GEM.BAT' -> b'GEM     BAT'. Raises ValueError for names that aren't 8.3."""
    base, _, ext = name.partition(".")
    if (not base or len(base) > 8 or len(ext) > 3 or "." in ext or
            not set(base + ext) <= VALID):
        raise ValueError(f"not a DOS 8.3 name: {name!r}")
    return (base.ljust(8) + ext.ljust(3)).encode("ascii")


def dos_datetime(t):
    lt = time.localtime(max(t, 315532800))          # FAT dates start in 1980
    return (((lt.tm_year - 1980) << 9) | (lt.tm_mon << 5) | lt.tm_mday,
            (lt.tm_hour << 11) | (lt.tm_min << 5) | (lt.tm_sec // 2))


def dir_entry(name11, attr, cluster, size, mtime):
    d, t = dos_datetime(mtime)
    return struct.pack("<11sBBBHHHHHHHI", name11, attr, 0, 0, t, d, d, 0, t, d, cluster, size)


def chs(lba, hpc, spt):
    cyl, rem = divmod(lba, hpc * spt)
    head, sec = divmod(rem, spt)
    cyl = min(cyl, 1023)
    return bytes([head, (sec + 1) | ((cyl >> 2) & 0xC0), cyl & 0xFF])


def _tree(folder, clusters, csize, root_entries, label, eoc, what):
    """Lay out <folder> from cluster 2 on: (fat list, root dir bytes, [(cluster, bytes)])."""
    fat = [eoc, eoc]                       # fat[0] holds the media byte: the caller sets it
    blobs = []                                         # (cluster, bytes or a callable)

    def alloc(nbytes):
        n = max(1, -(-nbytes // csize))
        first = len(fat)
        if first + n > clusters + 2:
            raise ValueError(f"{folder} doesn't fit in {what}")
        fat.extend(range(first + 1, first + n))
        fat.append(eoc)
        return first

    def entries(dirpath):
        out = []
        for name in sorted(os.listdir(dirpath)):
            full = os.path.join(dirpath, name)
            out.append((short_name(name), full, os.path.isdir(full), os.stat(full).st_mtime))
        return out

    def write_dir(dirpath, self_cluster, parent_cluster):
        """Directory bytes for dirpath; allocates and queues its children."""
        recs = []
        if self_cluster is not None:
            now = os.stat(dirpath).st_mtime
            recs.append(dir_entry(b".          ", 0x10, self_cluster, 0, now))
            recs.append(dir_entry(b"..         ", 0x10, parent_cluster, 0, now))
        for n11, full, is_dir, mtime in entries(dirpath):
            if is_dir:
                count = 2 + len(os.listdir(full))
                c = alloc(count * 32)
                blobs.append((c, lambda full=full, c=c: write_dir(full, c, self_cluster or 0)))
                recs.append(dir_entry(n11, 0x10, c, 0, mtime))
            else:
                size = os.path.getsize(full)
                c = alloc(size) if size else 0
                if size:
                    blobs.append((c, lambda full=full: open(full, "rb").read()))
                recs.append(dir_entry(n11, 0x20, c, size, mtime))
        return b"".join(recs)

    vol = dir_entry(label.upper()[:11].ljust(11).encode("ascii"), 0x08, 0, 0, time.time())
    root = vol + write_dir(folder, None, None)
    if len(root) > root_entries * 32:
        raise ValueError(f"{folder}: more than {root_entries - 1} entries in the root")
    # Children are queued as their parents are written, so walk the queue to the end.
    i = 0
    while i < len(blobs):
        c, make_bytes = blobs[i]
        blobs[i] = (c, make_bytes())
        i += 1
    return fat, root, blobs


def _boot_sector(spc, root_entries, nsec, media, fat_secs, spt, hpc, hidden, drive, label, fstype):
    bs = bytearray(SECTOR)
    bs[0:3] = b"\xeb\x3c\x90"
    bs[3:11] = b"MSDOS5.0"
    struct.pack_into("<HBHBHHBHHHII", bs, 11, SECTOR, spc, 1, 2, root_entries,
                     nsec if nsec < 65536 else 0, media, fat_secs, spt, hpc, hidden,
                     nsec if nsec >= 65536 else 0)
    struct.pack_into("<BBBI11s8s", bs, 36, drive, 0, 0x29, int(time.time()) & 0xFFFFFFFF,
                     label.upper()[:11].ljust(11).encode("ascii"), fstype)
    bs[510:512] = b"\x55\xaa"
    return bs


def _write_volume(f, base, bs, fat_bytes, fat_secs, root, blobs, data0, spc):
    f.seek(base); f.write(bs)
    for c, data in blobs:
        f.seek(base + (data0 + (c - 2) * spc) * SECTOR)
        f.write(data)
    f.seek(base + (1 + 2 * fat_secs) * SECTOR); f.write(root)
    for n in range(2):
        f.seek(base + (1 + n * fat_secs) * SECTOR); f.write(fat_bytes)


def make(folder, path, size_mb=32, label="TRANSFER"):
    """Write <path>: an MBR disk of about size_mb with one FAT16 partition holding <folder>.

    Returns (cylinders, heads, sectors) for the 86Box config.
    """
    cyl, hpc, spt = M.chs_for(size_mb)
    total = cyl * hpc * spt
    start = spt                                       # the partition starts on head 1
    nsec = total - start
    spc = 2 if nsec <= 65536 else 4 if nsec <= 131072 else 8 if nsec <= 262144 else 16
    root_secs = ROOT_ENTRIES * 32 // SECTOR
    fat_secs = 1
    while True:
        clusters = (nsec - 1 - 2 * fat_secs - root_secs) // spc
        need = -(-(clusters + 2) * 2 // SECTOR)
        if need <= fat_secs:
            break
        fat_secs = need
    if not 4085 <= clusters < 65525:
        raise ValueError(f"{size_mb} MB gives {clusters} clusters: not a FAT16 volume")
    data0 = 1 + 2 * fat_secs + root_secs              # first data sector, in the partition
    fat, root, blobs = _tree(folder, clusters, spc * SECTOR, ROOT_ENTRIES, label, 0xFFFF, f"{size_mb} MB")
    fat[0] = 0xFFF8

    with open(path, "wb") as f:
        f.truncate(total * SECTOR)
        mbr = bytearray(SECTOR)
        ptype = 0x04 if nsec < 65536 else 0x06
        mbr[0x1BE:0x1CE] = (b"\x00" + chs(start, hpc, spt) + bytes([ptype]) + chs(total - 1, hpc, spt)
                            + struct.pack("<II", start, nsec))
        mbr[510:512] = b"\x55\xaa"
        f.seek(0); f.write(mbr)
        bs = _boot_sector(spc, ROOT_ENTRIES, nsec, 0xF8, fat_secs, spt, hpc, start, 0x80, label, b"FAT16   ")
        _write_volume(f, start * SECTOR, bs, struct.pack(f"<{len(fat)}H", *fat), fat_secs, root, blobs, data0, spc)
    return cyl, hpc, spt


# The standard DOS formats: sectors, sectors per track, heads, sectors per cluster, root entries,
# sectors per FAT, media byte.
FLOPPY = {
    "525_2dd": (720, 9, 2, 2, 112, 2, 0xFD),
    "525_2hd": (2400, 15, 2, 1, 224, 7, 0xF9),
    "35_2dd": (1440, 9, 2, 2, 112, 3, 0xF9),
    "35_2hd": (2880, 18, 2, 1, 224, 9, 0xF0),
}


def make_floppy(folder, path, fdd_type="35_2hd", label="TRANSFER"):
    """Write <path>: a FAT12 floppy image of the drive type's DOS format holding <folder>.

    Not bootable: it is read from a running DOS, like the transfer disk.
    """
    if fdd_type not in FLOPPY:
        raise ValueError(f"no DOS floppy format for drive type {fdd_type!r}")
    nsec, spt, hpc, spc, root_entries, fat_secs, media = FLOPPY[fdd_type]
    root_secs = root_entries * 32 // SECTOR
    data0 = 1 + 2 * fat_secs + root_secs
    clusters = (nsec - data0) // spc
    fat, root, blobs = _tree(folder, clusters, spc * SECTOR, root_entries, label, 0xFFF, fdd_type)
    fat[0] = 0xF00 | media
    packed = bytearray()
    for i in range(0, len(fat), 2):
        a, b = fat[i], fat[i + 1] if i + 1 < len(fat) else 0
        packed += bytes([a & 0xFF, (a >> 8) | ((b & 0xF) << 4), b >> 4])
    if len(packed) > fat_secs * SECTOR:
        raise ValueError(f"{folder}: FAT too big for {fdd_type}")
    with open(path, "wb") as f:
        f.truncate(nsec * SECTOR)
        bs = _boot_sector(spc, root_entries, nsec, media, fat_secs, spt, hpc, 0, 0x00, label, b"FAT12   ")
        _write_volume(f, 0, bs, bytes(packed), fat_secs, root, blobs, data0, spc)


class Floppy12:
    """An existing FAT12 floppy image, to read a file from its root folder or add one to it (the
    PS/2 Reference Diskette gets its network card's ADF this way, as "Copy an option diskette"
    would). Files only in the root folder; the boot sector and the other files stay as they are."""

    def __init__(self, path):
        self.path = path
        self.d = bytearray(open(path, "rb").read())
        bps, self.spc, res, nfat, self.root_entries, total, _, self.fat_secs = struct.unpack_from("<HBHBHHBH", self.d, 11)
        if bps != SECTOR:
            raise ValueError(f"{path}: {bps}-byte sectors")
        self.fat0 = res * SECTOR
        self.nfat = nfat
        self.root = (res + nfat * self.fat_secs) * SECTOR
        self.data0 = self.root + self.root_entries * 32
        self.clusters = (total * SECTOR - self.data0) // (self.spc * SECTOR)

    def _fat(self, n):
        v = struct.unpack_from("<H", self.d, self.fat0 + n * 3 // 2)[0]
        return v >> 4 if n & 1 else v & 0xFFF

    def _set_fat(self, n, value):
        for i in range(self.nfat):
            o = self.fat0 + i * self.fat_secs * SECTOR + n * 3 // 2
            v = struct.unpack_from("<H", self.d, o)[0]
            v = (v & 0x000F) | (value << 4) if n & 1 else (v & 0xF000) | value
            struct.pack_into("<H", self.d, o, v)

    def _entries(self):
        for i in range(self.root_entries):
            yield self.root + 32 * i

    def _find(self, name):
        n11 = short_name(name)
        return next((o for o in self._entries() if self.d[o:o + 11] == n11), None)

    def read(self, name):
        o = self._find(name)
        if o is None:
            raise FileNotFoundError(f"{name} not in {self.path}")
        cl, size = struct.unpack_from("<H", self.d, o + 26)[0], struct.unpack_from("<I", self.d, o + 28)[0]
        out, csize = bytearray(), self.spc * SECTOR
        while 2 <= cl < 0xFF8:
            start = self.data0 + (cl - 2) * csize
            out += self.d[start:start + csize]
            cl = self._fat(cl)
        return bytes(out[:size])

    def add(self, name, data, mtime=None):
        """Add name to the root folder, and write the image back."""
        if self._find(name) is not None:
            raise FileExistsError(f"{name} already in {self.path}")
        slot = next((o for o in self._entries() if self.d[o] in (0, 0xE5)), None)
        if slot is None:
            raise ValueError(f"{self.path}: root folder full")
        csize = self.spc * SECTOR
        need = max(1, -(-len(data) // csize))
        free = [n for n in range(2, self.clusters + 2) if self._fat(n) == 0][:need]
        if len(free) < need:
            raise ValueError(f"{self.path}: no room for {name}")
        for a, b in zip(free, free[1:] + [0xFFF]):
            self._set_fat(a, b)
        for i, n in enumerate(free):
            chunk = data[i * csize:(i + 1) * csize]
            start = self.data0 + (n - 2) * csize
            self.d[start:start + csize] = chunk.ljust(csize, b"\0")
        self.d[slot:slot + 32] = dir_entry(short_name(name), 0x20, free[0], len(data),
                                           time.time() if mtime is None else mtime)
        open(self.path, "wb").write(self.d)


def add_to_floppy(path, name, data, mtime=None):
    """Add one file to the root folder of an existing FAT12 floppy image (a vendor's boot disk),
    in its free clusters, both FATs updated. Raises ValueError if it doesn't fit."""
    img = bytearray(open(path, "rb").read())
    bps, spc, res, nfats, nroot, total, _media, fat_secs = struct.unpack("<HBHBHHBH", img[11:24])
    fat0 = res * bps
    root = fat0 + nfats * fat_secs * bps
    data0 = root + nroot * 32
    clusters = (total * bps - data0) // (spc * bps)
    csize = spc * bps

    def get(c):
        v = struct.unpack("<H", img[fat0 + c * 3 // 2:fat0 + c * 3 // 2 + 2])[0]
        return v >> 4 if c & 1 else v & 0xFFF

    def put(c, v):
        for f in range(nfats):
            o = fat0 + f * fat_secs * bps + c * 3 // 2
            old = struct.unpack("<H", img[o:o + 2])[0]
            new = (old & 0x000F) | (v << 4) if c & 1 else (old & 0xF000) | v
            img[o:o + 2] = struct.pack("<H", new)

    need = max(1, -(-len(data) // csize))
    free = [c for c in range(2, clusters + 2) if get(c) == 0][:need]
    slot = next((i for i in range(nroot) if img[root + i * 32] in (0, 0xE5)), None)
    if len(free) < need or slot is None:
        raise ValueError(f"{name} ({len(data)} bytes) doesn't fit on {path}")
    for i, c in enumerate(free):
        put(c, free[i + 1] if i + 1 < len(free) else 0xFFF)
        chunk = data[i * csize:(i + 1) * csize]
        img[data0 + (c - 2) * csize:data0 + (c - 2) * csize + len(chunk)] = chunk
    img[root + slot * 32:root + slot * 32 + 32] = dir_entry(
        short_name(name), 0x20, free[0], len(data), time.time() if mtime is None else mtime)
    open(path, "wb").write(img)
