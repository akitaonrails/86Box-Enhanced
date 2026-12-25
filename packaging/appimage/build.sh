#!/usr/bin/env bash
# Build 86Box-Enhanced (Qt 6, release) and package it as an AppImage with linuxdeploy.
#
#   packaging/appimage/build.sh [output dir]      # default: build/appimage
#
# Runs the same locally and in .github/workflows/enhanced_release.yml. Needs the usual 86Box build
# dependencies (see .github/workflows/cmake_linux.yml for the Ubuntu package list, plus
# libarchive). linuxdeploy and its Qt plugin are downloaded once, pinned by SHA-256, into
# ~/.cache/86box-enhanced/linuxdeploy. The AppImage bundles the libraries 86Box links to and the
# Qt plugins, but not glibc: it runs on hosts at least as new as the one that built it.
set -euo pipefail
src="$(cd "$(dirname "$0")/../.." && pwd)"
out="$(mkdir -p "${1:-$src/build/appimage}" && cd "${1:-$src/build/appimage}" && pwd)"
arch="$(uname -m)"
case "$arch" in
  x86_64|aarch64) ;;
  *) echo "unsupported architecture $arch" >&2; exit 1 ;;
esac

tools="${XDG_CACHE_HOME:-$HOME/.cache}/86box-enhanced/linuxdeploy"
mkdir -p "$tools"
(
  cd "$tools"
  [ -f "linuxdeploy-$arch.AppImage" ] ||
    curl -fsSLO "https://github.com/linuxdeploy/linuxdeploy/releases/download/1-alpha-20251107-1/linuxdeploy-$arch.AppImage"
  [ -f "linuxdeploy-plugin-qt-$arch.AppImage" ] ||
    curl -fsSLO "https://github.com/linuxdeploy/linuxdeploy-plugin-qt/releases/download/1-alpha-20250213-1/linuxdeploy-plugin-qt-$arch.AppImage"
  # The same pins as cmake_linux.yml.
  sha256sum --check --ignore-missing --quiet <<'EOF'
c20cd71e3a4e3b80c3483cef793cda3f4e990aca14014d23c544ca3ce1270b4d  linuxdeploy-x86_64.AppImage
620095110d693282b8ebeb244a95b5e911cf8f65f76c88b4b47d16ae6346fcff  linuxdeploy-aarch64.AppImage
15106be885c1c48a021198e7e1e9a48ce9d02a86dd0a1848f00bdbf3c1c92724  linuxdeploy-plugin-qt-x86_64.AppImage
bf1c24aff6d749b5cf423afad6f15abd4440f81dec1aab95706b25f6667cdcf1  linuxdeploy-plugin-qt-aarch64.AppImage
EOF
  chmod +x ./*.AppImage
)
export PATH="$tools:$PATH"
# linuxdeploy is an AppImage itself; extract instead of mounting, as CI runners have no FUSE.
export APPIMAGE_EXTRACT_AND_RUN=1
# linuxdeploy's own strip is too old for newer distributions' libraries (Arch's .relr.dyn
# sections); their libraries come stripped anyway.
export NO_STRIP=1

build="$out/build"
cmake -S "$src" -B "$build" --preset regular -DUSE_QT6=on -DRTMIDI=off -DCMAKE_INSTALL_PREFIX=/usr \
  -DEMU_GIT_HASH="$(git -C "$src" rev-parse --short HEAD)"
cmake --build "$build"

appdir="$out/AppDir"
rm -rf "$appdir"
DESTDIR="$appdir" cmake --install "$build" --prefix /usr

# libvdeplug and libpng are loaded at run time, not linked, so linuxdeploy can't see them: copy
# them under the names 86Box opens, and linuxdeploy bundles what they need.
mkdir -p "$appdir/usr/lib"
libs="$(ldconfig -p)"
for lib in libvdeplug.so libpng16.so; do
  path="$(awk -v l="$lib" '$1 == l && $0 ~ /x86-64|AArch64/ { print $NF; exit }' <<<"$libs")"
  if [ -n "$path" ]; then
    cp -L "$path" "$appdir/usr/lib/"
  else
    echo "warning: $lib not found; that feature won't work from the AppImage" >&2
  fi
done

qmake="$(command -v qmake6 || command -v qmake || true)"
[ -x /usr/lib/qt6/bin/qmake ] && qmake=/usr/lib/qt6/bin/qmake
# The same version as the Arch packages: CMakeLists.txt's, the commit count and the commit.
version="${ENHANCED_VERSION:-$(sed -n 's/^ *VERSION \([0-9.]*\)$/\1/p' "$src/CMakeLists.txt" | head -1).r$(git -C "$src" rev-list --count HEAD).g$(git -C "$src" rev-parse --short HEAD)}"
name="86Box-Enhanced-$version-$arch.AppImage"
# linuxdeploy-plugin-qt bundles only the X11 platform plugin unless told otherwise: add Wayland's,
# so Wayland desktops don't fall back to XWayland. Qt 6.10 merged it into libqwayland.so; older Qt 6
# calls it libqwayland-generic.so.
plugins="$("$qmake" -query QT_INSTALL_PLUGINS)/platforms"
for p in libqwayland.so libqwayland-generic.so; do
  if [ -f "$plugins/$p" ]; then export EXTRA_PLATFORM_PLUGINS="$p"; break; fi
done
if [ -n "${EXTRA_PLATFORM_PLUGINS:-}" ]; then
  # The Wayland plugin loads xdg-shell and the decorations from plugin folders of their own, which
  # the plugin's "waylandcompositor" deployer copies (wayland-shell-integration, ...).
  export EXTRA_QT_PLUGINS="waylandcompositor"
else
  echo "warning: no Qt Wayland platform plugin; the AppImage will use X11 only" >&2
fi
cd "$out"
rm -f "$name"
QMAKE="$qmake" LDAI_OUTPUT="$name" "linuxdeploy-$arch.AppImage" --appdir "$appdir" --plugin qt --output appimage \
  --desktop-file "$appdir/usr/share/applications/net.86box.86Box.desktop" \
  --icon-file "$appdir/usr/share/icons/hicolor/256x256/apps/net.86box.86Box.png"
echo "$out/$name"
