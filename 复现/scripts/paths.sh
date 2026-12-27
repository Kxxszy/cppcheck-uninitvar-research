#!/usr/bin/env bash
# Compact view: the first line is the diagnostic, indented lines are its path.
set -euo pipefail
cd "$(dirname "$0")/.."
build=${1:-../work}
for dir in cppcheck patched; do
    printf '\033[1;36m%s\033[0m\n' "$build/$dir/cppcheck"
    "$build/$dir/cppcheck" -q --enable=warning --std=c++17 \
      --template='{file}:{line}:{column}  {severity}  [{id}] {message}' \
      --template-location='  {line}:{column}  {info}' cases/03_partial.cpp 2>&1
done
