#!/usr/bin/env python3
"""核对 Cppcheck 2.18.0 的 LLDB 实测日志，支持原始输出和随包脱敏记录。"""
import argparse
import re
from pathlib import Path

DIRECT = "cases/01_direct.cpp"
PARTIAL = "cases/03_partial.cpp"
SHADOW = "cases/extra/same_name.cpp"
NESTED = "cases/extra/nested.cpp"
BRANCH = "uninit_cases.cpp"
CASES = {
    "lldb-01_direct.log": DIRECT,
    "lldb-03_partial.log": PARTIAL,
    "lldb-nested.log": NESTED,
    "lldb-one_branch.log": BRANCH,
    "lldb-patched-01_direct.log": DIRECT,
    "lldb-patched-03_partial.log": PARTIAL,
    "lldb-patched-same_name.log": SHADOW,
}
DECL = "Local variable 'x' declared without initialization here."
COND = "Assuming condition is false"
MSG = "Uninitialized variable: x"
REPORT = "CheckUninitVar::uninitvarError"
CHECK = "CheckUninitVar::valueFlowUninit"
ENTRY = "CheckUninitVar::runChecks"
CONSUME = {
    0: (REPORT, "checkuninitvar.cpp:1589"),
    1: (CHECK, "checkuninitvar.cpp:1691"),
    2: (ENTRY, "checkuninitvar.cpp:1807"),
}


def expect(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label} 应为 {expected!r}，实际为 {actual!r}")


def values(block, name, expected):
    # 只匹配 LLDB 打印的值，忽略命令回显和调试器展示的源码。
    found = re.findall(r"^\([^\n]+\) " + re.escape(name) + r" = (.+)$", block, re.M)
    expect(found, [expected], name)


def frames(block, expected):
    # 断点的停靠信息也会显示 #0。仅核对真正的 bt 回溯，略过不相关的模板栈帧。
    parts = re.split(r"^\(lldb\) bt \d+$", block, flags=re.M)
    expect(len(parts) - 1, 1, "调用栈数量")
    for idx, frame in expected.items():
        pattern = rf"^[ \t*]*#{idx} +(.+?) +(\w+\.(?:cpp|h):\d+)$"
        expect(re.findall(pattern, parts[1], re.M), [frame], f"栈帧 #{idx}")


def path(block, notes, prefix=""):
    name = re.escape(prefix + "errorPath")
    sizes = re.findall(r"^\(ErrorPath\) " + name + r" = size=(\d+)", block, re.M)
    expect(sizes, [str(len(notes))], "errorPath 长度")
    expect(re.findall(r'^ +second = "(.*)"$', block, re.M), notes, "errorPath 提示及顺序")


def check_stops(text, expected):
    # 每个断点独立验证，避免把后续断点的值误读成当前状态。
    stops = re.split(r"^Process (?:\d+|<pid>) stopped *$", text, flags=re.M)[1:]
    expect(len(stops), len(expected), "暂停次数")
    for i, (block, (func, where)) in enumerate(zip(stops, expected), 1):
        header = block.split("(lldb)", 1)[0]
        reason = re.findall(r"stop reason = (?:one-shot )?breakpoint (\d+)(?:\.\d+)?$", header, re.M)
        expect(reason, [str(i)], f"第 {i} 次暂停的断点")
        top = re.findall(r"^ +#0 +(.+?) +(\w+\.cpp:\d+)$", header, re.M)
        expect(top, [(func, where)], f"第 {i} 次暂停的位置")
    return stops


def check_flow(text, case):
    stops = [("valueFlowUninit", "valueflow.cpp:6161")]
    if case == BRANCH:
        stops.append(("(anonymous namespace)::ForwardTraversal::updateRange", "forwardanalyzer.cpp:793"))
    stops += [(CHECK, "checkuninitvar.cpp:1691"), (REPORT, "checkuninitvar.cpp:1589")]
    blocks = check_stops(text, stops)
    values(blocks[0], "uninitValue.valueType", "UNINIT")
    values(blocks[0], "uninitValue.valueKind", "Known")
    values(blocks[-2], "usage", "None")
    values(blocks[-1], "v.valueType", "UNINIT")
    values(blocks[-1], "v.valueKind", "Known" if case == DIRECT else "Possible")
    values(blocks[-1], "severity", "error" if case == DIRECT else "warning")
    frames(blocks[-1], CONSUME)
    if case == BRANCH:
        expect(re.findall(r"mLineNumber == (\d+)", text), ["13", "14", "17", "17"], "条件断点行号")
        actions = re.findall(r"^\(ForwardTraversal::Branch\) (\w+) = \{[^}]*?mFlag = (\d+)", blocks[1], re.M)
        expect(actions, [("thenBranch", "20"), ("elseBranch", "0")], "分支动作")
        frames(blocks[1], {
            0: stops[1],
            1: ("valueFlowGenericForward", "forwardanalyzer.cpp:942"),
            2: ("valueFlowForward", "valueflow.cpp:1476"),
            3: ("valueFlowUninit", "valueflow.cpp:6215"),
        })
        path(blocks[-1], [COND], "v.")
    else:
        names = re.findall(r'^\(.+\) varname = .*?"([^"]*)"$', blocks[-1], re.M)
        expect(names, ["x"], "局部变量名称")
        read = "3" if case == DIRECT else "6"
        for block, lines in zip(blocks, [["2"], [read], ["2", read]]):
            expect(re.findall(r"^\(int\) (\d+)$", block, re.M), lines, "声明与读取行号")


def check_patch(text, case):
    blocks = check_stops(text, [(REPORT, f"checkuninitvar.cpp:{n}") for n in (1589, 1594, 1597)])
    values(blocks[0], "v.valueKind", "Known" if case == DIRECT else "Possible")
    before = [] if case == DIRECT else [COND]
    after = [] if case == DIRECT else [DECL, COND]
    for block, notes in zip(blocks, [before, after, after + [""]]):
        path(block, notes)


def check_diagnostics(text, case, patched):
    read = {DIRECT: "3:12", PARTIAL: "6:12", BRANCH: "17:12", NESTED: "9:12", SHADOW: "7:16"}[case]
    if case == NESTED:
        entries = [("9:12", "error", MSG + " [legacyUninitvar]")]
    elif case == DIRECT:
        entries = [("3:12", "error", MSG + " [uninitvar]")]
    else:
        entries = []
        if case == BRANCH:
            entries.append(("3:12", "error", MSG + " [uninitvar]"))
        entries.append((read, "warning", MSG + " [uninitvar]"))
        if patched:
            entries.append(("4:13" if case == SHADOW else "2:9", "note", DECL))
        cond = {PARTIAL: "3:9", SHADOW: "5:13", BRANCH: "14:9"}[case]
        entries.extend([(cond, "note", COND), (read, "note", MSG)])
    actual = re.findall(r"^.*\.cpp:\d+:\d+: (?:error|warning|note): .+$", text, re.M)
    expect(actual, [f"{case}:{pos}: {severity}: {message}" for pos, severity, message in entries], "诊断与位置")


def validate(name, text):
    if name not in CASES:
        raise ValueError(f"未知日志文件名 {name}")
    case = CASES[name]
    patched = name.startswith("lldb-patched-")
    text = text.replace("\r", "")
    expect(re.findall(r"^error: .+$", text, re.M), [], "LLDB 错误")
    expect(re.findall(r"^Process \S+ exited with status = (-?\d+)\b", text, re.M), ["0"], "进程退出状态")
    binary = "patched" if patched else "cppcheck"
    targets = re.findall(r"^\(lldb\) target create .*/([^/]+)/cppcheck[\x22']?$", text, re.M)
    expect(targets, [binary], "检查器构建目录")
    check_diagnostics(text, case, patched)
    if patched:
        check_patch(text, case)
    elif case == NESTED:
        block, = check_stops(text, [(REPORT, "checkuninitvar.cpp:1567")])
        expect(re.findall(r"^\(int\) (\d+)$", block, re.M), ["9"], "嵌套案例读取行")
        frames(block, {
            0: (REPORT, "checkuninitvar.cpp:1567"),
            3: ("CheckUninitVar::checkScopeForVariable", "checkuninitvar.cpp:737"),
            4: ("CheckUninitVar::checkScope", "checkuninitvar.cpp:206"),
            5: ("CheckUninitVar::check", "checkuninitvar.cpp:129"),
            6: (ENTRY, "checkuninitvar.cpp:1808"),
        })
    else:
        check_flow(text, case)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+", help="一份或多份日志，或包含七份日志的目录")
    for arg in parser.parse_args().logs:
        for file in ([arg / name for name in CASES] if arg.is_dir() else [arg]):
            try:
                validate(file.name, file.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise SystemExit(f"FAILED  {file}  {exc}")
            print(f"PASS  {file.name}  断点与诊断")


if __name__ == "__main__":
    main()
