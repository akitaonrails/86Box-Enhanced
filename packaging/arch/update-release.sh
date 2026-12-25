#!/usr/bin/env bash
# Point 86box-enhanced/PKGBUILD at a release's AppImages: pkgver from the file name
# (86Box-Enhanced-<version>-<arch>.AppImage), each one's sha256, and pkgrel 1. Then regenerate
# .SRCINFO when makepkg is there (the AUR needs it).
#
#   packaging/arch/update-release.sh 86Box-Enhanced-<version>-x86_64.AppImage [86Box-Enhanced-<version>-aarch64.AppImage]
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: update-release.sh <x86_64 AppImage> [<aarch64 AppImage>]" >&2; exit 1; }
pkgbuild="$(dirname "$0")/86box-enhanced/PKGBUILD"
version=
for appimage in "$@"; do
    name="$(basename "$appimage")"
    arch="${name##*-}"; arch="${arch%.AppImage}"
    v="${name#86Box-Enhanced-}"; v="${v%-$arch.AppImage}"
    case "$arch" in x86_64|aarch64) ;; *) echo "not an 86Box-Enhanced AppImage name: $name" >&2; exit 1 ;; esac
    [ -z "$version" ] || [ "$version" = "$v" ] || { echo "AppImages of different versions" >&2; exit 1; }
    version="$v"
    sum="$(sha256sum "$appimage" | cut -d' ' -f1)"
    sed -i "s/^sha256sums_$arch=.*/sha256sums_$arch=('$sum')/" "$pkgbuild"
done
sed -i -e "s/^pkgver=.*/pkgver=$version/" -e "s/^pkgrel=.*/pkgrel=1/" "$pkgbuild"
if command -v makepkg >/dev/null; then
    (cd "$(dirname "$pkgbuild")" && makepkg --printsrcinfo > .SRCINFO)
fi
echo "$pkgbuild: $version"
