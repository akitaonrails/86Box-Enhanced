#!/usr/bin/env bash
# Build the 86Box binary the builder drives: the 86Box-Enhanced fork at the commit pinned in
# manifest.json, with the automation socket on. Installs it as <root>/bin/86Box.
#
#   tools/build-86box.sh [/path/to/86Box-Enhanced [commit]]
#
# Needs the usual 86Box build dependencies (cmake, ninja, Qt 6, SDL2, libarchive, ...); see the
# fork's README. The build runs in a temporary git worktree, so the checkout's own tree is untouched.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
root="${INFINITEPC_ROOT:-${XDG_DATA_HOME:-$HOME/.local/share}/86Box/library}"
src="${1:-$(cd "$here/../.." && pwd)}"   # default: the 86Box-Enhanced checkout this builder is in
commit="${2:-$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["emulator"]["commit"])' "$here/manifest.json")}"
mapfile -t cmake_args < <(python3 -c 'import json,sys; print("\n".join(json.load(open(sys.argv[1]))["emulator"]["cmake"]))' "$here/manifest.json")

work="${WORK86:-$HOME/.cache/86box-builder}/emu-src-$commit"
if [ ! -d "$work" ]; then
  git -C "$src" worktree add --detach "$work" "$commit"
fi
cd "$work"
cmake "${cmake_args[@]}" -B build -S .
cmake --build build -j"$(nproc)"
mkdir -p "$root/bin"
# Next to the old binary, then renamed over it: running builds keep the one they started with.
install -m 755 build/src/86Box "$root/bin/.86Box.new"
mv -f "$root/bin/.86Box.new" "$root/bin/86Box"
echo "$commit" > "$root/bin/86Box.commit"
echo "installed $root/bin/86Box ($commit)"
