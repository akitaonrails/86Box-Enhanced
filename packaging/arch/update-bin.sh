#!/usr/bin/env bash
# Point 86box-enhanced-bin/PKGBUILD at an AppImage from packaging/appimage/build.sh: set pkgver
# from its file name (86Box-Enhanced-<version>-x86_64.AppImage), its sha256, and pkgrel 1, and
# regenerate .SRCINFO when makepkg is there (the AUR needs it).
#
#   packaging/arch/update-bin.sh /path/to/86Box-Enhanced-<version>-x86_64.AppImage
set -euo pipefail
appimage="${1:?usage: update-bin.sh /path/to/86Box-Enhanced-<version>-x86_64.AppImage}"
name="$(basename "$appimage")"
version="${name#86Box-Enhanced-}"
version="${version%-x86_64.AppImage}"
[ "$version" != "$name" ] || { echo "not an 86Box-Enhanced x86_64 AppImage name: $name" >&2; exit 1; }
sum="$(sha256sum "$appimage" | cut -d' ' -f1)"
pkgbuild="$(dirname "$0")/86box-enhanced-bin/PKGBUILD"
sed -i -e "s/^pkgver=.*/pkgver=$version/" -e "s/^pkgrel=.*/pkgrel=1/" \
    -e "0,/^sha256sums=('[^']*'/s//sha256sums=('$sum'/" "$pkgbuild"
if command -v makepkg >/dev/null; then
    (cd "$(dirname "$pkgbuild")" && makepkg --printsrcinfo > .SRCINFO)
fi
echo "$pkgbuild: $version, sha256 $sum"
