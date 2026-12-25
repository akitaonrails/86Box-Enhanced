#!/usr/bin/env bash
# Set 86box-enhanced/PKGBUILD's pkgver to a release (its tag is v<version>) with pkgrel 1, and
# regenerate .SRCINFO when makepkg is there (the AUR needs it).
#
#   packaging/arch/update-release.sh 7.0.r30442.gef422ad73
set -euo pipefail
version="${1:?usage: update-release.sh <version>}"
dir="$(dirname "$0")/86box-enhanced"
sed -i -e "s/^pkgver=.*/pkgver=$version/" -e "s/^pkgrel=.*/pkgrel=1/" "$dir/PKGBUILD"
if command -v makepkg >/dev/null; then
    (cd "$dir" && makepkg --printsrcinfo > .SRCINFO)
fi
echo "$dir/PKGBUILD: $version"
