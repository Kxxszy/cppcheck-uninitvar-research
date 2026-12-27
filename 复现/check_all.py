#!/usr/bin/env python3
"""核对附录 A 的 8 个案例、第二章的 4 个读取点和附录 E 的独立对照。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
from sys import argv, executable

import check_variants as checks

SOURCE = 'uninit_cases.cpp'
READS = [
    (3, 'always', ('Uninit',)),
    (9, 'always', ('10',)),
    (17, 'possible', ('10', 'Uninit')),
    (27, 'possible', ('10', '20')),
]


def check_functions(exe):
    # 对两个版本分别核对完整诊断，包含不应出现任何告警的 9、27 行。
    warning = [(17, 12, ''), (14, 9, checks.CONDITION)]
    if exe.parent.name == 'patched':
        warning.append((13, 9, checks.DECLARATION))
    expected = [
        ('uninitvar', 'error', [(3, 12, '')]),
        ('uninitvar', 'warning', warning),
    ]
    xml = checks.run(exe, *checks.FLAGS, '--xml', '--xml-version=2', SOURCE).stderr
    checks.check_diagnostics(xml, SOURCE, expected)
    flow = checks.run(exe, *checks.FLAGS, '--debug-valueflow', SOURCE).stdout
    for line, kind, candidates in READS:
        checks.check_flow(flow, SOURCE, line, kind, candidates)
    print(f'PASS  4 functions in {SOURCE} ({exe.parent.name})', flush=True)


def main(build):
    bins = [build / name / 'cppcheck' for name in ('cppcheck', 'patched')]
    with TemporaryDirectory() as temp:
        run([executable, 'scripts/compare.py', *bins, temp], check=True, cwd=checks.ROOT)
    for exe in bins:
        check_functions(exe)
    run([executable, 'check_variants.py', build], check=True, cwd=checks.ROOT)


if __name__ == '__main__':
    if len(argv) != 2:
        raise SystemExit('用法  python3 check_all.py 构建目录')
    main(Path(argv[1]).resolve())
