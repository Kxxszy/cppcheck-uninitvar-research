#!/usr/bin/env bash
# Run against the unmodified 2.18.0 debug build. Breakpoint line numbers are version-specific.
set -euo pipefail
cd "$(dirname "$0")/.."
bin=${1:-../work/cppcheck/cppcheck}
out=${2:-../work/debug}
mkdir -p "$out"
for name in 01_direct 03_partial; do
  log="$out/lldb-$name.log"
  lldb -b -x --no-use-colors -s scripts/trace.lldb -- "$bin" --std=c++17 --enable=warning --quiet "cases/$name.cpp" 2>&1 |
    LC_ALL=C sed -e 's|/Users/[^/]*/Documents/[^/]*|<workspace>|g' -e $'s/\r$//' > "$log"
  grep -q 'exited with status = 0' "$log"
  grep -q 'uninitValue.valueKind = Known' "$log"
  if [[ "$name" == 03_partial ]]; then
    grep -q 'v.valueKind = Possible' "$log"
    grep -q 'severity = warning' "$log"
  else
    grep -q 'v.valueKind = Known' "$log"
    grep -q 'severity = error' "$log"
  fi
  echo "PASS  $log"
done
