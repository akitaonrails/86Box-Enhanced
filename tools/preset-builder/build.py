#!/usr/bin/env python3
"""Build a pre-installed 86Box VM for a catalog preset and OS.

  build.py PRESET OS [--size MB] [--keep]

Output: images/hdd/<preset>/<os>/ with 86box.cfg, disk.img, nvr/, build.json and screenshots.
For personal use only: the images contain copyrighted software. Never publish them.
"""
import argparse
import datetime
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import bios, cmos, config, fatdisk, machine as M  # noqa: E402
from lib.emu import Emu                     # noqa: E402

ROOT, EXE, ROMS, WORK = config.ROOT, config.EXE, config.ROMS, config.WORK

def load_recipe(os_id):
    """recipes/<os id>.py, with '-' in the id written as '_' (msdos-622 -> recipes/msdos_622.py)."""
    try:
        return importlib.import_module("recipes." + os_id.replace("-", "_"))
    except ModuleNotFoundError:
        have = sorted(f[:-3].replace("_", "-") for f in os.listdir(os.path.join(HERE, "recipes"))
                      if f.endswith(".py") and not f.startswith("_"))
        sys.exit(f"no recipe for {os_id}; recipes: {', '.join(have)}")


def wizard_disk_mb(preset_id, os_id):
    """PresetCatalog::diskMbFor: the preset's size for its CPU tier, capped by the OS's limit."""
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import bios_nvr
    bios_nvr.disk_sizes(preset_id)                  # loads the exported catalog
    cat = bios_nvr._CATALOG
    p = next(x for x in cat["presets"] if x["id"] == preset_id)
    cap = next((s.get("max_hdd_mb") for s in cat["systems"] if s["id"] == os_id), None)
    return min(p["disk_mb"], cap) if cap else p["disk_mb"]


def set_up_cmos(preset_id, mb):
    """images/bios/<preset>/<mb>/: the CMOS (and flash settings) tools/bios_nvr.py set up and
    checked for this disk size, the same files the Wizard ships. None if there is none."""
    d = os.path.join(config.ROOT, "images", "bios", preset_id, str(mb))
    files = [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))] if os.path.isdir(d) else []
    return d if files else None


def use_cmos(src, vmdir, log):
    nvr = os.path.join(vmdir, "nvr")
    shutil.rmtree(nvr, ignore_errors=True)
    os.makedirs(nvr)
    for f in os.listdir(src):
        if os.path.isfile(os.path.join(src, f)):
            shutil.copy(os.path.join(src, f), nvr)
    subprocess.run(["chmod", "-R", "u+w", nvr], check=True)
    log(f"CMOS: {src}")


def base_of(rec, preset):
    """The master a recipe installs on top of: its BASE, or base_for(preset) when the base depends
    on what the preset offers (Windows 3.x on the newest DOS it has a master for)."""
    if hasattr(rec, "base_for"):
        return rec.base_for(preset)
    return getattr(rec, "BASE", None)


GUEST_LIBS = ["dosextras", "dossetup", "win2setup", "win3setup", "win9xsetup", "win9xdrivers", "ntsetup", "os2setup", "pointer", "beosgui"]


def recipe_hash(os_id, preset=None):
    """sha256 of the recipe file, its base's, the lib modules recipes share for guest setup and
    the preset's definition: tools/build-all.py rebuilds a master when this changes."""
    import hashlib
    h = hashlib.sha256()
    names = [os.path.join("recipes", os_id.replace("-", "_") + ".py")]
    base = base_of(load_recipe(os_id), preset) if preset else getattr(load_recipe(os_id), "BASE", None)
    if base:
        names.append(os.path.join("recipes", base.replace("-", "_") + ".py"))
    # The guest-setup modules they use, and the ones those use (win3setup uses dossetup).
    for n in names:
        for mod in GUEST_LIBS:
            path = os.path.join("lib", mod + ".py")
            if path not in names and re.search(rf"\b{mod}\b", open(os.path.join(HERE, n)).read()):
                names.append(path)
    for n in names:
        h.update(open(os.path.join(HERE, n), "rb").read())
    if preset:
        # The machine itself: a preset whose card or board changes needs its masters again.
        import json
        h.update(json.dumps(preset, sort_keys=True, default=str).encode())
    return h.hexdigest()


def master_cfg(cfg):
    """A master's 86box.cfg as a new machine should start: no install media in the drives, no
    build paths in the media history, and no uuid (86Box stops to ask whether a VM whose uuid
    doesn't match its folder was moved or copied, and every Wizard machine is a copy)."""
    cfg = re.sub(r"(?m)^(fdd|cdrom|zip|mo)_\d+_image_history_\d+ = .*\n", "", cfg)
    cfg = re.sub(r"(?m)^(fdd_\d+_fn|cdrom_\d+_image_path|zip_\d+_fn|mo_\d+_fn) = .*\n", "", cfg)
    return re.sub(r"(?m)^uuid = .*\n", "", cfg)


class Ctx:
    def __init__(self, preset, os_id, media, vmdir, bios_kw):
        self.preset, self.os_id, self.media, self.vmdir, self.bios_kw = preset, os_id, media, vmdir, bios_kw

    cmos = None              # set: the machine has a set-up CMOS, so there's no BIOS setup to run

    def bios_setup(self, e):
        if self.cmos:
            e.log(f"BIOS: already set up ({self.cmos})")
            return
        bios.setup(e, self.preset, disk=self.disk, fdds=self.fdds, **self.bios_kw)


def prepare_nvr(vmdir, preset, sec, log):
    """Let 86Box create the nvr file in a short first run; for machines with no ROM setup, then
    fill in a valid AT CMOS.

    Some boards never start without an nvr file: the ABIT BX6 with a Voodoo3 shows nothing on a
    first boot, however long it runs, and boots normally once 86Box has saved one. Stopping the
    first run saves it.
    """
    e = Emu(EXE, vmdir, rompath=ROMS, log=log)
    e.start(); e.step(1000); e.stop()
    if preset["machine"] in cmos.NO_ROM_SETUP:
        write_at_cmos(vmdir, preset, sec, log)


def write_at_cmos(vmdir, preset, sec, log):
    nvrs = [os.path.join(vmdir, "nvr", f) for f in os.listdir(os.path.join(vmdir, "nvr"))]
    drives = [sec["Floppy and CD-ROM drives"].get(f"fdd_0{i}_type") for i in (1, 2)]
    base, ext = cmos.memory_split(preset)
    for n in nvrs:
        regs = open(n, "rb").read()
        open(n, "wb").write(cmos.at_cmos(regs, drives, base, ext, preset["video"]))
    log(f"CMOS written directly: floppies {drives}, {base} KB base, {ext} KB extended")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("preset")
    ap.add_argument("os")
    ap.add_argument("--size", type=int)
    ap.add_argument("--keep", action="store_true", help="keep the work directory")
    ap.add_argument("--hold-on-error", action="store_true",
                    help="if the install fails, leave the emulator running for tools/ctl.py")
    a = ap.parse_args()

    preset = M.PRESETS[a.preset]
    if a.os not in preset["os"]:
        sys.exit(f"{a.os} is not listed as compatible with {a.preset}: {preset['os']}")
    rec = load_recipe(a.os)
    shape = rec.vm_shape(preset) if hasattr(rec, "vm_shape") else {}
    # Changes the OS needs in the machine itself, kept in the master's 86box.cfg (a network card
    # the OS has a driver for: Windows for Workgroups gets an ISA NE2000 on PCI boards).
    preset = dict(preset, **(shape.get("preset") or {}))
    # The disk the Wizard makes for this preset and OS, unless the recipe or --size says otherwise,
    # so the CMOS set up for that size (images/bios) fits and a master matches a fresh Wizard VM.
    size = a.size or shape.get("disk_mb") or rec.DISK_MB or wizard_disk_mb(a.preset, a.os)

    if not os.access(EXE, os.X_OK):
        sys.exit(f"no 86Box binary at {EXE}: run tools/build-86box.sh first, or set EMU86")
    vmdir = os.path.join(WORK, f"{a.preset}--{a.os}")
    shutil.rmtree(vmdir, ignore_errors=True)
    os.makedirs(vmdir)
    disk = os.path.join(vmdir, "disk.img")
    base = base_of(rec, preset)
    overrides = dict(shape.get("overrides") or {})
    if base:
        # A layer on another master (GEM on FreeDOS): start from a copy of that master's disk and CMOS.
        base_dir = os.path.join(config.IMAGES, a.preset, base)
        if not os.path.exists(os.path.join(base_dir, "disk.img")):
            sys.exit(f"{a.os} is installed on top of {base}: build.py {a.preset} {base} first")
        cyl, hpc, spt = json.load(open(os.path.join(base_dir, "build.json")))["geometry"]
        size = cyl * hpc * spt * 512 // (1024 * 1024)
        subprocess.run(["cp", "--sparse=always", os.path.join(base_dir, "disk.img"), disk], check=True)
        subprocess.run(["chmod", "u+w", disk], check=True)
        if os.path.isdir(os.path.join(base_dir, "nvr")):
            shutil.copytree(os.path.join(base_dir, "nvr"), os.path.join(vmdir, "nvr"))
            subprocess.run(["chmod", "-R", "u+w", os.path.join(vmdir, "nvr")], check=True)
    else:
        cyl, hpc, spt = M.create_raw_disk(disk, size, preset)
    if hasattr(rec, "transfer"):
        # Files for the guest, on a second hard disk the recipe copies from (lib/fatdisk.py).
        tdir = os.path.join(vmdir, "transfer")
        os.makedirs(tdir)
        rec.transfer(preset, tdir)
    transfer_floppy = None
    if hasattr(rec, "transfer") and getattr(rec, "TRANSFER", "disk") == "floppy":
        # The same files on a floppy for the A: drive, for recipes that read them in DOS: every
        # BIOS sees A:, while a second hard disk needs each BIOS's setup to detect it.
        transfer_floppy = os.path.join(vmdir, "transfer-a.img")
        fdd_a = (shape.get("fdd_types") or M.period_fdds(dict(preset, **(shape.get("install_on") or {}))))[0]
        fatdisk.make_floppy(tdir, transfer_floppy, fdd_a)
    elif hasattr(rec, "transfer"):
        tdisk = os.path.join(vmdir, "transfer.img")
        tc, th, ts = fatdisk.make(tdir, tdisk, getattr(rec, "TRANSFER_MB", 32))
        overrides.setdefault("Hard disks", {}).update({
            "hdd_02_parameters": f"{ts}, {th}, {tc}, 0, ide", "hdd_02_fn": tdisk, "hdd_02_ide_channel": "0:1"})
    # A recipe can install on a "donor": a similar machine that can read the install media (the
    # IBM PC and XT BIOSes can't use 720K drives). The disk is then booted and checked on the real
    # preset, which shares the donor's disk controller.
    donor = shape.get("install_on")
    target = preset
    if donor:
        preset = dict(target, **donor)
    sec = M.write_vm(vmdir, preset, disk=dict(path=disk, cyl=cyl, hpc=hpc, spt=spt), fdd_types=shape.get("fdd_types"),
                     time_sync=cmos.build_time_sync(preset["machine"]),
                     overrides=overrides)

    log_f = open(os.path.join(vmdir, "build.log"), "w")
    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        log_f.write(line + "\n"); log_f.flush()

    ctx = Ctx(preset, a.os, os.path.join(ROOT, "media", rec.MEDIA), vmdir, getattr(rec, "BIOS", {}))
    ctx.disk = (cyl, hpc, spt)
    ctx.transfer_floppy = transfer_floppy
    ctx.target = target             # the preset itself, also while installing on a donor
    ctx.target_cpu = rec.cpu_tag(target) if donor and hasattr(rec, "cpu_tag") else None
    ctx.fdds = [sec["Floppy and CD-ROM drives"].get(f"fdd_0{i}_type") for i in (1, 2)]
    e = Emu(EXE, vmdir, rompath=ROMS, log=log)
    t0 = time.monotonic()
    if not base:
        # A set-up CMOS has the preset's own floppy drives: not for a donor or other drives.
        ctx.cmos = None if donor else set_up_cmos(a.preset, size)
        if ctx.cmos:
            use_cmos(ctx.cmos, vmdir, log)
        else:
            prepare_nvr(vmdir, preset, sec, log)
    e.start(detach=a.hold_on_error)
    try:
        log(f"installing {a.os} on {a.preset} ({size} MB disk, {cyl}/{hpc}/{spt})"
            + (f", on donor {preset['machine']}" if donor else ""))
        rec.install(e, ctx)
        log("install finished; verifying boot from the hard disk")
        rec.verify(e, ctx)
        if e.alive():                   # not when the guest powered the machine off
            e.shot("verified")
        emu_ms = e.stepped_ms
    except BaseException:
        if a.hold_on_error:
            e.close()
            log(f"failed; the machine is still running: tools/ctl.py {vmdir} screen")
            raise
        e.stop()
        raise
    e.stop()
    if donor:
        # Move the disk to the real preset and check that it boots there too.
        shutil.rmtree(os.path.join(vmdir, "nvr"), ignore_errors=True)
        sec = M.write_vm(vmdir, target, disk=dict(path=disk, cyl=cyl, hpc=hpc, spt=spt),
                         fdd_types=shape.get("target_fdd_types"),
                         time_sync=cmos.build_time_sync(target["machine"]))
        ctx.cmos = set_up_cmos(a.preset, size)
        if ctx.cmos:
            use_cmos(ctx.cmos, vmdir, log)
        else:
            prepare_nvr(vmdir, target, sec, log)
        ctx.preset = target
        ctx.fdds = [sec["Floppy and CD-ROM drives"].get(f"fdd_0{i}_type") for i in (1, 2)]
        e = Emu(EXE, vmdir, rompath=ROMS, log=log)
        e.shots = os.path.join(vmdir, "shots"); e.shot_n = 100
        e.start(detach=a.hold_on_error)
        try:
            log(f"verifying on the target machine {target['machine']}")
            if hasattr(rec, "verify_target"):
                rec.verify_target(e, ctx)
            else:
                rec.verify(e, ctx)
            if e.alive():
                e.shot("verified-target")
            emu_ms += e.stepped_ms
        except BaseException:
            if a.hold_on_error:
                e.close()
                log(f"failed; the machine is still running: tools/ctl.py {vmdir} screen")
                raise
            e.stop()
            raise
        e.stop()
        preset = target
    if hasattr(rec, "check_disk"):      # what can be read from the finished disk on the host
        rec.check_disk(disk, log)
    wall = time.monotonic() - t0
    log(f"done: {emu_ms/1000:.0f} s emulated in {wall:.0f} s")

    out = os.path.join(config.IMAGES, a.preset, a.os)
    if os.path.exists(out):
        subprocess.run(["chmod", "-R", "u+w", out], check=True)
    for _ in range(10):                 # on NFS a delete can take a moment to show
        shutil.rmtree(out, ignore_errors=True)
        if not os.path.exists(out):
            break
        time.sleep(3)
    os.makedirs(out)
    cfg = open(os.path.join(vmdir, "86box.cfg")).read().replace(disk, "disk.img")
    cfg = re.sub(r"(?m)^hdd_02_.*\n", "", cfg)          # the transfer disk stays behind
    # Built with the RTC on emulated time; people run it in real time, with the host's clock.
    cfg = re.sub(r"(?m)^time_sync = .*$", "time_sync = local", cfg)
    cfg = master_cfg(cfg)
    open(os.path.join(out, "86box.cfg"), "w").write(cfg)
    subprocess.run(["cp", "--sparse=always", disk, os.path.join(out, "disk.img")], check=True)
    if os.path.isdir(os.path.join(vmdir, "nvr")):       # XT-class machines have no CMOS
        shutil.copytree(os.path.join(vmdir, "nvr"), os.path.join(out, "nvr"))
    shutil.copytree(os.path.join(vmdir, "shots"), os.path.join(out, "shots"))
    shutil.copy(os.path.join(vmdir, "build.log"), out)
    json.dump(dict(preset=a.preset, os=a.os, base=base, built=datetime.datetime.now().isoformat(timespec="seconds"),
                   disk_mb=size, geometry=[cyl, hpc, spt], emulated_s=round(emu_ms / 1000), wall_s=round(wall),
                   emulator_commit=open(EXE + ".commit").read().strip() if os.path.exists(EXE + ".commit") else None,
                   roms=open(os.path.join(ROMS, ".fetched")).read().strip() if os.path.exists(os.path.join(ROMS, ".fetched")) else None,
                   recipe_sha256=recipe_hash(a.os, M.PRESETS[a.preset]),
                   personal_use_only=True), open(os.path.join(out, "build.json"), "w"), indent=1)
    # Masters are read-only: VMs are made from copies (tools/newvm.py, or the wizard).
    subprocess.run(["chmod", "-R", "a-w", out], check=True)
    log(f"output: {out}")
    if not a.keep:
        shutil.rmtree(vmdir, ignore_errors=True)


if __name__ == "__main__":
    main()
