#!/usr/bin/env bash
# Rebuild in a fresh directory, check every experiment and compare the saved evidence.
# The optional argument is an existing local Cppcheck Git checkout with the 2.18.0 tag.
set -euo pipefail
cd "$(dirname "$0")/.."

log=$(mktemp "${TMPDIR:-/tmp}/cppcheck-run.XXXXXXXX")
trap 'rm -f "$log"' EXIT
bash scripts/reproduce.sh "$@" | tee "$log"
build=$(sed -n '1s/^Output: //p' "$log")
[[ -n "$build" && -d "$build/evidence" ]] || { echo 'Missing build output directory' >&2; exit 1; }

python3 check_all.py "$build"
for file in 记录/base/*.xml 记录/patched/*.xml 记录/results.csv 记录/summary.txt; do
    diff -u "$file" "$build/evidence/${file#记录/}"
done
echo 'PASS  Rebuilt diagnostic XML, CSV and summary match the recorded results'
