# Preset wizard data

The VM Manager's **Wizard** (File ▸ Wizard…, the toolbar, or the machine list's context menu)
builds a new machine from one of these presets. The files here are compiled into the binary through
`presets.qrc`.

| File | What it is |
| --- | --- |
| `catalog.json` | Presets, eras, operating systems and the pinned ROM set. Generated: don't edit by hand. |
| `art/<id>.jpg` | One illustration per preset, 800 px wide. |
| `prompts.json` | How each illustration was made: prompt, reference photos, accuracy notes, retries. |
| `style-reference.jpg` | The style image every illustration was generated against. |

## catalog.json

It is exported by the preset builder (`catalog/export_wizard.py`), the same tool that builds the
pre-installed hard disk images. Each preset carries the `86box.cfg` that the builder uses for it,
with `@DISK@` where the hard disk file goes, so a machine made by the Wizard has the same hardware as
the builder's images.

```sh
python3 catalog/export_wizard.py path/to/86Box/src/qt/presets/catalog.json
```

Then regenerate `presets.qrc` when presets were added or removed: one `<file>` per art image, plus
`catalog.json`. `tests/qt/presetwizard_test.cpp` checks that every preset has its art, and that each
OS a preset offers passes the CPU, memory and machine rules.

## The library

Pre-installed images, install media and downloads live outside the source tree, in the preset
library. That's `$INFINITEPC_ROOT` if set, else the Wizard's "Preset library" setting, else
`<data dir>/86Box/library`:

```
images/hdd/<preset>/<os>/   86box.cfg, disk.img, nvr/   (a pre-installed master)
media/<os>/                 floppy and CD images to install from
downloads/<os>/             archives as downloaded
```

A master is never used in place. The Wizard copies it (sparse) into the new machine's folder, so the
library stays as it was built.

## ROMs

"Download ROMs…" fetches the ROM set pinned in `catalog.json` (`roms`: a commit archive of
github.com/86Box/roms with its SHA-256). It checks the hash and unpacks into `<data dir>/86Box/roms`,
which 86Box already searches.

## Operating systems

The Wizard never downloads an OS from WinWorld: its robots.txt disallows `/download/`. It opens the
WinWorld page in the browser, and the user imports the downloaded archive. Only archives' floppy
and CD images are extracted.
