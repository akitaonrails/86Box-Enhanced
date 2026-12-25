#!/usr/bin/env python3
"""Make a new, writable VM from a read-only master image.

  newvm.py PRESET OS DEST_DIR

Copies the master's disk (sparse), CMOS (nvr/) and 86box.cfg into DEST_DIR, which must not exist.
The master itself is never opened by 86Box, so it can't be changed by using the VM. This is the
same copy the Wizard makes when a new PC is created from a preset with a pre-installed OS.
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib import config  # noqa: E402


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    preset, os_id, dest = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
    src = os.path.join(config.IMAGES, preset, os_id)
    if not os.path.exists(os.path.join(src, "disk.img")):
        sys.exit(f"no master at {src}: build it with build.py {preset} {os_id}")
    if os.path.exists(dest):
        sys.exit(f"{dest} already exists")
    os.makedirs(dest)
    # --reflink=auto shares blocks on filesystems that can (Btrfs, XFS); otherwise a sparse copy.
    subprocess.run(["cp", "--reflink=auto", "--sparse=always", os.path.join(src, "disk.img"), dest], check=True)
    shutil.copy(os.path.join(src, "86box.cfg"), dest)
    if os.path.isdir(os.path.join(src, "nvr")):
        shutil.copytree(os.path.join(src, "nvr"), os.path.join(dest, "nvr"))
    subprocess.run(["chmod", "-R", "u+w", dest], check=True)
    print(f"new VM in {dest} (from {src})")
    print(f"run: 86Box -P {dest}   or add the folder in the VM Manager")


if __name__ == "__main__":
    main()
