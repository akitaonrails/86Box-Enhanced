#!/usr/bin/env python3
"""A set-up CMOS for every preset, so a new VM from the Wizard boots without "Press F1".

  bios_nvr.py [PRESET...] [-j N]       no presets: all of them
  bios_nvr.py --export PRESETS_DIR     copy the results into <86Box>/src/qt/presets/nvr, rewrite presets.qrc

For each preset and each hard disk size the Wizard can give it (the preset's size, or less when an
OS has a limit: DOS 3.3's 504 MB, for example), this boots a VM with a blank disk of that size, runs
the same BIOS setup as the image builder (lib/bios.py), reboots, and fails if the BIOS still stops
for setup. The CMOS files go to images/bios/<preset>/<MB>/. Older BIOSes keep the drive geometry in
CMOS, hence one per size. Only the *.nvr files are kept: flash images (*.bin) hold a copy of the
BIOS ROM, and 86Box makes them again from the ROM set.
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.join(HERE, "..")
sys.path.insert(0, ROOT_DIR)
from lib import bios, cmos, config, machine as M, probe  # noqa: E402
from lib.emu import Emu                             # noqa: E402

OUT = os.path.join(config.ROOT, "images", "bios")
# What a BIOS that still wants setup says (only used to explain a failure).
STILL_ASKING = (r"F1 to|<F1>|F1 KEY|RESUME|[Cc]hecksum|Defaults [Ll]oaded|Not Set|Options Not Set|"
                r"Invalid [Cc]onfiguration|Run SETUP|run SETUP|CMOS (Battery|Display|Memory)")
BOOTING = bios.BOOTING


_CATALOG = None


def disk_sizes(preset_id):
    """The hard disk sizes the Wizard can make for a preset (PresetCatalog::diskMbFor)."""
    global _CATALOG
    if _CATALOG is None:
        # A file of this process's own: builds run in parallel (build-all.py --jobs), and one
        # reading the file while another rewrites it reads half a catalog.
        path = os.path.join(config.WORK, f"wizard-catalog-{os.getpid()}.json")
        try:
            subprocess.run([sys.executable, os.path.join(ROOT_DIR, "catalog", "export_wizard.py"), path],
                           check=True, stdout=subprocess.DEVNULL)
            _CATALOG = json.load(open(path))
        finally:
            if os.path.exists(path):
                os.unlink(path)
    cat = _CATALOG
    p = next(x for x in cat["presets"] if x["id"] == preset_id)
    # Only the caps of the OSes this preset offers: those are the sizes the Wizard picks.
    caps = {s["max_hdd_mb"] for s in cat["systems"] if s["id"] in p["os"] and s.get("max_hdd_mb")}
    return sorted({p["disk_mb"]} | {min(p["disk_mb"], c) for c in caps}, reverse=True)


def make_vm(preset_id, mb, vmdir):
    """A VM with a blank disk of mb and a blank CMOS (or a direct-written one: lib/cmos.py)."""
    preset = M.PRESETS[preset_id]
    shutil.rmtree(vmdir, ignore_errors=True)
    os.makedirs(vmdir)
    disk = os.path.join(vmdir, "disk.img")
    cyl, hpc, spt = M.create_raw_disk(disk, mb, preset)
    sec = M.write_vm(vmdir, preset, disk=dict(path=disk, cyl=cyl, hpc=hpc, spt=spt),
                     time_sync=cmos.build_time_sync(preset["machine"]))
    import build
    build.prepare_nvr(vmdir, preset, sec, print)
    keep_pristine_flash(vmdir)
    return (cyl, hpc, spt), [sec["Floppy and CD-ROM drives"].get(f"fdd_0{i}_type") for i in (1, 2)]


# Intel boot-block flash (intel_flash.c): 86Box saves the chip without its boot block, as the
# main blocks (a copy of the BIOS) then the two data blocks, where Intel, Phoenix and AMI BIOSes
# keep ESCD and DMI. 86Box loads a file the size of the data blocks into them alone.
# Saved size -> size of the two data blocks.
FLASH_DATA = {120 << 10: 8 << 10, 240 << 10: 16 << 10, 496 << 10: 16 << 10}
# The other flash chips save the whole chip, and load a shorter file into its start.
FLASH_BLOCK = 64 << 10
PRISTINE = "pristine-flash"


def keep_pristine_flash(vmdir):
    """Keep the flash files of the warm-up run (the ROM as loaded), to tell settings from code."""
    nvr, keep = os.path.join(vmdir, "nvr"), os.path.join(vmdir, PRISTINE)
    os.makedirs(keep, exist_ok=True)
    for f in os.listdir(nvr) if os.path.isdir(nvr) else []:
        if f.endswith(".bin"):
            shutil.copy(os.path.join(nvr, f), keep)


def flash_settings_only(vmdir):
    """Cut each flash file down to the part the BIOS keeps its settings in, so what ships has
    no copy of the BIOS: the Intel data blocks, or for other chips the leading 64 KB blocks
    up to the last change, when the ROM leaves them blank. A flash file with no such part is
    removed; the boot checks then show whether the BIOS needs it."""
    nvr = os.path.join(vmdir, "nvr")
    for f in os.listdir(nvr) if os.path.isdir(nvr) else []:
        if not f.endswith(".bin"):
            continue
        path, before = os.path.join(nvr, f), os.path.join(vmdir, PRISTINE, f)
        data = open(path, "rb").read()
        rom = open(before, "rb").read() if os.path.exists(before) else b""
        if len(data) < len(rom):
            continue                        # cut already, and the BIOS left it so
        if len(data) in FLASH_DATA and len(data) == len(rom):
            tail = len(data) - FLASH_DATA[len(data)]
            if data[:tail] == rom[:tail]:
                open(path, "wb").write(data[tail:])
                continue
        elif len(data) == len(rom) and len(data) % FLASH_BLOCK == 0:
            changed = [i for i in range(0, len(data), FLASH_BLOCK) if data[i:i + FLASH_BLOCK] != rom[i:i + FLASH_BLOCK]]
            end = changed[-1] + FLASH_BLOCK if changed else 0
            if changed and rom[:end] == b"\xff" * end:
                open(path, "wb").write(data[:end])
                continue
        os.unlink(path)


def wait_text(e, pattern, timeout_ms, ocr=False):
    """Wait for pattern on a text screen (or by OCR every 5 s); the match, or None."""
    for i in range(timeout_ms // 1000):
        m = re.search(pattern, (e.ocr_text() if i % 5 == 0 else "") if ocr else e.screen_text() or "")
        if m:
            return m
        e.step(1000)
    return None


# Shown once after a setup change while the BIOS rebuilds its PnP data (ESCD); F1 goes on and the
# next boot is clean (the Dell GX1 after loading its defaults).
ESCD_REBUILT = r"Plug & Play Configuration Error"


def settle(e):
    """One launch to let the BIOS rebuild its PnP data, pressing F1 past ESCD_REBUILT, so the
    files the Wizard ships are the settled ones. The checks after it must then boot clean."""
    e.start()
    for _ in range(60):
        text = e.screen_text() or ""
        if re.search(ESCD_REBUILT, text):
            e.press("f1", after_ms=2000)
            wait_boot(e, 60000)
            break
        if re.search(BOOTING, text):
            break
        e.step(1000)
    e.stop()


def wait_boot(e, timeout_ms, machine=None):
    """Wait until the BIOS looks for something to boot (text, or OCR every 5 s in graphics). A
    machine in bios.NO_BOOT_MESSAGE: 30 s, then its screen mustn't still ask for setting up."""
    if machine in bios.NO_BOOT_MESSAGE:
        e.step(30000)
        return not re.search(bios.NO_BOOT_MESSAGE[machine], e.ocr_text())
    waited = 0
    while not re.search(BOOTING, e.screen_text() or (e.ocr_text() if waited % 5000 == 0 else "")):
        if waited >= timeout_ms:
            return False
        e.step(1000)
        waited += 1000
    return True


def one(preset_id, mb):
    preset = M.PRESETS[preset_id]
    vmdir = os.path.join(config.WORK, f"bios-{preset_id}-{mb}")
    (cyl, hpc, spt), fdds = make_vm(preset_id, mb, vmdir)
    log = lambda m: print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)  # noqa: E731
    e = Emu(config.EXE, vmdir, rompath=config.ROMS, log=log)
    e.start()
    try:
        bios.setup(e, preset, disk=(cyl, hpc, spt), fdds=fdds)
        e.shot("setup-done")
        # Let the reboot after the save run on to the disk: stopping during that POST leaves
        # Phoenix BIOSes reporting "0280: Previous boot incomplete" next time.
        wait_boot(e, 60000, preset["machine"])
        e.stop()
        settle(e)
        if preset["machine"] in cmos.EXT_MEMORY_FIX:
            cmos.sync_ext_memory(os.path.join(vmdir, "nvr", preset["machine"] + ".nvr"))
        # Then check two launches the way the Wizard's user makes them: a new 86Box process each
        # (a warm reboot in the same process hangs the FIC VA-502 with a ViRGE, which a user
        # never sees). A BIOS that still wants setup stops at its prompt; hints that every boot
        # shows ("Press <F1> Key if you want to run SETUP") pass by.
        for attempt in ("first", "second"):
            flash_settings_only(vmdir)      # what the Wizard ships; a BIOS may save it whole again
            e.start()
            if not wait_boot(e, 120000, preset["machine"]):
                scr = e.any_text()
                e.shot("stuck")
                why = "still stops for setup" if re.search(STILL_ASKING, scr) else "doesn't try to boot"
                raise RuntimeError(f"after setup, the {attempt} launch: the BIOS {why}:\n{scr}")
            if attempt == "first":
                e.stop()
        e.shot("boots")
        e.stop()
        # Giving up on a blank disk isn't enough: a BIOS does that with its diskette and disk
        # controllers switched off too (the Dell GX1's setup on a blank CMOS). Boot the probe
        # floppy, which shows both work.
        if fdds[0]:
            flash_settings_only(vmdir)
            e.start()
            e.fdd(0, probe.make(os.path.join(vmdir, "probe.img"), fdds[0]))
            ocr = preset["machine"] in bios.NO_BOOT_MESSAGE
            # Tesseract misreads "86PROBE" in the Mindset's small font, but not the result.
            m = wait_text(e, r"(HD OK|NO HD)" if ocr else probe.RESULT, 120000, ocr=ocr)
            e.shot("probe")
            if not m:
                raise RuntimeError(f"after setup, the BIOS doesn't boot from A:\n{e.any_text()}")
            # Not the cfg's hdc_1: 86Box leaves out "internal" (an onboard IDE) when it saves.
            if m.group(1) != "HD OK" and M.has_hdd(preset):       # not the PCjr
                raise RuntimeError("after setup, the BIOS sees no hard disk (86PROBE NO HD)")
            log(f"probe floppy: {m.group(0)}")
    finally:
        e.stop()
    flash_settings_only(vmdir)
    out = os.path.join(OUT, preset_id, str(mb))
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    nvrs = [f for f in os.listdir(os.path.join(vmdir, "nvr"))] if os.path.isdir(os.path.join(vmdir, "nvr")) else []
    for f in nvrs:
        if f.endswith((".nvr", ".bin")):
            shutil.copy(os.path.join(vmdir, "nvr", f), out)
    shutil.copytree(os.path.join(vmdir, "shots"), os.path.join(out, "shots"))
    log(f"{preset_id} {mb} MB: {', '.join(f for f in nvrs if f.endswith('.nvr')) or 'no CMOS (XT class)'}")
    shutil.rmtree(vmdir, ignore_errors=True)


def export(presets_dir):
    """Copy the CMOS and flash data files into <86Box>/src/qt/presets/nvr/<preset>/<MB>/ and rewrite
    presets.qrc (catalog.json, art/*.jpg, nvr/**), so the Wizard ships them."""
    dest = os.path.join(presets_dir, "nvr")
    shutil.rmtree(dest, ignore_errors=True)
    files = []
    for pid in sorted(os.listdir(OUT)):
        if pid not in M.PRESETS:
            continue
        wanted = disk_sizes(pid)        # results for sizes the Wizard no longer makes stay behind
        for mb in sorted((d for d in os.listdir(os.path.join(OUT, pid)) if int(d) in wanted), key=int):
            for f in sorted(os.listdir(os.path.join(OUT, pid, mb))):
                if f.endswith((".nvr", ".bin")):
                    os.makedirs(os.path.join(dest, pid, mb), exist_ok=True)
                    shutil.copy(os.path.join(OUT, pid, mb, f), os.path.join(dest, pid, mb, f))
                    files.append(f"nvr/{pid}/{mb}/{f}")
    art = sorted(f"art/{f}" for f in os.listdir(os.path.join(presets_dir, "art")) if f.endswith(".jpg"))
    lines = ["<!DOCTYPE RCC>", '<RCC version="1.0">', '    <qresource prefix="/presets">']
    lines += [f"        <file>{f}</file>" for f in ["catalog.json"] + art + files]
    lines += ["    </qresource>", "</RCC>", ""]
    open(os.path.join(presets_dir, "presets.qrc"), "w").write("\n".join(lines))
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("presets", nargs="*")
    ap.add_argument("-j", type=int, default=max(1, os.cpu_count() // 4))
    ap.add_argument("--one", nargs=2, metavar=("PRESET", "MB"))
    ap.add_argument("--export", metavar="DIR")
    ap.add_argument("--prep", nargs=3, metavar=("PRESET", "MB", "VMDIR"),
                    help="only make the VM, to work out a BIOS by hand with tools/ctl.py")
    a = ap.parse_args()
    if a.prep:
        return make_vm(a.prep[0], int(a.prep[1]), os.path.abspath(a.prep[2]))
    if a.one:
        return one(a.one[0], int(a.one[1]))
    if a.export:
        print(f"{len(export(a.export))} CMOS files exported to {a.export}/nvr; presets.qrc rewritten")
        return
    jobs = [(p, mb) for p in (a.presets or list(M.PRESETS)) for mb in disk_sizes(p)]
    logdir = os.path.join(config.WORK, "batch-bios")
    os.makedirs(logdir, exist_ok=True)

    def run(job):
        p, mb = job
        log = os.path.join(logdir, f"{p}-{mb}.log")
        t = time.monotonic()
        with open(log, "w") as f:
            r = subprocess.run([sys.executable, __file__, "--one", p, str(mb)], stdout=f,
                               stderr=subprocess.STDOUT, timeout=1800, cwd=ROOT_DIR)
        tail = open(log).read().strip().splitlines()
        err = next((l for l in reversed(tail) if "Error" in l), tail[-1] if tail else "")
        return p, mb, r.returncode, time.monotonic() - t, err

    bad = 0
    with cf.ThreadPoolExecutor(a.j) as ex:
        for p, mb, rc, dt, err in ex.map(run, jobs):
            bad += rc != 0
            print(f"{'OK  ' if rc == 0 else 'FAIL'} {p:28s} {mb:5d} MB {dt:5.0f}s  {'' if rc == 0 else err}", flush=True)
    print(f"{len(jobs) - bad}/{len(jobs)} set up; logs in {logdir}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
