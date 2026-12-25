(We need help in developing this emulator! See https://github.com/86Box/86Box/issues/7386 for details. Any and all help is appreciated.)

86Box
=====

[![Build Status](https://ci.86box.net/job/86Box/badge/icon)](https://ci.86box.net/job/86Box/)
[![License](https://img.shields.io/github/license/86Box/86Box)](COPYING)
[![Latest release](https://img.shields.io/github/release/86Box/86Box.svg)](https://github.com/86Box/86Box/releases)
[![Downloads](https://img.shields.io/github/downloads/86Box/86Box/total.svg)](https://github.com/86Box/86Box/releases)
[![Translation status](https://weblate.86box.net/widget/86box/86box/language-badge.svg)](https://weblate.86box.net/engage/86box/)

**86Box** is a low level x86 emulator that runs older operating systems and software designed for IBM PC systems and compatibles from 1981 through fairly recent system designs based on the PCI bus.

86Box-Enhanced
--------------

This fork adds a **Wizard** to the VM Manager. It makes a new machine from one of 67 curated period
PCs, from the 1981 IBM PC to the Celeron and Pentium II desktops of 2000. It offers only the operating
systems that suit the machine, and it can start the machine with one already installed and set up.

<p>
<img src="docs/images/wizard/wizard-computer.png" width="49%" alt="Choosing a computer in the Wizard">
<img src="docs/images/wizard/wizard-os.png" width="49%" alt="Choosing an operating system">
</p>

- **Era presets.** Each preset is a real or typical PC of its time, with its motherboard, processor,
  memory, video, sound and drives already chosen. Each one has its own illustration.
- **Only what fits.** A system the machine can't run is greyed out, and its tooltip says why: the
  processor, the memory, or drives that can't read its disks.
- **ROMs in one click.** **Download ROMs** fetches the pinned 86Box ROM set and checks its SHA-256.
- **Pre-installed systems.** With a *preset library*, the new machine gets its own copy of a
  pre-installed disk. It boots straight to DOS, Windows 1.0 to XP, OS/2 Warp, BeOS or Red Hat Linux,
  with drivers and networking already set up. The originals are never modified.
- **Or install it yourself.** The Wizard puts the install floppies or CD in the drives, boot disk
  first. It links to where each system can be found and imports a downloaded archive.
- **A "Before you start" card** says what's missing (the library, the ROMs) and how to set it up.

<p>
<img src="docs/images/wizard/wizard-setup-card.png" width="49%" alt="The Before you start card">
<img src="docs/images/wizard/vm-win98.png" width="49%" alt="Windows 98 SE booted from a pre-installed disk">
</p>

The pre-installed disks are built on your own machine: the repository ships no OS images, media or
ROMs. [`tools/preset-builder`](tools/preset-builder) downloads every install disk from archive.org or
its publisher, each pinned by hash. Then it installs each system unattended under 86Box's automation
socket and checks that it boots and reaches the network.

- **[The preset library guide](docs/preset-library.md)**: where everything lives on Linux and Windows,
  keeping the library on a NAS, the Wizard step by step, and building the library from scratch.
- [`src/qt/presets/README.md`](src/qt/presets/README.md): the Wizard's data (catalog, art, CMOS files).
- [`tools/preset-builder/README.md`](tools/preset-builder/README.md): how builds and recipes work.
- [`packaging/README.md`](packaging/README.md): the AppImage, the Arch packages and the Windows zip.

**Downloads** are on the [releases page](https://github.com/akitaonrails/86Box-Enhanced/releases):
AppImages for x86_64 and arm64 and a portable Windows x64 zip. On Arch, install `86box-enhanced`
(the latest release) or `86box-enhanced-git` (master) from the AUR, for example
`yay -S 86box-enhanced`. Either installs next to Arch's `86box`: run it as `86box-enhanced`.

Features
--------

* Easy to use interface inspired by mainstream hypervisor software
* Low level emulation of 8086-based processors up to the Mendocino-era Celeron with focus on accuracy
* Great range of customizability of virtual machines
* Many available systems, such as the very first IBM PC 5150 from 1981, or the more obscure IBM PS/2 line of systems based on the Micro Channel Architecture
* Lots of supported peripherals including video adapters, sound cards, network adapters, hard disk controllers, and SCSI adapters
* MIDI output to Windows built-in MIDI support, FluidSynth, or emulated Roland synthesizers
* Supports running MS-DOS, older Windows versions, OS/2, many Linux distributions, or vintage systems such as BeOS or NEXTSTEP, and applications for these systems

Minimum system requirements and recommendations
-----------------------------------------------

* 64-bit Intel Core 2, AMD Athlon 64 or ARMv8 processor or newer
* 4 GB of RAM or higher
* **Windows version:** Windows 7 Service Pack 1 or newer on Intel/AMD systems; Windows 11 or newer on ARM systems
* **Linux version:** Ubuntu 16.04, Debian 9.0 or other distributions from 2016 onwards
* **macOS version:** macOS 10.14 Mojave or newer

Performance may vary depending on host and guest configuration. Most emulation logic is executed in a single thread. Therefore, systems with greater IPC (instructions per clock) capacity should be able to emulate higher clock speeds.

While 86Box already includes a manager for easy handling of multiple machines, some third-party ones exist as well:

* [Avalonia 86](https://github.com/notBald/Avalonia86) by [notBald](https://github.com/notBald) (Windows and Linux)
* [86Box Manager](https://github.com/86Box/86BoxManager) by [Overdoze](https://github.com/daviunic) (Windows only)
* [86Box Manager X](https://github.com/RetBox/86BoxManagerX) by [xafero](https://github.com/xafero) (Cross platform Port of 86Box Manager using Avalonia)
* [sl86](https://github.com/DDXofficial/sl86) by [DDX](https://github.com/DDXofficial) (Command-line 86Box machine manager written in Python)
* [Linbox-qt5](https://github.com/Dungeonseeker/linbox-qt5) by [Dungeonseeker](https://github.com/Dungeonseeker/) (Linux focused, should work on Windows though untested)
* [MacBox for 86Box](https://github.com/Moonif/MacBox) by [Moonif](https://github.com/Moonif) (MacOS only)

To manually use 86Box with multiple machines without a manager, use the `--vmpath`/`-P` command line option.

Getting started
---------------

See [our documentation](https://86box.readthedocs.io/en/latest/index.html) for an overview of the emulator's features and user interface.

Community
---------

We operate an IRC channel and a Discord server for discussing 86Box, its development, and anything related to retro computing. We look forward to hearing from you!

[![Visit our IRC channel](https://kiwiirc.com/buttons/irc.ringoflightning.net/86Box.png)](https://kiwiirc.com/client/irc.ringoflightning.net/?nick=86box|?#86Box)

[![Visit our Discord server](https://discordapp.com/api/guilds/262614059009048590/embed.png)](https://discord.gg/QXK9XTv)

[Forum: SoftHistory](https://forum.softhistory.org/)

[Wiki: SoftHistory](https://wiki.softhistory.org/)

[Twitter: @86BoxEmulator](https://twitter.com/86BoxEmulator)

[YouTube: 86Box](https://youtube.com/c/86Box)

Contributions
-------------

We welcome all contributions to the project, as long as the [contribution guidelines](CONTRIBUTING.md) are followed.

Building
---------
For instructions on how to build 86Box from source, see the [build guide](https://86box.readthedocs.io/en/latest/dev/buildguide.html).

Licensing
---------

86Box is released under the [GNU General Public License, version 2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) or later. For more information, see the `COPYING` file in the root of the repository.

The emulator can also optionally make use of [munt](https://github.com/munt/munt), [FluidSynth](https://www.fluidsynth.org/) and [Ghostscript](https://www.ghostscript.com/), which are distributed under their respective licenses.

Donations
---------

We do not charge you for the emulator but donations are still welcome:
<https://paypal.me/86Box>.
You can also support the project on Patreon:
<https://www.patreon.com/86box>.

Acknowledgments
---------------

### Powered by
[![JetBrains logo.](https://resources.jetbrains.com/storage/products/company/brand/logos/jetbrains.svg)](https://jb.gg/OpenSource)
