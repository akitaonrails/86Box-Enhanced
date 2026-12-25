# The preset library: downloads, pre-installed disks and where they live

The VM Manager's **Wizard** makes a new 86Box machine from a curated period PC (a *preset*) and an
operating system that suits it. With a *preset library* it starts the machine with that system
already installed, set up, and on the network.

This guide covers:

1. [Where 86Box keeps things](#1-where-86box-keeps-things) on Linux and Windows, and how to keep
   the library on a NAS.
2. [Using the Wizard](#2-using-the-wizard) with or without a library.
3. [Building the library](#3-building-the-library): one script downloads the install media, and
   another installs every OS unattended.
4. [Keeping it up to date](#4-keeping-it-up-to-date) when presets, recipes or pins change.
5. [Troubleshooting](#5-troubleshooting).

> **Personal use only.** Most of these operating systems are still copyrighted. This repository
> holds only scripts, art and metadata: no disk images, OS media, ROMs or product keys. Keep what
> you download and build on your own storage, and don't redistribute it.

## 1. Where 86Box keeps things

| What | Linux | Windows |
|---|---|---|
| Preset library | `~/.local/share/86Box/library` | `%LOCALAPPDATA%\86Box\library` |
| ROMs | `~/.local/share/86Box/roms` | `%LOCALAPPDATA%\86Box\roms` |
| Virtual machines | `~/.local/share/86Box/Virtual Machines` | `%USERPROFILE%\86Box VMs` |
| Global settings | `~/.config/86Box/` | `%LOCALAPPDATA%\86Box\` |

The library and the ROMs are Qt's generic data folder plus `86Box/` (`$XDG_DATA_HOME` on Linux).
86Box already searches that ROM folder, and the Wizard's **Download ROMs** installs the ROM set
there. The library holds tens of gigabytes, so on Windows it lives in Local, not Roaming, AppData.

In **portable mode** (an `86box_global.cfg` next to the executable), everything sits next to the
executable instead: `library\`, `roms\` and `Virtual Machines\`.

`$INFINITEPC_ROOT` and the **Preset library** field on the Wizard's OS page point the Wizard at
another library. Use them to try one out; for everyday use, keep the standard folder.

### The library's layout

```
library/
  images/hdd/<preset>/<os>/   a pre-installed master: 86box.cfg, disk.img, nvr/, build.json, shots/
  images/hdd/STATUS.md        what the builder built, and what failed
  media/<os>/                 floppy and CD images, unpacked from downloads/
  downloads/<os>/             files as downloaded
  roms/                       the pinned 86Box ROM set (link ~/.local/share/86Box/roms here)
  roms-extra/                 ROMs no public set carries, added by hand
  bin/86Box                   the emulator the builder drives
  keys.json                   product keys for the installs that need one
```

The Wizard only reads the library. A machine made with a pre-installed system gets its own sparse
copy of the master, so masters can be read-only and shared by several computers.

### Keeping the library on a NAS or another disk

Make the standard folder a link to the real one. 86Box, the Wizard and the builder then see only
the standard path, and no setting names the share.

**Linux**

```sh
mkdir -p ~/.local/share/86Box
ln -s /mnt/nas/86box-library ~/.local/share/86Box/library
ln -s /mnt/nas/86box-library/roms ~/.local/share/86Box/roms   # move an old roms folder aside first
```

**Windows** (Command Prompt). Symbolic links to a network share need Developer Mode or an
administrator prompt. A junction to a local disk needs neither.

```bat
mklink /D "%LOCALAPPDATA%\86Box\library" "\\nas\share\86box-library"
mklink /D "%LOCALAPPDATA%\86Box\roms"    "\\nas\share\86box-library\roms"

rem or, for a folder on another local disk:
mklink /J "%LOCALAPPDATA%\86Box\library" "D:\86box-library"
```

Before linking the ROM folder, move the old one aside. Then put any ROMs you added by hand (the
Roland MT-32 and CM-32L ones, under `sound/`) in the library's `roms-extra/`. If the share isn't
mounted, the Wizard says so and offers no pre-installed systems until it is.

**Copying instead of linking.** Masters are sparse: 208 of them use about 45 GB on disk, but their
files add up to over 300 GB. Copy them with a tool that keeps holes, such as `cp -a --sparse=always`
or `rsync -aS`. A plain copy to NTFS or over SMB writes every byte.
On Windows, the disk the Wizard copies into a new machine also takes its full size (up to about 4 GB
for the late-90s presets), as NTFS keeps holes only in files marked sparse.

## 2. Using the Wizard

![The VM Manager with the Wizard button](images/wizard/vm-manager.png)

Open it from the VM Manager's toolbar (**Wizard**) or **File ▸ Wizard…**.

**Before you start.** When the library folder is missing or empty, or ROMs are missing, the first
page says what's missing and how to fix it. It has buttons to open this guide, choose a library
folder, download the ROMs, and check again.

![The "Before you start" card](images/wizard/wizard-setup-card.png)

**1. Choose a computer.** The 67 presets are grouped in seven eras, from the 1981 IBM PC to
early-2000s machines, each a real or typical PC of its time. The card shows its motherboard, processor, memory, cards and drives.
**ROMs: installed** means 86Box has its BIOS. Otherwise **Download ROMs…** fetches the pinned ROM
set and checks its SHA-256.

![Choosing an era](images/wizard/wizard-eras.png)
![A preset's card](images/wizard/wizard-computer.png)

**2. Choose an operating system.** Only the systems that suit the computer can be picked. A greyed
system's tooltip says why it's ruled out: the processor, the memory, or drives that can't read its
install disks. *Pre-installed* marks a system with a master in the library.

![The OS page](images/wizard/wizard-os.png)
![Why a system can't be picked](images/wizard/wizard-why-not.png)

- **Use a copy of the pre-installed hard disk** boots straight to a set-up system: drivers, mouse,
  sound, and a network on 86Box's built-in NAT (the guest gets an address by DHCP and needs no
  setup on the host).
- **Install it myself from its disks** makes a blank hard disk and puts the install floppies or CD
  in the drives, boot disk first. The media come from the library's
  `media/`. Without them the page links to where the system can be found and lets you import a
  downloaded archive. The Wizard never downloads from WinWorld itself.

![Install media for OS/2 1.30 on a PS/2 Model 50](images/wizard/wizard-install-media.png)

**3. Name it.** The machine goes into the VM Manager's folder under that name.

![Naming the machine](images/wizard/wizard-name.png)
![Windows 98 SE, booted from a copy of its master](images/wizard/vm-win98.png)

A machine the Wizard makes is an ordinary 86Box machine: change anything in its settings
afterwards.

## 3. Building the library

The builder is in [`tools/preset-builder`](../tools/preset-builder). It runs on Linux only, but the
library it makes works on any platform. Its [README](../tools/preset-builder/README.md) is the
reference for how builds and recipes work; this section is the walk-through.

### What you need

- Linux with Python 3.10 or later (standard library only).
- `7z` (p7zip), `xorriso`, `tar`, GNU `cp`, `tesseract` and ImageMagick (`magick`).
- What 86Box needs to build (see the [build guide](https://86box.readthedocs.io/en/latest/dev/buildguide.html)),
  plus `libarchive`.
- About 20 GB for downloads and media, and 45 GB or more for the masters.
- `~/.cache` on a local disk. Builds run there (`$WORK86` changes it) and copy each finished
  master to the library.

All commands run from the repository's root. Set up the folder first (a link, as in section 1, or
a plain folder):

```sh
mkdir -p ~/.local/share/86Box/library
```

### Step 1: the emulator

```sh
tools/preset-builder/tools/build-86box.sh
```

This builds the commit pinned in `tools/preset-builder/manifest.json` (`emulator`) with the
automation socket enabled (`-DAUTOMATION=ON`). It installs the result as `library/bin/86Box`, with
`bin/86Box.commit` next to it. Every build drives this binary, so a master is always made by the
same emulator.

### Step 2: ROMs and install media

```sh
tools/preset-builder/tools/fetch.py all       # everything: ROMs, OS media, drivers, tools
tools/preset-builder/tools/fetch.py status    # what's there and what's missing
tools/preset-builder/tools/fetch.py win98se   # one item
```

`manifest.json` lists every file, pinned so that a changed upload stops the build instead of
slipping into it:

- **ROMs**: a pinned commit of github.com/86Box/roms, checked by SHA-256. Then `roms-extra/` is
  copied in, without overwriting any file of the set.
- **Official files** (FreeDOS, OpenGEM, CuteMouse, the Crynwr and Intel packet drivers, mTCP,
  FreeBSD) are pinned by SHA-256.
- **Internet Archive items** (the DOS, Windows and OS/2 disks, BeOS, Red Hat, display drivers) are
  pinned by the md5 archive.org lists and by the SHA-256 recorded when the copy was first checked.
  Interrupted downloads resume.

Nothing is ever downloaded from WinWorld: its robots.txt forbids it. The catalog only links to it.

**Product keys.** Windows 95 OSR2, Windows Me and Windows XP install with a product key. The keys
aren't in the repository. Each of those items' `key_source` says where its key is published. Copy
the keys into `library/keys.json`:

```json
{ "win95": "...", "winme": "...", "winxp": "..." }
```

A build that needs a missing key stops and says which key it needs.

### Step 3: the masters

```sh
tools/preset-builder/tools/build-all.py --list          # what would be built, and why
tools/preset-builder/tools/build-all.py --jobs 4        # everything
tools/preset-builder/tools/build-all.py win98se win95   # only these systems
tools/preset-builder/build.py doom-486dx2-66 freedos    # one preset and system
```

Each build makes a VM from the preset and boots it under the automation socket. Then it:

1. sets up the blank BIOS;
2. runs the OS's recipe, answering prompts and swapping disks;
3. installs drivers and sets up the network;
4. reboots;
5. checks that the system comes up and, where it has a network, that it can ping the NAT gateway.

Only a build that passes every check is copied to `images/hdd/<preset>/<os>/` and made read-only,
with screenshots of each stage. Builds run headless and faster than real time. A DOS build takes minutes;
Windows 2000 and XP take an hour or more. `--jobs` runs several at once, each in its own 86Box.

`build-all.py` skips masters that are up to date. It records each build's *recipe hash*: the
recipe, the recipe it's layered on (Windows 3.x on DOS), the guest-setup modules they use, and the
preset's definition. Change any of those, and only the affected masters are rebuilt. A failed
build is retried once and doesn't stop the run. `images/hdd/STATUS.md` lists every pair as *ok*,
*failed* (with the reason), *to do* (no recipe yet) or *legacy* (built before hashes were recorded).

A failed build keeps its work folder in `~/.cache/86box-builder/<preset>--<os>/`. It holds
`build.log`, `86box.log` and a screenshot of where it stopped.

**What's covered.** Every DOS from PC DOS 2.00 to MS-DOS 6.22 and FreeDOS, GEM, Windows 1.01 to
3.11, Windows 95, 98 SE, Me, NT 3.51, 2000 and XP, OS/2 Warp 3 and 4, BeOS 5 and Red Hat Linux 6.2:
208 masters over 67 presets. Each of the other systems in the catalog (NT 4.0, OS/2 1.x, 2.1 and
4.52, Xenix, NeXTSTEP, Solaris, FreeBSD) can still be installed from its disks with the Wizard.

### Using a master without the Wizard

```sh
tools/preset-builder/tools/newvm.py doom-486dx2-66 freedos ~/vms/doom-pc
86Box -P ~/vms/doom-pc
```

Never run a master in place: copy it, as the Wizard and `newvm.py` do.

## 4. Keeping it up to date

| When this changes | Do this |
|---|---|
| A recipe or `lib/` guest-setup module | `build-all.py --list`, then `build-all.py`: only the affected masters rebuild |
| The emulator pin (`manifest.json` `emulator`) | `build-86box.sh`, then `build-all.py --force` for the systems you want rebuilt with it |
| The ROM pin (`manifest.json` `roms`) | `fetch.py roms`; then `catalog/export_wizard.py`, so the Wizard downloads the same set |
| `catalog/presets.py` or `catalog/systems.py` | `catalog/check_catalog.py presets.py` and `catalog/compat.py` (in `catalog/`), then `catalog/export_wizard.py` |
| A preset's BIOS setup | `tools/bios_nvr.py <preset>`, then `bios_nvr.py --export src/qt/presets` |
| New downloads | after checking them, `fetch.py status --record` pins their SHA-256 |

`catalog/export_wizard.py` writes `src/qt/presets/catalog.json`, the catalog compiled into the
Wizard. A preset's art and its `nvr/` files go in `src/qt/presets/` too. Rebuild 86Box and run
`presetwizard_tests` after any of these. The test checks that every preset has its art, and that
every system a preset offers passes its processor, memory and drive rules.

## 5. Troubleshooting

**A new machine boots to ROM BASIC or "No boot device".** The Wizard didn't find the library, so
the machine got a blank disk. Check that the library's `images/hdd/` lists the presets (on a NAS,
that the share is mounted). Then make the machine again: its OS page should say *pre-installed*.

**"ROMs missing" on the first page.** Click **Download ROMs**. If the ROM folder is a link, check
that its target exists.

**"Install it myself" is greyed.** The library has no install media for that system. Run
`fetch.py <os>`, or import a downloaded archive from the OS page.

**Windows XP asks for activation.** Its masters are installed from the 2001 retail CD, which
expects activation within 30 days of the install. The other Windows versions have no activation.

**A build fails.** Read the reason in `STATUS.md` and the last lines of `build.log` in the kept
work folder, and look at the screenshot there. `build.py <preset> <os> --keep --hold-on-error`
leaves the emulator running where it stopped. `tools/ctl.py <work folder> screen` then reads its
screen, and `type`, `key` and `shot` drive it by hand.
