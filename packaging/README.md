# Packaging 86Box-Enhanced

Each package is built by the same script locally and in CI
(`.github/workflows/enhanced_release.yml`, run by hand from the Actions tab).

| Package | Built by | What it is |
|---|---|---|
| AppImage (x86_64, aarch64) | `appimage/build.sh [out dir]` | Qt 6 release build, bundled with linuxdeploy (pinned by SHA-256) |
| `86box-enhanced` (Arch) | `arch/update-release.sh <AppImage>...`, then `makepkg` in `arch/86box-enhanced` | the release's AppImage (x86_64 or aarch64) unpacked into `/opt/86box-enhanced` |
| `86box-enhanced-git` (Arch) | `makepkg` in `arch/86box-enhanced-git` | `master` built from source against the system's Qt 6 |
| Windows x64 zip | the workflow's `windows` job (MSYS2 UCRT64) | the release build with static Qt 6, as upstream's `cmake_windows_msys2.yml` makes it, plus `windows/README.txt`; unzip and run `86Box.exe` |

The version is `CMakeLists.txt`'s, then the commit count and the commit: `7.0.r30398.gf7e61a87a`.
Each release is tagged `v<version>`.

The AppImages bundle Qt's X11 and Wayland platform plugins, so they run natively on either.

The Arch packages install next to Arch's own `86box` instead of replacing it: the program and its
sound assets go in `/opt/86box-enhanced`, the command is `86box-enhanced`, and the desktop entry
and icons are named `86box-enhanced`. Both 86Box builds share the same VMs, settings and ROMs.

## Locally

```sh
packaging/appimage/build.sh /tmp/appimage              # prints the AppImage's path

packaging/arch/update-release.sh /tmp/appimage/86Box-Enhanced-<version>-x86_64.AppImage
cd packaging/arch/86box-enhanced
ENHANCED_APPIMAGE_DIR=file:///tmp/appimage makepkg
git checkout PKGBUILD                                  # update-release.sh set pkgver and sha256

cd packaging/arch/86box-enhanced-git                   # a local checkout and branch
ENHANCED_REPO=$PWD/../../.. ENHANCED_REF=branch=preset-wizard makepkg
```

`makepkg -d` skips the dependency check when a build tool (ninja, cmake) isn't from a package.

## Releases

Run the workflow with **publish** ticked. It builds the AppImages, the Arch package and the
Windows zip, creates the GitHub release `v<version>` at that commit, and, if the repository has an
`AUR_SSH_PRIVATE_KEY` secret, pushes `86box-enhanced` (set to that release) and
`86box-enhanced-git` to the AUR, creating them on the first push.

## Where the Wizard looks

| | Linux | Windows |
|---|---|---|
| ROMs (where **Download ROMs** installs) | `~/.local/share/86Box/roms` | `%LOCALAPPDATA%\86Box\roms` |
| Preset library | `~/.local/share/86Box/library` | `%LOCALAPPDATA%\86Box\library` |

Both are Qt's generic data folder plus `86Box/`, which 86Box already searches for ROMs. In portable
mode (`86box_global.cfg` next to the executable) they are `roms/` and `library/` next to it. The
folder chosen in the Wizard or `$INFINITEPC_ROOT` overrides the library.

To keep the library on a NAS or another disk, make the standard folder a link to it (`ln -s`, or
`mklink /D` / `mklink /J` on Windows). See [docs/preset-library.md](../docs/preset-library.md).
