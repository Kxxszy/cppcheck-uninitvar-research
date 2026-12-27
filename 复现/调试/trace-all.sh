#!/usr/bin/env bash
# 在 macOS 上跟踪本组两版 Cppcheck。每次使用新的日志目录。
set -euo pipefail
: "${1:?用法 bash 调试/trace-all.sh 构建目录的绝对路径}"
cd "$(dirname "$0")/.."
BUILD=$1
dir=$(mktemp -d "$BUILD/trace.XXXXXXXX")
echo "Logs: $dir"
bash scripts/debug.sh "$BUILD/cppcheck/cppcheck" "$dir"
python3 调试/check_trace.py "$dir/lldb-01_direct.log" "$dir/lldb-03_partial.log"
trace_case() {
    local exe="$1" spec="$2" source="$3" filename="$4"
    lldb -x -b --no-use-colors -s "调试/$spec.lldb" -- "$BUILD/$exe/cppcheck" --std=c++17 --enable=warning --quiet "$source" > "$dir/$filename.log" 2>&1
    python3 调试/check_trace.py "$dir/$filename.log"
}
trace_case cppcheck nested cases/extra/nested.cpp lldb-nested
trace_case cppcheck one_branch uninit_cases.cpp lldb-one_branch
trace_case patched path-length cases/03_partial.cpp lldb-patched-03_partial
trace_case patched path-length cases/01_direct.cpp lldb-patched-01_direct
trace_case patched path-length cases/extra/same_name.cpp lldb-patched-same_name
