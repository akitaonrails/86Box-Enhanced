#!/usr/bin/env python3
"""Download, verify and unpack everything in manifest.json.

  fetch.py status            what is present, verified, missing (default)
  fetch.py all               fetch every official item, verify and unpack manual items already downloaded
  fetch.py ID...             the same for some items (roms, freedos, ...)
  fetch.py status --record   write the sha256 of downloads that have none yet into manifest.json

Official items are downloaded from their publisher. Archive items are downloaded from the
Internet Archive (archive.org), file by file, each pinned by the md5 archive.org publishes and the
sha256 recorded the first time it was verified. Manual items are never downloaded automatically:
save the file from the page shown into downloads/<id>/ and run fetch.py again. WinWorld's
robots.txt disallows /download/, so its pages are only ever linked, never fetched.
"""
import argparse
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from lib import config  # noqa: E402

UA = "86box-builder/1 (+local personal use)"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def items(manifest):
    yield manifest["roms"]
    yield from manifest["media"]


def dl_dir(item):
    return os.path.join(config.DOWNLOADS, item["id"])


def local_file(item):
    d = dl_dir(item)
    if item.get("file") and os.path.exists(os.path.join(d, item["file"])):
        return os.path.join(d, item["file"])
    pat = item.get("match")
    if pat and os.path.isdir(d):
        hits = sorted(f for f in os.listdir(d) if fnmatch.fnmatch(f.lower(), pat.lower()))
        if hits:
            return os.path.join(d, hits[0])
    return None


def dest_dir(item):
    return os.path.join(config.ROOT, item["dest"]) if item.get("dest") else os.path.join(config.MEDIA, item["id"])


def download(item):
    return download_url(item["url"], os.path.join(dl_dir(item), item["file"]))


def download_url(url, path, size=None, tries=5):
    """Download url to path, resuming a partial <path>.part left by an interrupted run. With size,
    a transfer that ends short (archive.org drops long connections) is resumed, up to tries times,
    and the file only gets its final name once it is whole."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    for attempt in range(tries):
        have = os.path.getsize(tmp) if os.path.exists(tmp) else 0
        if size and have == size:
            break
        print(f"  downloading {url}" + (f" (resuming at {have >> 20} MB)" if have else ""))
        headers = {"User-Agent": UA}
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                resumed = have and r.status == 206
                with open(tmp, "ab" if resumed else "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
        except OSError as ex:
            print(f"  interrupted: {ex}")
        if not size or os.path.getsize(tmp) == size:
            break
    if size and os.path.getsize(tmp) != size:
        raise OSError(f"{url}: got {os.path.getsize(tmp)} of {size} bytes after {tries} tries; run again to resume")
    os.replace(tmp, path)
    return path


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def archive_name(f):
    """The local file name of an archive item's file: its "as", else the URL's last part."""
    return f.get("as") or urllib.parse.unquote(f["url"].rsplit("/", 1)[1])


def process_archive(item, fetch=True, record=None):
    """An item made of files from archive.org: download what is missing, check each against its
    pinned md5 (and sha256, once recorded), and unpack them together into media/<id>/."""
    paths, unpinned = [], []
    for n, f in enumerate(item["files"]):
        path = os.path.join(dl_dir(item), archive_name(f))
        if os.path.exists(path) and f.get("size") and os.path.getsize(path) < f["size"]:
            os.replace(path, path + ".part")        # an earlier, unchecked short download: resume it
        if not os.path.exists(path):
            if not fetch:
                return "missing", f"fetch.py {item['id']} downloads {len(item['files'])} file(s) from archive.org"
            download_url(f["url"], path, f.get("size"))
        if md5(path) != f["md5"]:
            return "BAD", f"{path}: md5 does not match archive.org's {f['md5']} (a changed item, or a bad download)"
        got = sha256(path)
        if f.get("sha256") and got != f["sha256"]:
            return "BAD", f"{path}: sha256 {got} does not match the manifest {f['sha256']}"
        if not f.get("sha256"):
            unpinned.append(n)
            if record is not None:
                record.setdefault(item["id"], {})[n] = got
        paths.append((f, path, got))
    note = "verified" if not unpinned else f"md5 verified, sha256 not yet recorded for {len(unpinned)} file(s)"
    if fetch:
        unpack_archive(item, paths)
        note += ", unpacked"
    return "ok", note


def prune(top, keep):
    """Delete the files under top whose path (relative, case ignored) matches none of the globs
    in keep, then the folders left empty: packages that hold one disk in five image formats
    keep the raw image, which is what the Wizard and the recipes mount."""
    for dirpath, _, names in os.walk(top):
        for n in names:
            rel = os.path.relpath(os.path.join(dirpath, n), top).lower()
            if not any(fnmatch.fnmatch(rel, k.lower()) for k in keep):
                os.remove(os.path.join(dirpath, n))
    for dirpath, dirs, names in sorted(os.walk(top), key=lambda w: -len(w[0])):
        if dirpath != top and not os.listdir(dirpath):
            os.rmdir(dirpath)


def unpack_archive(item, paths):
    dest = dest_dir(item)
    marker = os.path.join(dest, ".fetched")
    want = hashlib.sha256(("".join(got for _, _, got in paths)
                           + json.dumps([(f.get("keep"), f.get("rename")) for f, _, _ in paths])).encode()).hexdigest()
    if os.path.exists(marker) and open(marker).read().split()[0] == want:
        return
    print(f"  unpacking into {dest}")
    os.makedirs(os.path.dirname(dest.rstrip("/")), exist_ok=True)
    staging = tempfile.mkdtemp(prefix=".unpack-", dir=os.path.dirname(dest.rstrip("/")))
    try:
        for f, path, _ in paths:
            into = os.path.join(staging, f.get("into", ""))
            os.makedirs(into, exist_ok=True)
            if f.get("extract", "copy") == "copy":
                shutil.copy(path, os.path.join(into, archive_name(f)))
            elif f["extract"] == "sfx-zip":
                # A self-extracting .exe holding a zip: Python reads it cleanly, where 7-Zip
                # stops with spurious "reparse stream" errors on Microsoft's PKSFX files.
                zipfile.ZipFile(path).extractall(into)
            elif f["extract"] == "7z-lenient":
                # An image 7-Zip reads whole but calls broken (the BeOS Max CD: "open errors",
                # status 2): what it took out is checked below, by the files keep names.
                r = subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", "-bse0", f"-o{into}", path])
                if r.returncode > 2:
                    raise RuntimeError(f"7z failed on {path} ({r.returncode})")
            else:  # zip, 7z, rar: anything 7-Zip reads
                subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{into}", path], check=True)
            if f.get("keep"):
                prune(into, f["keep"])
                for k in f["keep"]:
                    if not any(c in k for c in "*?[") and not os.path.exists(os.path.join(into, k)):
                        raise RuntimeError(f"{k} isn't in {path}")
            for old, new in (f.get("rename") or {}).items():
                os.makedirs(os.path.dirname(os.path.join(into, new)) or into, exist_ok=True)
                os.replace(os.path.join(into, old), os.path.join(into, new))
        if os.path.exists(dest):
            shutil.rmtree(dest)
        os.replace(staging, dest)
    finally:
        if os.path.exists(staging):
            shutil.rmtree(staging)
    with open(marker, "w") as fh:
        fh.write(f"{want} archive.org {len(paths)} file(s)\n")


def unpack(item, path):
    dest = dest_dir(item)
    marker = os.path.join(dest, ".fetched")
    want = item.get("sha256") or sha256(path)
    if os.path.exists(marker) and open(marker).read().split()[0] == want:
        return dest
    print(f"  unpacking into {dest}")
    staging = tempfile.mkdtemp(prefix=".unpack-", dir=os.path.dirname(dest.rstrip("/")) or ".")
    try:
        kind = item.get("extract", "7z")
        if kind in ("tar", "strip1"):
            args = ["tar", "-xf", path, "-C", staging] + (["--strip-components=1"] if kind == "strip1" else [])
            subprocess.run(args, check=True)
        elif kind == "copy":
            shutil.copy(path, staging)
        else:  # zip, 7z and anything else 7-Zip reads
            subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{staging}", path], check=True)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        os.replace(staging, dest)
    finally:
        if os.path.exists(staging):
            shutil.rmtree(staging)
    with open(marker, "w") as f:
        f.write(f"{want} {os.path.basename(path)} {item.get('version', '')}\n")
    return dest


def overlay(item):
    """Copy the files of <root>/<item's overlay> (ROMs no public set may carry, such as the
    Roland MT-32's, put there by hand) into the unpacked item, never over a file of the pinned
    set. Run after every unpack: replacing the set deletes them, the overlay folder keeps them."""
    if not item.get("overlay"):
        return 0
    src, dest, n = os.path.join(config.ROOT, item["overlay"]), dest_dir(item), 0
    for dirpath, _, names in os.walk(src):
        for name in names:
            rel = os.path.relpath(os.path.join(dirpath, name), src)
            to = os.path.join(dest, rel)
            if not os.path.exists(to):
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copy(os.path.join(dirpath, name), to)
                n += 1
    return n


def process(item, fetch=True, record=None):
    if item["kind"] == "archive":
        return process_archive(item, fetch, record)
    path = local_file(item)
    if path is None:
        if item["kind"] == "official" and fetch:
            path = download(item)
        else:
            where = os.path.join(dl_dir(item), item.get("file") or item.get("match", "*"))
            return "missing", f"download from {item.get('page') or item.get('url')} and save as {where}"
    got = sha256(path)
    if item.get("sha256") and got != item["sha256"]:
        return "BAD", f"{path}: sha256 {got} does not match the manifest {item['sha256']}"
    if not item.get("sha256"):
        if record is not None:
            record[item["id"]] = got
        note = f"unpinned sha256 {got}"
    else:
        note = "verified"
    if fetch:
        unpack(item, path)
        note += ", unpacked"
        added = overlay(item)
        if added:
            note += f", {added} file(s) added from {item['overlay']}/"
    return "ok", note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="*", default=["status"])
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args()
    manifest = json.load(open(config.MANIFEST))
    status_only = a.what == ["status"]
    want = None if status_only or a.what == ["all"] else set(a.what)
    record = {} if a.record else None
    bad = 0
    for it in items(manifest):
        if want is not None and it["id"] not in want:
            continue
        state, note = process(it, fetch=not status_only, record=record)
        bad += state != "ok"
        print(f"{state:8s} {it['id']:14s} {it['kind']:9s} {note}")
    if record:
        for it in items(manifest):
            if it["id"] not in record:
                continue
            if it["kind"] == "archive":
                for n, got in record[it["id"]].items():
                    it["files"][n]["sha256"] = got
            else:
                it["sha256"] = record[it["id"]]
        with open(config.MANIFEST, "w") as f:
            json.dump(manifest, f, indent=2)
            f.write("\n")
        print(f"recorded sha256 for: {', '.join(record)}")
    sys.exit(1 if bad and not status_only else 0)


if __name__ == "__main__":
    main()
