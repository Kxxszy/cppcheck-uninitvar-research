#!/usr/bin/env bash
# Usage: bash scripts/reproduce.sh [optional-local-git-repo]
# Each invocation uses a new temporary directory; it never resets an existing tree.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
src=${1:-https://github.com/danmar/cppcheck.git}
tag=2.18.0
rev=bd62c8ca7be207583c60002a5af50e5f1d12660b
dest=$(mktemp -d "${TMPDIR:-/tmp}/cppcheck-C.XXXXXXXX")
echo "Output: $dest"
git clone --quiet --no-hardlinks --depth 1 --branch "$tag" "$src" "$dest/cppcheck"
test "$(git -C "$dest/cppcheck" rev-parse HEAD)" = "$rev"
git clone -q --no-hardlinks --no-checkout "$dest/cppcheck" "$dest/patched"
git -C "$dest/patched" checkout -q --detach "$rev"
git -C "$dest/patched" apply --check "$root/patches/declaration-note.patch"
git -C "$dest/patched" apply "$root/patches/declaration-note.patch"
git -C "$dest/patched" diff --check
mkdir -p "$dest/evidence"
for version in cppcheck patched; do
    log="$dest/evidence/build-$version.log"
    echo "Building $version (log: $log)"
    (cd "$dest/$version" && make -j"${JOBS:-4}" CXX="${CXX:-clang++}" CXXFLAGS="-O0 -g" cppcheck) >"$log" 2>&1 || { tail -n 25 "$log"; exit 1; }
    "$dest/$version/cppcheck" --version
done
python3 "$root/scripts/compare.py" "$dest/cppcheck/cppcheck" "$dest/patched/cppcheck" "$dest/evidence" | tee "$dest/evidence/summary.txt"
if [[ "${TRACE:-0}" = 1 ]]; then
    bash "$root/scripts/debug.sh" "$dest/cppcheck/cppcheck" "$dest/evidence"
fi
echo "Saved in $dest/evidence"
