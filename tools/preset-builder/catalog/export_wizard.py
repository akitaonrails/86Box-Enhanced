#!/usr/bin/env python3
"""Write the Wizard's catalog.json for 86Box-Enhanced (src/qt/presets/catalog.json).

  python3 export_wizard.py [OUT]     default OUT: $WIZARD_CATALOG or ../../wizard-catalog.json

Every preset carries its 86Box configuration as a template, made by the same lib/machine.write_vm
the image builder uses, so the Wizard and the pre-installed masters agree on the hardware. The
template's hard disk is "@DISK@" with the default size's geometry; the Wizard puts in the file name
and keeps the geometry.
"""
import importlib.util
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from lib import machine as M  # noqa: E402


def load(n):
    spec = importlib.util.spec_from_file_location(n, os.path.join(HERE, f"{n}.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# CPU tiers as in systems.py and compat.py: 0 8088, 1 286, 2 386, 3 486, 4 Pentium, 5 PMMX/PPro/K6,
# 6 PII and later. Taken from compat.py so there's one table.
DISK_MB = {0: 40, 1: 100, 2: 500, 3: 500, 4: 2000, 5: 2000, 6: 4000}


def cpu_tier(p, table):
    if p["cpu"][0] not in table:
        raise SystemExit(f"{p['id']}: CPU family {p['cpu'][0]} has no tier in compat.py")
    return table[p["cpu"][0]]


def main():
    pm, sm = load("presets"), load("systems")
    cwd = os.getcwd()
    os.chdir(HERE)                      # compat.py loads its siblings by relative path
    try:
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            tiers = load("compat").TIER
    finally:
        os.chdir(cwd)
    out = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "WIZARD_CATALOG", os.path.join(HERE, "..", "..", "..", "src", "qt", "presets", "catalog.json"))
    presets = []
    with tempfile.TemporaryDirectory() as tmp:
        for p in pm.P:
            tier = cpu_tier(p, tiers)
            size = DISK_MB[tier]
            cyl, hpc, spt = M.disk_chs(p, size)
            if M.fixed_chs(p):          # its one drive type: the size is that type's
                size = cyl * hpc * spt * 512 // (1024 * 1024)
            sec = M.write_vm(os.path.join(tmp, p["id"]), p,
                             disk=dict(path="@DISK@", cyl=cyl, hpc=hpc, spt=spt))
            drives = sec["Floppy and CD-ROM drives"]
            q = dict(p)
            q["cpu_tier"] = tier
            q["disk_mb"] = size
            if M.fixed_chs(p):
                q["disk_chs"] = [cyl, hpc, spt]     # the Wizard keeps it whatever the size
            q["fdd"] = [drives.get("fdd_01_type"), drives.get("fdd_02_type")]
            q["cdrom"] = any(k.startswith("cdrom_01") for k in drives)
            q["art"] = f"art/{p['id']}.jpg"
            q["config"] = [[s, [[k, str(v)] for k, v in kv.items()]] for s, kv in sec.items()]
            presets.append(q)
    with open(os.path.join(HERE, "..", "manifest.json")) as f:
        roms = json.load(f)["roms"]
    doc = {"version": 2, "eras": [dict(id=a, range=b, title=c) for a, b, c in pm.ERAS],
           "roms": {k: roms[k] for k in ("url", "sha256", "version", "note")},
           "presets": presets, "systems": sm.S}
    with open(out, "w") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{out}: {len(presets)} presets, {len(sm.S)} systems")


if __name__ == "__main__":
    main()
