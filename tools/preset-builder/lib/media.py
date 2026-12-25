"""Helpers for install media: indexes of floppy sets, archive extraction."""
import glob
import os
import subprocess


def list_image(path):
    """Lower-case file names (with folders) inside a FAT floppy/disk image or ISO, via 7-Zip."""
    out = subprocess.run(["7z", "l", "-ba", "-slt", path], capture_output=True, text=True).stdout
    names = []
    for line in out.splitlines():
        if line.startswith("Path = "):
            names.append(line[7:].replace("\\", "/").lower())
    return names


def floppy_index(folder, pattern="*.img"):
    """{file name: image path} for every file in a set of floppy images (first image wins)."""
    idx = {}
    for img in sorted(glob.glob(os.path.join(folder, pattern))):
        for n in list_image(img):
            idx.setdefault(n, img)
            idx.setdefault(os.path.basename(n), img)
    return idx


def product_keys():
    """{item id: key} from <root>/keys.json, or {} when there is none."""
    import json
    from lib import config
    try:
        return json.load(open(config.KEYS))
    except FileNotFoundError:
        return {}


def manifest_item(item_id):
    """The manifest.json entry with this id. An item whose install needs a product key
    ("key_source" says where it comes from) gets it as "key", from <root>/keys.json."""
    import json
    from lib import config
    for item in json.load(open(config.MANIFEST))["media"]:
        if item["id"] == item_id:
            if item.get("key_source"):
                key = product_keys().get(item_id)
                if not key:
                    raise KeyError(f"{item_id} needs its product key in {config.KEYS} "
                                   f'(as {{"{item_id}": "..."}}): {item["key_source"]}')
                item["key"] = item["product_key"] = key   # recipes use either name
            return item
    raise KeyError(f"no {item_id!r} in {config.MANIFEST}")
