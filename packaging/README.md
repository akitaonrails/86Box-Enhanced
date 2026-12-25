# Packaging 86Box-Enhanced

Each package is built by the same script locally and in CI
(`.github/workflows/enhanced_release.yml`, run by hand from the Actions tab).

| Package | Built by | What it is |
|---|---|---|
| AppImage (x86_64, aarch64) | `appimage/build.sh [out dir]` | Qt 6 release build, bundled with linuxdeploy (pinned by SHA-256) |
| `86box-enhanced-bin` (Arch) | `arch/update-bin.sh <AppImage>`, then `makepkg` in `arch/86box-enhanced-bin` | the AppImage unpacked into `/opt/86box-enhanced`, with an `86Box` command, the desktop entry and icons |
| `86box-enhanced-git` (Arch) | `makepkg` in `arch/86box-enhanced-git` | built from source against the system's Qt 6 |
| Windows x64 zip | the workflow's `windows` job (MSYS2 UCRT64) | the release build with static Qt 6, as upstream's `cmake_windows_msys2.yml` makes it, plus `windows/README.txt`; unzip and run `86Box.exe` |

The version is `CMakeLists.txt`'s, then the commit count and the commit: `7.0.r30398.gf7e61a87a`.
The fork has no release tags.

## Locally

```sh
packaging/appimage/build.sh /tmp/appimage              # prints the AppImage's path

packaging/arch/update-bin.sh /tmp/appimage/86Box-Enhanced-<version>-x86_64.AppImage
cd packaging/arch/86box-enhanced-bin
ENHANCED_APPIMAGE_URL=file:///tmp/appimage/86Box-Enhanced-<version>-x86_64.AppImage makepkg
git checkout PKGBUILD                                  # update-bin.sh rewrote pkgver and sha256

cd packaging/arch/86box-enhanced-git                   # a local checkout and branch
ENHANCED_REPO=$PWD/../../.. ENHANCED_REF=branch=preset-wizard makepkg
```

`makepkg -d` skips the dependency check when a build tool (ninja, cmake) isn't from a package.

## Releases

Run the workflow with **publish** ticked. It builds the AppImages, the Arch package and the
Windows zip, creates the GitHub release `v<version>` at that commit, and, if the repository has an
`AUR_SSH_PRIVATE_KEY` secret, pushes the new `PKGBUILD` and `.SRCINFO` to the AUR's
`86box-enhanced-bin`. The `-bin` package downloads the AppImage from that release. The `-git`
package needs no CI. It goes on the AUR once, by hand, and builds from the repository on the
user's machine.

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
