"""Display drivers for the Windows 9x masters.

Windows 95/98/Me have no driver of their own for several of the presets' video cards and leave
them on "Standard PCI Graphics Adapter (VGA)": 640x480 in 16 colours. For those, the vendor's
last Windows 9x driver (manifest items "drv-*", from archive.org) goes into Setup's folder on C:
with the answer file's DevicePath=1, and Setup's own Plug and Play pass installs it: no wizard,
no extra restart. Only the files the driver's INF names are copied (a vendor folder also has its
own SETUP.EXE, which would replace Windows'), and none may replace a file of Windows Setup.

The cards and the IDs they report are in 86Box's src/video/; each INF below lists that ID.
"""
import os
import re
import shutil
import subprocess
import zipfile

from lib import config, machine as M

W9X = ("win95", "win98se", "winme")

# card (86Box device, or the onboard device of the machine) -> [(OSes, manifest item, zip inside
# the item or None, the INF's path)]
DRIVERS = {
    # 3dfx 1.07.00: PCI\VEN_121A&DEV_0005, subsystems 0030/003A/0060 (2000/3000/3500), REV_01.
    **{v: [(("win98se", "winme"), "drv-voodoo3-1.07", None, "driver9x/Voodoo3.inf")]
       for v in ("voodoo3_2k_agp", "voodoo3_3k_agp", "voodoo3_3500_agp")},
    # Matrox: 4.12 lists the Millennium (102B:0519), 4.33 the Millennium II PCI (102B:051B).
    # Windows 98 SE and Me have the Millennium in DXMGA.INF.
    "millennium": [(("win95",), "drv-mga-millennium-4.12", None, "mgapdx64.inf")],
    "millennium_ii": [(W9X, "drv-mga-millennium2-4.33", None, "Matrox Millennium II v4.33.045/mgapdx64.inf")],
    # S3 Savage4 8.20.31 (5333:8A22): one build for Windows 98, one for Me.
    "savage4_agp": [(("win98se",), "drv-s3-savage4-8.20.31", "Savage4_394-398/82031w9xrowlogo.zip", "S3_AGP/SAVAGE4.INF"),
                    (("winme",), "drv-s3-savage4-8.20.31", "Savage4_394-398/82031wmerowlogo.zip", "S3_AGP/SAVAGE4.INF")],
    # S3 ViRGE/DX (5333:8A01): built into Windows 98 SE and Me.
    "virge_dx_pci": [(("win95",), "drv-s3-virge-3.42.02", "ViRGEDX-GX_375-385/w9534202.zip", "S3VIRGE.INF")],
    # S3 Trio64V2/DX (5333:8901), onboard on the Compaq Presario 4500: Windows 95's S3 driver
    # knows only the Trio64 and Trio64V+.
    "s3_trio64v2dx_onboard_pci_device": [(("win95",), "drv-s3-trio64v2-2.41.07", "Trio64V2DX-GX_775-785/w9524107.zip", "S3TRIO.INF")],
    # Cyrix XpressGRAPHICS 4.10.01.1305 (CS5530 video, 1078:0104).
    "cyrix_gxm_video_device": [(W9X, "drv-cyrix-mediagx-4.10.1305", None, "VGA/WIN95/GX95.INF")],
    # SiS 6306 (1039:6306): SiS's own driver for the chipset the video is part of.
    "sis6306_onboard_device@SIS_530": [
        (("win95",), "drv-sis-530-620", "Integrated/530_108.zip", "Win95/WIN95/SIS530V.INF"),
        (("win98se", "winme"), "drv-sis-530-620", "Integrated/530_108.zip", "Win98/WIN98/SIS530V.INF")],
    "sis6306_onboard_device@SIS_620": [
        (("win95",), "drv-sis-530-620", "Integrated/620_107.zip", "WIN95/WIN95/SIS620V.INF"),
        (("win98se", "winme"), "drv-sis-530-620", "Integrated/620_107.zip", "WIN98/WIN98/SIS620V.INF")],
}

# The desktop a master starts with when it has a vendor driver: every card above does it.
DISPLAY_REG = """
[HKEY_LOCAL_MACHINE\\Config\\0001\\Display\\Settings]
"BitsPerPixel"="16"
"Resolution"="800,600"
"""


def cards(preset):
    """The names the preset's video card goes by here: its device(s), or for onboard video the
    machine's video device, also as <device>@<chipset>."""
    video = preset.get("video") or "internal"
    if video != "internal":
        return video.split(":")
    m = M.MACHINES[preset["machine"]]
    dev = (m.get("vid_device") or "").removeprefix("&")
    chipset = m["chipset"].removeprefix("MACHINE_CHIPSET_")
    return [dev, f"{dev}@{chipset}"]


def driver(preset, os_id):
    """(item, zip, inf) of the display driver this preset needs under os_id, or None."""
    for card in cards(preset):
        for oses, item, zipped, inf in DRIVERS.get(card, ()):
            if os_id in oses:
                return item, zipped, inf
    return None


def inf_files(inf_path):
    """The files the INF's CopyFiles sections and [SourceDisksFiles] name, as they are in its
    folder (a compressed copy, name ending in _, counts); raises if any is missing."""
    folder = os.path.dirname(inf_path)
    have = {f.lower(): f for f in os.listdir(folder)}
    secs, cur = {}, None
    for line in open(inf_path, encoding="latin-1"):
        line = line.split(";")[0].strip()
        if not line:
            continue
        m = re.match(r"\[(.+)\]", line)
        if m:
            cur = m.group(1).strip().lower()
            secs.setdefault(cur, [])
        elif cur:
            secs[cur].append(line)
    need = {os.path.basename(inf_path).lower()}
    for lines in secs.values():
        for l in lines:
            if l.lower().startswith("copyfiles"):
                for s in l.split("=", 1)[1].split(","):
                    s = s.strip().lower()
                    if s.startswith("@"):
                        need.add(s[1:])
                    else:
                        need |= {f.split(",")[0].strip().lower() for f in secs.get(s, [])}
    need |= {l.split("=")[0].strip().lower() for l in secs.get("sourcedisksfiles", [])}
    for l in secs.get("version", []):
        if l.lower().startswith("catalogfile"):
            need.add(l.split("=", 1)[1].strip().lower())
    out, missing = [], []
    for f in sorted(n for n in need if n):
        name = have.get(f) or have.get(f[:-1] + "_")
        (out if name else missing).append(name or f)
    if missing:
        raise RuntimeError(f"{inf_path}: files the INF needs are missing: {missing}")
    return [os.path.join(folder, n) for n in out]


def driver_iso(ctx, setup_names):
    """A CD image with the display driver's files for ctx's preset and OS, or None if Windows
    has its own driver. setup_names: the lower-case file names in Windows Setup's folder, none of
    which a driver file may replace."""
    d = driver(ctx.preset, ctx.os_id)
    if d is None:
        return None
    item, zipped, inf = d
    src = os.path.join(config.MEDIA, item)
    if not os.path.isdir(src):
        raise RuntimeError(f"display driver {item} isn't there: tools/fetch.py {item}")
    if zipped:
        out = os.path.join(ctx.vmdir, "driver-src")
        shutil.rmtree(out, ignore_errors=True)
        with zipfile.ZipFile(os.path.join(src, zipped)) as z:
            z.extractall(out)
        src = out
    files = inf_files(os.path.join(src, inf))
    stage = os.path.join(ctx.vmdir, "driver")
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    for f in files:
        name = os.path.basename(f).upper()
        stem, _, ext = name.partition(".")
        if len(stem) > 8 or len(ext) > 3 or "." in ext:
            raise RuntimeError(f"{item}: {name} isn't an 8.3 name, which DOS can't copy")
        if name.lower() in setup_names:
            raise RuntimeError(f"{item}: {name} would replace Windows Setup's own")
        shutil.copy(f, os.path.join(stage, name))
    iso = os.path.join(ctx.vmdir, "driver.iso")
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "DRIVER", "-o", iso, stage], check=True, capture_output=True)
    return iso


def setup_names(iso, folder):
    """The lower-case names of the files in the Windows CD's setup folder."""
    out = subprocess.run(["7z", "l", "-slt", iso], capture_output=True, text=True, check=True).stdout
    paths = re.findall(r"^Path = (.+)$", out, re.M)
    return {os.path.basename(p).lower() for p in paths if os.path.dirname(p).lower() == folder.lower()}


def check_display(disk, log=print):
    """Fail a master whose display is still Windows' Standard VGA, as its registry (SYSTEM.DAT,
    read from the disk image) names it. Windows 95 keeps Setup's VGA entry after a vendor driver
    replaced it: a verified desktop wider than 640 pixels, which Standard VGA can't show, settles
    that."""
    import glob
    import struct
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["7z", "e", "-y", f"-o{tmp}", disk, "WINDOWS/SYSTEM.DAT"], capture_output=True, check=True)
        data = open(os.path.join(tmp, "SYSTEM.DAT"), "rb").read()
    found = re.findall(rb"DriverDesc([ -~]{4,80})", data)
    vga = [d for d in found if re.match(rb"Standard (PCI )?(Graphics|Display) Adapter \(VGA\)", d)]
    shots = sorted(glob.glob(os.path.join(os.path.dirname(disk), "shots", "*-desktop.png")))
    width = struct.unpack(">I", open(shots[-1], "rb").read(24)[16:20])[0] if shots else 0   # PNG IHDR
    if vga and width > 640:
        vga = []
    if vga:
        raise RuntimeError("the display is on Windows' Standard VGA driver (640x480, 16 colours): "
                           "add the card's driver to lib/win9xdrivers.py")
    log("display driver: " + ", ".join(sorted({d.decode() for d in found if re.search(rb"(?i)vga|graphic|display|voodoo|3dfx|matrox|millennium|s3 |sis|savage|virge|trio|mach|rage|cirrus|gx|tseng|et4000|trident|ati |intel|i740|oak|paradise|western digital|chips|number nine|riva|nvidia", d)})))
