# 86Box pre-installed OS image builder

This builds ready-to-boot 86Box virtual machines: a catalog preset (a period PC) with an operating
system already installed and set up on its hard disk. Installs run headless and unattended, much
faster than real time, under the automation socket of 86Box-Enhanced. The Wizard copies these
disks ("masters") into each new machine.

The step-by-step guide for users is [docs/preset-library.md](../../docs/preset-library.md): folders,
downloads, building every master, and pointing 86Box at the result. This README is the reference for
the builder itself: how a build works and how to write recipes.

> **Personal use only.** Most of the operating systems are copyrighted, and so are the disks built
> from them. This folder holds only scripts: no disk images, OS media, ROMs or product keys. Keep
> the media, the keys and the images you build on your own storage; don't publish them or commit
> them to any repository.

## Layout

The builder's data root is the Wizard's preset library: `$INFINITEPC_ROOT` if set, else
`~/.local/share/86Box/library` (`$XDG_DATA_HOME/86Box/library`). To keep it on a NAS or another
disk, make that folder a symlink, so 86Box and the builder both see only the standard path:

```sh
ln -s /path/to/library ~/.local/share/86Box/library
ln -s /path/to/library/roms ~/.local/share/86Box/roms   # move an old roms folder aside first
```

```
tools/preset-builder/    this folder, in the 86Box-Enhanced repository
  build.py               build one preset + OS
  manifest.json          every download, pinned by URL and hashes; the emulator commit
  catalog/               presets.py, systems.py and the 86Box inventory they're checked against
  lib/                   automation client, VM config writer, BIOS setup, guest setup helpers
  recipes/               one file per OS: how to install it
  tools/                 fetch.py, build-all.py, build-86box.sh, bios_nvr.py, newvm.py, ctl.py, hl.py

<root>/                  the data root (preset library)
  bin/86Box              the emulator the builder drives (tools/build-86box.sh)
  roms/                  the 86Box ROM set (tools/fetch.py roms)
  roms-extra/            ROMs no public set carries, added by hand (copied into roms/)
  downloads/<id>/        downloaded files, as fetched or saved by hand
  media/<id>/            the same, unpacked: floppy images, ISOs
  images/hdd/<preset>/<os>/   finished, read-only masters
  images/hdd/STATUS.md   what tools/build-all.py built, and what failed
  keys.json              product keys, {"<id>": "<key>"}: never in the repository
```

Builds in progress go to `~/.cache/86box-builder` (`WORK86`): a local disk is much faster than NFS.

ROMs that no public set carries (the Roland MT-32 and CM-32L ones, which presets with
`midi="mt32"` use) go in `<root>/roms-extra/`, laid out like `roms/` (`sound/mt32/MT32_PCM.ROM`,
...). `tools/fetch.py roms` replaces `roms/` with the pinned set and then copies `roms-extra/` in
(the manifest's `overlay`), never over a file of the set, so they survive a new pin.

The Wizard copies a master into each new machine and never writes to the library, so the masters
stay read-only.

## Setting up from scratch

You need Linux, Python 3.10 or later (standard library only), `7z` (p7zip), `xorriso` (the
display-driver CD images of the Windows 9x builds), `tar`, GNU `cp`,
`tesseract` and ImageMagick (`magick`), to read BIOSes that draw their text in graphics modes, and everything 86Box itself
needs to build. Commands below run from the repository's root.

1. **The emulator.**

   ```sh
   tools/preset-builder/tools/build-86box.sh
   ```

   This builds the commit pinned in `manifest.json` ("emulator") of this checkout with
   `-DAUTOMATION=ON` in a temporary git worktree, and installs `<root>/bin/86Box` with
   `bin/86Box.commit` next to it.

2. **ROMs and media.**

   ```sh
   tools/preset-builder/tools/fetch.py all       # downloads, checks hashes, unpacks into media/<id>/
   tools/preset-builder/tools/fetch.py status    # what's there, what's missing
   tools/preset-builder/tools/fetch.py win95     # just one item (ids are the OS ids of catalog/systems.py)
   ```

   The ROMs are a pinned commit of github.com/86Box/roms. The v6.0 release lacks ROMs this 86Box
   needs, such as the ABIT BP6, the FIC 486-VC-V and the AGP Voodoo cards.

   Each item in `manifest.json` has a kind:

   - `official`: one file from its publisher (FreeDOS, OpenGEM, FreeBSD), pinned by sha256.
   - `archive`: one or more files from the Internet Archive, downloaded through
     `https://archive.org/download/<item>/<file>`. Each file is pinned twice: by the md5
     archive.org lists for it (`https://archive.org/metadata/<item>`) and by the sha256 recorded
     the first time a copy was checked. A file that matches neither is refused, so an item someone
     re-uploads or changes on archive.org stops the build instead of slipping in. An interrupted
     download resumes. `extract` says how a file is unpacked (`copy`, `7z` for zip, 7z and rar, or `sfx-zip` for a
     self-extracting .exe that holds a zip);
     `as` renames it; `keep` lists globs of the unpacked files to keep (packages that hold
     the same disk in five image formats keep the raw one); `rename` maps unpacked paths to new ones, so the boot disk sorts first; `page` is the WinWorld page of the same release, for reference.
   - `manual`: saved by hand from its `page` into `downloads/<id>/`. WinWorld's robots.txt
     forbids automated downloads, so nothing is ever fetched from WinWorld, only linked.

   An item with `key_source` needs a product key to install (Windows 95 OSR2, ME and XP). Keys
   aren't in the manifest: copy each from where `key_source` says into `<root>/keys.json`, as
   `{"win95": "...", "winme": "...", "winxp": "..."}`. A build that needs a missing key stops and
   says which one.

   To pin the sha256 of new downloads, run `fetch.py status --record` once they are verified.

   **Choosing a new archive item.** Prefer an English, unmodified retail or OEM release, as disk
   images or an ISO, over pre-installed VM disks, "lite" or patched builds. List an item's files
   and their md5 with `curl -s https://archive.org/metadata/<item> | jq '.files[]|{name,md5,size}'`,
   add the entry, then fetch it and look inside before pinning it.

## Building

```sh
tools/preset-builder/build.py doom-486dx2-66 freedos
```

Each build does these steps:

1. Make a VM from the preset: write `86box.cfg` and a blank disk of the recipe's size.
2. Boot it held under the automation socket.
3. Set up the blank CMOS: hard disk detection, A: before C:, NumLock off. See `lib/bios.py`.
4. Run the recipe: answer prompts, swap disks, load drivers.
5. Reboot from the hard disk and check that the OS comes up.
6. Copy the result to `images/hdd/<preset>/<os>/` and make it read-only. The result is the disk,
   `nvr/` with the saved CMOS, `86box.cfg`, `build.json`, `build.log` and `shots/` (screenshots of
   each stage).

A failed build keeps its work folder (`--keep` always keeps it) with `build.log`, `stdout.log`,
`86box.log` and a screenshot of where it stopped.

**Using an image.** Never run a master in place. Copy it into a new VM:

```sh
tools/preset-builder/tools/newvm.py doom-486dx2-66 freedos ~/vms/doom-pc
86Box -R <root>/roms -P ~/vms/doom-pc
```

The Wizard makes the same copy when you create a PC from a preset and pick an OS that has a master.

## Process for a new OS (or a new BIOS family)

1. **By hand, once.** Pick a reference preset that should certainly work. Go through the install
   with `tools/ctl.py` (see below), taking screenshots and noting every prompt and answer.
2. **Write the notes.** Save `recipes/notes/<os>.md` with the prompts, answers, pitfalls and timings.
   This is what someone maintaining the recipe reads first when it breaks.
3. **Script it.** Write `recipes/<os>.py` from the notes. Build the reference preset with
   `build.py` until it passes on its own.
4. **Roll it out.** Run `tools/batch.py <os>` to build every preset that lists the OS. A failure on
   another preset is usually a BIOS the builder doesn't know yet, not the OS. Treat that BIOS the same
   way: once by hand, notes in `lib/notes/bios-<family>.md`, then a script in `lib/bios.py`.

## Adding a recipe

A recipe is `recipes/<os id>.py`, with `-` in the id written as `_`. It defines:

- `DISK_MB`: the disk size.
- `MEDIA`: its `media/` folder, which is a manifest id.
- `BIOS` (optional): settings for `lib/bios.py`.
- `install(e, ctx)` and `verify(e, ctx)`.
- `BASE` (optional): another OS id. The build starts from a copy of that OS's master for the same
  preset (disk, CMOS and geometry) instead of a blank disk, and skips the BIOS setup. GEM is built
  this way on top of FreeDOS. Build the base first.
- `transfer(preset, folder)` (optional): fill `folder` with files for the guest. The builder makes
  it into a FAT16 hard disk image (`lib/fatdisk.py`, `TRANSFER_MB`, default 32) and attaches it as
  the second disk on the first IDE channel, so DOS sees it as D:. The recipe copies from it with
  the guest's own tools, and the disk is left out of the master's `86box.cfg`. Names must already
  be DOS 8.3 names. Use it when the files don't fit on a floppy the machine can read.
- `vm_shape(preset)` (optional): per-preset changes. `disk_mb`, `fdd_types`, `install_on` (a
  donor, below) and `overrides` (`{section: {key: value}}` merged into `86box.cfg`, kept in the
  master: GEM adds a serial mouse this way).

`e` is a `lib.emu.Emu`, with these main calls:

| Call | What it does |
|---|---|
| `e.fdd(0, path)`, `e.cd(0, path)` | Mount media. A folder or archive is mounted as a virtual disk, which is how drivers and answer files get into the guest. |
| `e.dialog(rules, timeout_ms)` | Answer prompts. Each rule is a regex against the cursor line, plus an action. |
| `e.wait_text`, `e.wait_any` | Wait for text on the screen. |
| `e.type`, `e.line`, `e.press` | Type text, type a line, press keys. |
| `e.shot(label)` | Take a screenshot. |

Prefer each OS's own unattended mode to replaying keystrokes:

| OS | Unattended mode |
|---|---|
| Windows 3.1 | `SETUP /H:` |
| Windows 9x | `MSBATCH.INF` |
| NT / 2000 / XP | `winnt.sif` |
| OS/2 | CID response files |
| Red Hat Linux | kickstart |

Answer files go in `answers/`.

To work out a new installer by hand, run it step by step:

```sh
tools/ctl.py VMDIR start                     # VMDIR holds an 86box.cfg (see lib/machine.py)
tools/ctl.py VMDIR "fdd 0 /path/boot.img ; step 20000 ; screen"
tools/ctl.py VMDIR "key del ; step 3000 ; screen"
tools/hl.py VMDIR                            # which text is highlighted (menus)
tools/ctl.py VMDIR quit
```

**Keys.** `up`, `down`, `pgup` and so on are keypad scancodes, without the E0 prefix: Award 4.5x
ignores the grey E0 keys, which is why the BIOS step turns NumLock off. `gup`, `gdown`, `gleft`,
`gright`, `gpgup` and `gpgdn` are the grey E0 keys, which AMI's 1989–92 setups need.

When a build fails, `build.py PRESET OS --hold-on-error` leaves the emulator running. Attach to it
with `tools/ctl.py ~/.cache/86box-builder/PRESET--OS screen`. While a build runs, its current screen
is in `live.txt` in that folder, because the socket takes only one client.

### Things the builder does that aren't obvious

- **Floppy drives come from the preset's storage text** (`machine.period_fdds`). "5.25\" 1.2 MB +
  3.5\" 1.44 MB floppies" becomes A: 1.2 MB, B: 1.44 MB. When only one drive is listed, B: gets the
  other common size of its time, so both kinds of install disk can be read. A preset with no room
  for a second drive sets `fdd=[..., ""]` (PCjr, Toshiba T3100e). The Wizard uses the same list to
  decide which install media a machine can read.
- **The Amstrads are built with the RTC on emulated time** (`time_sync = disabled`,
  `cmos.RTC_EMULATED`). Masters ship with `local`. Builds run about 15× faster than real time, so a
  host-synced RTC looks stopped to a BIOS that times it against a delay loop: the Amstrad
  PC1512/PC1640 report "Faulty real time clock". Not every machine can use emulated time: a new nvr
  then starts at 1980-01-01, and Intel's 1995 BIOS stops at every boot with "CMOS Time & Date Not
  Set".
- **Donor installs.** A recipe can install on a faster machine (`install_on` in `vm_shape`), then
  move the disk to the preset and boot it there. FreeDOS does this for every pre-386 preset: a fast
  486 installs, and a patched copy of the boot floppy tells the installer to pick the target's
  CPU class (8086/186/286), kernel and config files. A 4.77 MHz install would take hours of
  emulated time, and the IBM PC/XT BIOS can't read the 720K install disks.
- **Verify what the user will rely on**, not only that a prompt appears. FreeDOS's `verify` types
  `SET` and waits for `DIRCMD`, which only the end of FDAUTO.BAT sets: FreeDOS 1.4's 8086 startup
  files skipped their second half on every boot, and a bare `C:\>` hid that. GEM's waits for 15 s
  of steady graphics, then checks that the pointer moves.
- **XT-class VMs** get no CD-ROM (an ATAPI drive behind the single-channel XT-IDE makes the IBM XT
  fail POST with "601") and no floppy turbo (the XT BIOS diskette test fails with it). XT presets
  use `xtide_rev2`: with this ROM set, `xtide` (rev 1) finds no drives.
- **Every VM gets a mouse.** 86Box's default is none. `write_vm` puts a PS/2 mouse on boards with
  the port (`PS2ports` in `machines.csv`; their BIOSes report "8602 PS/2 Mouse error" without
  one) and a Microsoft serial mouse on COM1 elsewhere. A preset can set `mouse=`.
- **No-setup machines.** The IBM AT, PC/XT 286, Compaq Deskpro 386 and Portable II/III have no
  setup program in ROM. `lib/cmos.py` writes their CMOS directly. On an IBM AT with an `ibmat`
  memory card, the card's size includes the RAM it adds below 640 KB.

## Pre-set CMOS for the Wizard

A PC the Wizard makes without a pre-installed disk starts with a blank CMOS, and most BIOSes stop
the first boot for setup ("CMOS checksum error - Press F1", "161 Bad CMOS Battery", ABIT's "CPU is
unworkable"). `tools/bios_nvr.py` runs each preset's BIOS setup once, the same `lib/bios.py` the
builds use, and keeps the saved CMOS for the Wizard to copy:

```sh
tools/preset-builder/tools/bios_nvr.py -j 10                           # every preset, every disk size
tools/preset-builder/tools/bios_nvr.py celeron-300a                    # one preset
tools/preset-builder/tools/bios_nvr.py --prep celeron-300a 504 /tmp/vm # just the VM, to work on by hand
tools/preset-builder/tools/bios_nvr.py --export /path/to/86Box-Enhanced/src/qt/presets
```

- **One per disk size.** Older BIOSes keep the drive geometry in CMOS, so each preset gets one per
  size the Wizard can give it: the preset's own, and the smaller ones its OSes' limits make
  (DOS 3.3's 504 MB, 2 GB for FAT16). The sizes come from the exported Wizard catalog
  (`diskMbFor` over the preset's OS list).
- **Flash.** Intel, Phoenix and later AMI boards keep part of their settings (ESCD, DMI) in the
  flash chip, which 86Box saves as `<machine>.bin` along with the whole BIOS. Without it a set-up
  CMOS still stops at "Invalid System Configuration Data" or "NVRAM Checksum Error". The tool
  keeps the flash as the warm-up run left it, compares, and cuts the saved file down to the
  settings: the two data blocks of an Intel boot-block chip (8 or 16 KB), or for other chips the
  leading 64 KB blocks the ROM leaves blank (the SE440BX-2's first 128 KB). 86Box loads such a
  file into those blocks and takes the rest from the ROM (branch `intel-flash-data-blocks` of the
  fork). A flash whose settings sit among the BIOS code isn't kept. No copy of a BIOS is shipped.
- **What passes.** After setup, the BIOS's own reboot and one settling launch (F1 past a
  "Plug & Play Configuration Error" while the BIOS rebuilds its PnP data). Then two launches of
  a new 86Box from the saved files, as the Wizard's user starts it, must each get as far as
  looking for something to boot ("Insert bootable media", "Operating system not found", IBM's
  diskette picture...). The disk is blank, so that's as far as a good CMOS can take it. A warm
  reboot within one 86Box process isn't checked: the FIC VA-502 with a ViRGE hangs on one,
  which a user never sees.
- **The probe floppy.** A BIOS also gives up like that with its diskette and disk controllers
  switched off (Dell's setup on a blank CMOS). So a last launch boots `lib/probe.asm`, a boot
  sector that prints `86PROBE HD OK` when INT 13h has a hard disk 80h, from the preset's A:
  drive. It must boot, and must see the disk on any machine with a disk controller (the PCjr
  has none). It found the Dell's controllers off and the SCSI presets' card BIOSes disabled
  (86Box leaves the AHA-2940's and AHA-1542CF's off; `lib/machine.py` `SCSI_BIOS_OFF` turns
  them on).
- **Output.** `images/bios/<preset>/<MB>/`: the `*.nvr` files and the cut `*.bin`, with
  screenshots.
- **Export** copies them to `src/qt/presets/nvr/<preset>/<MB>/` in the 86Box repo and rewrites
  `presets.qrc`. The Wizard copies the folder for the new PC's disk size into its `nvr/`.
- Some boards never start without a CMOS file: the ABIT BX6 with a Voodoo3 shows no picture on a
  first boot, however long it runs. `build.prepare_nvr` gives every new VM a short first run so
  86Box writes one.

## The catalog

`catalog/presets.py` and `catalog/systems.py` are the source the Wizard's catalog is generated
from (`catalog/export.py` writes `catalog.json` and `catalog.md`). Check them after any edit:

```sh
cd tools/preset-builder/catalog && python3 check_catalog.py presets.py && python3 compat.py
```

`check_catalog.py` confirms that every machine, CPU, RAM size and card exists in 86Box. `compat.py`
confirms that every OS listed for a preset fits its CPU, RAM and known-bad combinations.

`machines.csv`, `devices.json` and `cpus.json` are a snapshot of 86Box's tables at the pinned
commit. When the pinned commit moves, regenerate them and run both checks again. **TODO:** the
snapshot was extracted by reading the source, and there's no script for that yet. Until there is,
treat it as data to re-verify.

## Artwork

The preset illustrations are committed to the 86Box-Enhanced repo with the Wizard, so they don't
need to be regenerated. Their prompts, reference photos and the model used are recorded next to them
(`art/prompts.json`), so any one image can be redone the same way.

## Status

`tools/build-all.py OS...` builds every preset × OS pair that is missing or whose recipe changed
(`--jobs N` runs N at once; bases before the Windows 3.x layered on them) and writes
`images/hdd/STATUS.md` with each pair's state. `--list` shows what it would build.

| OS | Recipe | Network in the master |
|---|---|---|
| FreeDOS 1.4 | `recipes/freedos.py` | packet driver + mTCP DHCP (FDCONFIG.SYS/FDAUTO.BAT) |
| PC DOS 2.00 | `recipes/pcdos_200.py` | none (mTCP and the packet drivers need DOS 3) |
| PC DOS 3.30, MS-DOS 3.30 | `recipes/pcdos_330.py`, `recipes/msdos_330.py` | packet driver + mTCP DHCP |
| MS-DOS 5.00, 6.22 | `recipes/msdos_500.py`, `recipes/msdos_622.py` | packet driver + mTCP DHCP |
| GEM Desktop | `recipes/gem.py` (on the FreeDOS master) | FreeDOS's, for DOS programs |
| Windows 1.01 | `recipes/win_101.py` (on the DOS master) | the DOS packet driver, for DOS programs |
| Windows 2.03 | `recipes/win_203.py` (on the DOS master) | the DOS packet driver, for DOS programs |
| Windows/386 2.11 | `recipes/win_386.py` (on MS-DOS 3.30) | the DOS packet driver, for DOS programs (needs the XT-IDE "ramvars" option, `machine.XTIDE_LOW_RAMVARS`) |
| Windows 3.0 | `recipes/win_30.py` (on the DOS master) | the DOS packet driver, for DOS programs |
| Windows 3.1 | `recipes/win_31.py` (on the DOS master) | the DOS packet driver, for DOS programs |
| Windows for Workgroups 3.11 | `recipes/win_311.py` (on MS-DOS 6.22) | WfW's NDIS driver + TCP/IP-32 3.11b, DHCP |
| Windows 95 OSR2 | `recipes/win95.py` | the card's own driver + TCP/IP, DHCP |
| Windows 98 SE | `recipes/win98se.py` | the card's own driver + TCP/IP, DHCP |
| Windows Me | `recipes/winme.py` | the card's own driver + TCP/IP, DHCP |
| Windows NT Workstation 3.51 | `recipes/winnt_351.py` | AMD PCnet PCI + TCP/IP, DHCP |
| Windows 2000 Professional | `recipes/win2000.py` | the card's own driver + TCP/IP, DHCP |
| Windows XP Professional | `recipes/winxp.py` | the card's own driver + TCP/IP, DHCP |
| OS/2 Warp 3 | `recipes/os2_warp3.py` | none: Warp 3 has only dial-up (the Internet Access Kit) |
| OS/2 Warp 4 | `recipes/os2_warp4.py` | MPTS with the PCnet driver + TCP/IP, DHCP |
| BeOS 5 PE (Max Edition 2.1) | `recipes/beos.py` | NE2000 PCI (the recipe gives the machine an `ne2kpci`), DHCP |
| Red Hat Linux 6.2 | `recipes/linux_90s.py` | eth0 by DHCP (kickstart); root password `86box` |

Every network runs on 86Box's SLIRP (NAT and DHCP, no host setup): the guest gets 10.0.2.15 and
each verify pings the gateway, 10.0.2.2, from inside the guest (mTCP's PING on DOS, PING.EXE on
Windows, its output read back by OCR). A master whose ping fails is not written.

### Notes per OS

- **DOS.** `lib/dosextras.py` adds CD-ROM (OAKCDROM + MSCDEX), mouse (CTMOUSE), the card's
  Crynwr packet driver and mTCP with DHCP at boot, and KEYB US where the machine's BIOS keyboard
  isn't US (`dosextras.KEYB_US`; 86Box sends the Olivetti M24's and Tandy 1000's own keyboard
  codes, so their BIOSes type US without it). XT-class presets install on a 486 donor with
  no NIC (its NE2000 would sit on the XT-IDE card's 300h); 8-bit ISA presets get an NE1000 at 320h,
  and the one 3C503 sits at IRQ 2 (86Box's default, 3, is COM2's).
  Nothing at power-on may print an error (`dosextras.BOOT_ERRORS`, which knows FreeDOS's
  "Bad command or filename" too). FreeDOS's welcome is written by VECHO /G straight into video
  memory: on Hercules and MDA cards it lands at the wrong place, so there the recipe replaces it
  with a plain ECHO (`dosextras.plain_welcome`), and an `ECHO.` after the builder's lines keeps
  the prompt from overwriting a welcome on the bottom row.
  After MS-DOS Setup's "restart your computer" the builder power-cycles (several boards hang on a
  warm boot) and takes A: on the XT-IDE boot bar.
- **Windows 3.x** installs over the preset's DOS master with Setup's batch mode (`/H:`, a system
  settings file from `win3setup.shh`). WfW needs an ISA NE2000 or 3C503: on PCI boards its VM gets
  an NE2000 instead of the PCnet, and the base's packet driver is taken out of AUTOEXEC.BAT
  (from an F5 clean boot) before its first start. Where Windows' own restart after TCP/IP-32
  doesn't reset the board, it asks for Ctrl+Alt+Del, and the builder presses it.
- **Windows 9x network card.** PCI boards keep the PCnet-PCI II. ISA-only boards get a 3Com
  3C509B in Plug and Play mode (`win9xsetup.vm_shape`): Windows 95 Setup doesn't detect a plain
  NE2000 and installs no network at all.
- **Windows 9x display drivers** (`lib/win9xdrivers.py`). Where Windows has no driver for the
  preset's card (3dfx Voodoo3, Matrox Millennium on 95 and Millennium II, S3 Savage4, S3 ViRGE/DX
  on 95, Cyrix MediaGX, SiS 6306), the vendor's last Windows 9x driver (manifest `drv-*`) goes
  into Setup's folder: only the files its INF names, from a generated CD image, never one of
  Setup's own. MSBATCH.INF's `DevicePath=1` makes Setup search that folder, so its own Plug and
  Play pass installs the driver with no wizard, and BUILDER.REG starts the desktop at 800x600
  in 16 bits. After the build the master's registry (SYSTEM.DAT, read with 7z) must not name
  Standard VGA. To add a card: its 86Box device (or `<onboard device>@<chipset>`), the OSes, the
  manifest item and the INF's path in `DRIVERS`; check that the INF lists the PCI ID the card
  reports in 86Box's `src/video/`. The Voodoo Banshee has none that can be fetched on its own, so
  no preset uses it.
- **Windows 9x** (`lib/win9xsetup.py`): the Windows 95 OSR2 startup disk (DOS 7.1, FAT32 FDISK,
  CD on R:), FDISK and FORMAT, the CD's setup folder copied to C:, then SETUP with an MSBATCH.INF
  (`msbatch()`: express, no EBD, TCP/IP with DHCP, computer PC86BOX in WORKGROUP, no printer).
  What the answer file can't do is done at the first desktop: BUILDER.REG (Windows Logon as the
  primary logon, so the blank password never asks again; no tips; Internet Connection Wizard
  marked done), Windows 98/Me's Welcome removed from the Run key with Windows Script Host.
  Things learned the hard way:
  - Windows 95 ignores `ProductKey`: the key goes into the Certificate of Authenticity page. A
    `ProductID=` with an OEM key makes Setup ignore the whole answer file. [Network] values are
    unquoted. When Setup's DOS phase doesn't see the PCI NIC it ignores [Network], and the first
    start asks for the computer name: `identify()` fills in the Network dialog then.
  - The CD goes into the drive only at the floppy's prompt: the IBM Aptiva's and Sony VAIO's
    BIOSes boot a CD first, and the Windows 98 CD's own menu then boots the empty disk.
  - Setup's warm restart hangs on some boards (FIC VA-502, Intel AL440LX): after 90 s on a nearly
    empty text screen the builder power-cycles. A graphical Setup screen unchanged for 10 min of
    emulated time is power-cycled too (at most three times), as Setup's own text advises.
  - The CD comes out once Setup runs from C:: left in, a BIOS that boots CDs first starts it at
    each restart, and the CD menu's "Boot from Hard Disk" leaves the El Torito floppy emulation
    hooked into INT 13h/40h, which crashes Windows 98's floppy driver (Compaq Presario 4500).
  - A board whose power-off 86Box turns into a reset: a change in the emulator's reset count
    after the shutdown command means Windows is down; the machine is turned off at once.
  - Shut down with `RUNDLL32 USER.EXE,ExitWindows`: Windows 98's Shut Down dialog lags behind the
    keyboard and defaults to Stand by. On ACPI boards Windows 98/Me power the machine off (86Box
    exits) and verify starts it again; on the VAIO PCV-90 it stays on "Windows is shutting down"
    after the disk is written, and is powered off after 60 s.
  - Keys: Windows 95's and Windows Me's are in `manifest.json` with their source; Windows 98 SE's
    is the first line of its item's CdKey.txt. The key in the windows-me-iso item's description is
    rejected by its CD.
- **Windows 1.01 to 3.0** (`lib/win2setup.py`, `lib/win3setup.py`). These Setups have no answer
  file: the recipes answer their text screens. Windows 2.x lists are walked with the grey arrows
  until the highlighted row (found by its colour) matches; Windows 1.01's take the entry's
  number. The 720 KB sets are copied to C:\WININST from the 3.5-inch drive first (a 5.25-inch A:
  can't read them); presets with only 5.25-inch drives get the 360 KB Windows 2.03 set
  (`win-203-525`), and Windows 1.01 reads its 360 KB disks from A: itself. Windows 3.0's Setup
  changes CONFIG.SYS and AUTOEXEC.BAT with no way to say no from the keyboard, so the recipe
  restores its .OLD copies afterwards. Windows 1.01 starts only from its own folder
  (`CD \WINDOWS` in AUTOEXEC.BAT). Windows/386 stops with "High memory area in use" on DOS=HIGH,
  so it sits on MS-DOS 3.30.
- **Windows 2000 and XP** (`lib/ntsetup.py`): from the same OSR2 startup disk, patched so its CD
  driver isn't named BANANA (a DOS device of that name makes Setup fail to copy I386\BANANA.AN_).
  FDISK, FORMAT, then `WINNT.EXE /s:R:\I386 /u:C:\WINNT.SIF` with SMARTDRV loaded for the hard disk only (`/X /U`: its CD cache corrupts files read through MSCDEX; without SMARTDRV XP's
  DOS copy takes hours). WINNT.SIF does everything else: full unattended, Administrator with a
  password `86box` (a blank one makes 2000 turn autologon off after one logon), autologon (no AutoLogonCount: that turns autologon off after the count),
  800x600x16, DHCP, WORKGROUP. At the first desktop the first-run windows and balloons are
  closed and BUILDER.REG turns off Automatic Updates (its balloon) and the tips. Keys: Windows
  2000's from its item's `Product Key.txt`; XP's from the manifest (the item's description). The
  XP CD is the RTM: activation is asked for after 30 days. On boards whose ACPI BIOS Setup stops on (STOP 0xA5;
  `ntsetup.NO_ACPI`, the Intel BL440ZX) the recipe presses F7 through the loader's "Press F6"
  prompt: the Standard PC HAL, powered off by APM. NT 4.0 has no recipe: its CD is an
  OEM one and the archive item carries no key.
- **Windows NT 3.51** (`recipes/winnt_351.py`): the same DOS start on a FAT16 C: (NT 3.51
  can't read FAT32), `LOCK C:` (DOS 7.1 refuses WINNT.EXE direct disk access otherwise), then
  `WINNT.EXE /B /U:C:\UNATTEND.TXT`; the CD asks for no key. The answer file (the CD's own
  older format) installs the PCnet driver (AMDPCI) with TCP/IP by DHCP; the driver's options
  box is the only question, answered OK. What it can't set is done at the first logon: the
  detected S3 driver gets 800x600, REGINI.EXE (from the CD's `DRVLIB\VIDEO\X86\ART35`) writes
  Winlogon's autologon values, Administrator gets the password `86box`, BOOT.INI's menu goes to
  0 s. The Welcome box keeps the last user name with the cursor in Password, so the recipe fills
  both by their Alt keys.
- **OS/2 Warp 3** (`recipes/os2_warp3.py`): the CD's own Installation diskette and Diskette 1
  (in its zip, fetched as `1-install.img` and `2-disk1.img`; archive.org's separate Warp 3
  diskettes are Warp Connect's and stop with "SYSINST2.EXE failed to return the target drive"
  on this CD). Answered from its screens: Advanced Installation only to accept the predefined
  partition (Easy refuses an empty disk), restart, Easy Installation, the detected hardware
  (VGA), no printer. The tutorial that opens at the first boot is closed with F3. Shut down from
  the keyboard: Window List > Desktop, `Ctrl+\` (nothing selected), `Shift+F10`, Shut down.
- **OS/2 Warp 4** (`recipes/os2_warp4.py`): the CD's three boot diskettes and the CD (High
  Sierra, which 7-Zip can't read; OS/2 can). `lib/os2setup.py` answers the text-mode part
  (shared with Warp 3); the graphical part goes from the keyboard: no printer, Connect
  directly to a LAN, no File and Print or NetWare client (each would log on at every boot),
  TCP/IP by DHCP, host name pc86box, the detected PCnet adapter. OCR reads the NetWare page in
  many ways ("Hovell Hetware", "Met'v/are"): its pattern takes all of them. On the 5SG100 board
  Setup's second stage ("updating the system configuration") never ends, whatever the cards,
  so that preset installs on pentium-pro-200's board and is verified on its own.
- **BeOS 5 PE Max Edition 2.1** (`recipes/beos.py`): the download is a container: the
  installer's BFS volume is mounted as the CD and the build boots BEOSP4.IMG from the small
  floppyP4.img inside it (`fetch.py` extracts it with `7z-lenient`: 7-Zip exits 2 on that ISO).
  BeOS needs a mouse: `lib/pointer.py` finds the cursor on the screen (its sprite, learnt from
  a move away from the corner) and steers it there through BeOS's acceleration;
  `lib/beosgui.py` reads words and menus with tesseract. Installer: QuickStrip off, the original GIF Translator instead of 1.3 (Tracker crashes with 1.3
  on a Pentium MMX, as the CD's Readme1st.txt warns), DriveSetup
  makes one active BeOS partition of the whole disk (an Intel map, bootable with no boot
  manager), Begin. Then, from a Terminal: the Network settings file (NE2000 PCI, DHCP, host
  pc86box), no fortune alert or MemoChip at startup. On CPUs without CMOV (the Pentium MMX
  presets) Max Edition's PNG and GFL translators and their libraries crash Tracker and the
  Deskbar: they are moved to `~/config/disabled-p5`, and those presets install on a BP6 donor
  with a Celeron (Tracker is needed to get that far) and are verified on their own machine.
  The first boot's Deskbar can crash while Max Edition's first-boot scripts run; the recipe
  dismisses it and resets once. `shutdown` in the Terminal powers the machine off.
- **Red Hat Linux 6.2** (`recipes/linux_90s.py`): the CD's boot floppy with `linux ks=floppy`
  and KS.CFG written onto that same floppy (`fatdisk.add_to_floppy`; a second floppy raced the
  installer): Networked Workstation, no X, LILO on the MBR with its prompt and timeout removed
  in %post (on the K6-2 its timeout never ran out), eth0 by DHCP. Log in as root with the
  password `86box`.
- **Masters are copied, never run.** A master's `86box.cfg` has no uuid (86Box would ask whether
  the VM was moved or copied), no install media in its drives and no media history; the Wizard
  drops those lines again when it copies one (`PresetLibrary::machineConfig`).

Open issues are kept in `images/hdd/STATUS.md` (failed pairs) and below.

BIOS families with a setup script (`lib/bios.py`, with notes in `lib/notes/`):

| Family | Machines seen | Notes |
|---|---|---|
| Award Modular 4.5x / 4.6x | ASUS VL/I-486SV2GX4, PVI-4SP3, FIC VA-502/503+, ABIT BX6/BP6 (CPU SOFT MENU) | `bios-award-451.md` |
| Award Medallion 6.0 / 6.00PG (menu bar) | ASUS CUV4X-LS, ME99 | `bios-award-451.md` |
| AMI 1989–94 text setup | DataExpert 286, ISA 486, AMI 495, Visionex Green-B | `bios-ami-1990.md` |
| AMIBIOS 8 (menu bar) | Virtual PC 2007 | generic menu setup |
| AMIBIOS Simple Setup 1.21 (2000) | VIA Apollo Pro 133 M790MR | `ami_simple_setup`: boot order floppy, IDE-0, CD-ROM (its default boots IDE-0 first) |
| PhoenixBIOS 4.04 (Main Menu of pages) | Compaq Presario 7100 (MiTAC PL4600C) | `phoenix1995_setup`: autotypes the IDE disk (the BIOS never does), Yes in the save dialog |
| Intel on AMI core (1995) | Endeavor | `bios-intel-1995.md` |
| Dell (Phoenix core) | OptiPlex GX1, Dimension XPS, 333SL | `bios-dell.md` |
| Phoenix SETUP Utility 1.00 (1990) | Packard Bell PB300 | `bios-phoenix-1990.md` |
| Quadtel Extended BIOS (1991) | Amstrad MegaPC | `bios-quadtel.md` |
| Tandy SETUP PROGRAM (1992) | Tandy 1000 RSX, Sensation II | `bios-tandy.md` |
| IBM PS/1 Configuration Utility | PS/1 2133 | `lib/bios.py` (`menu_setup`) |
| IBM PS/1 2121 (no ROM setup: CMOS with IBM's CRC) | PS/1 2121 | `ps1_2121_setup`, `bios-gap-machines.md` |
| Toshiba T3100e setup in ROM (Fn at POST) | T3100e | `t3100e_setup`, `bios-gap-machines.md` |
| Mindset configuration screen (graphics, OCR) | Mindset | `mindset_setup`, `bios-gap-machines.md` |
| Setups in graphics modes (OCR) | Intel AL440LX, SE440BX-2, HP Pavilion 8500, Sony PCV-90, Packard Bell Multimedia | `bios-graphics-setups.md` |
| DTK / Datatech 1990 | DTK 386SX | `bios-dtk-1990.md` |
| IBM PS/2 Micro Channel (no ROM setup: the Reference Diskette) | PS/2 Model 50, 70 486, 80 | `lib/bios_ps2.py`, `bios-ps2-mca.md` |
| No ROM setup (CMOS written directly) | IBM AT, Compaq Deskpro 386 | `lib/cmos.py` |
| XT class (no CMOS) | IBM PC/XT, clones, Tandy, Olivetti, Amstrad, PS/2 Model 30 | |

A BIOS with no script of its own goes to the generic menu setup (`menu_setup`): it finds the
setup key in the prompt (or tries DEL and F2 through a logo), recognises the setup, sets the
floppy types where it can read them and saves. When the banner names a family whose script then
doesn't fit (a Dell setup on an Intel board), the generic one is tried too.

Every preset's first boot is set up now (`tools/bios_nvr.py` passes them all). The last four
were:

| Preset | It stopped at | What fixed it |
|---|---|---|
| IBM PS/2 Model 30 | 1790 Fixed Disk Error | the XTA disk (it was on IDE), with a drive type from its table (615/4/17); the NE1000 at 340h, off the XTA's 320h-324h |
| IBM PS/1 2121 | 103 | an emulator fix (src/pit.c: a stale masked IRQ0 tick), then a CMOS with IBM's CRC (161/162/163) |
| Toshiba T3100e | "Error in CMOS. Bad check sum / Bad configuration" | its setup in ROM, Fn held through POST (an emulator fix: Fn is Right Alt), drive type 11 |
| Mindset | no readable screen | its configuration screen (graphics): Monitor, Alt-Reset |

Details in `lib/notes/bios-gap-machines.md`.

Disks of a fixed geometry: `machine.FIXED_GEOMETRY` gives the XTA interface (PS/2 Model 30) and
the T3100e their one 20 MB drive type, whatever the tier's size; the Wizard catalog carries it as
`disk_chs` and the Wizard keeps it.

