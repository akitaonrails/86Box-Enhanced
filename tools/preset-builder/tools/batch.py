#!/usr/bin/env python3
"""Build one OS on many presets in parallel and summarise.

  batch.py OS [PRESET...] [-j N]      no presets: every preset that lists OS

Logs go to <work>/batch-<os>/<preset>.log; failed builds keep their work folder.
"""
import argparse
import concurrent.futures as cf
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from lib import config, machine as M  # noqa: E402


def run(os_id, preset, logdir):
    log = os.path.join(logdir, preset + ".log")
    t = time.monotonic()
    with open(log, "w") as f:
        r = subprocess.run([sys.executable, os.path.join(HERE, "..", "build.py"), preset, os_id],
                           stdout=f, stderr=subprocess.STDOUT, timeout=3 * 3600)
    tail = open(log).read().strip().splitlines()
    err = next((l for l in reversed(tail) if "Error" in l or "error" in l), tail[-1] if tail else "")
    return preset, r.returncode, time.monotonic() - t, err, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("os")
    ap.add_argument("presets", nargs="*")
    ap.add_argument("-j", type=int, default=max(1, os.cpu_count() // 4))
    a = ap.parse_args()
    presets = a.presets or [p for p, d in M.PRESETS.items() if a.os in d["os"]]
    logdir = os.path.join(config.WORK, f"batch-{a.os}")
    os.makedirs(logdir, exist_ok=True)
    with cf.ThreadPoolExecutor(a.j) as ex:
        results = list(ex.map(lambda p: run(a.os, p, logdir), presets))
    ok = 0
    for preset, rc, wall, err, log in results:
        ok += rc == 0
        print(f"{'OK  ' if rc == 0 else 'FAIL'} {preset:28s} {wall:6.0f}s  {'' if rc == 0 else err[:110]}")
    print(f"{ok}/{len(results)} built; logs in {logdir}")
    sys.exit(0 if ok == len(results) else 1)


if __name__ == "__main__":
    main()
