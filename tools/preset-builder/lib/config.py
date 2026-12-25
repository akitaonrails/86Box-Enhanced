"""Where everything lives. Override any of these with environment variables.

  INFINITEPC_ROOT  the data root, which is also the Wizard's preset library
                   (default: $XDG_DATA_HOME/86Box/library, i.e. ~/.local/share/86Box/library)
  EMU86            the 86Box binary, built with -DAUTOMATION=ON (default: <root>/bin/86Box)
  ROMS86           the ROM set (default: <root>/roms)
  WORK86           scratch space for builds in progress; local disk is much faster than NFS
                   (default: ~/.cache/86box-builder)
"""
import os

BUILDER = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DATA_HOME = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
ROOT = os.path.abspath(os.environ.get("INFINITEPC_ROOT", os.path.join(DATA_HOME, "86Box", "library")))
# Product keys are never published: they live in the data root, next to the media they unlock.
KEYS = os.path.join(ROOT, "keys.json")
EXE = os.environ.get("EMU86", os.path.join(ROOT, "bin", "86Box"))
ROMS = os.environ.get("ROMS86", os.path.join(ROOT, "roms"))
WORK = os.environ.get("WORK86", os.path.join(os.path.expanduser("~"), ".cache", "86box-builder"))
MEDIA = os.path.join(ROOT, "media")
DOWNLOADS = os.path.join(ROOT, "downloads")
IMAGES = os.path.join(ROOT, "images", "hdd")
MANIFEST = os.path.join(BUILDER, "manifest.json")
