#!/usr/bin/env python3
"""附录 E 的独立对照。只运行写入了哨兵值的临时副本，原始文件只交给静态检查器。"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
FLAGS = ('--std=c++17', '--enable=warning', '--quiet')
CONDITION = 'Assuming condition is false'
DECLARATION = "Local variable 'x' declared without initialization here."
# 各例固定到报告中的 return x 行。后两列分别为条件和新增声明的行、列。
CASES = [
    ('nested', 'cases/extra/nested.cpp', 'legacyUninitvar', 'error', 9, ('1', '2'), None, None),
    ('flat', '变体/flat.cpp', 'legacyUninitvar', 'error', 8, ('2', '1'), None, None),
    ('guard', '变体/guard.cpp', 'uninitvar', 'warning', 7,
     ('symbolic=(a?1:2)', '1', '2', 'Uninit'), (4, 12), (3, 9)),
    ('ret', '变体/ret.cpp', 'uninitvar', 'warning', 8, ('1', 'Uninit'), (6, 9), (5, 9)),
    ('fixed', 'nested_fixed.cpp', '', '', 13, ('1', '0', '2'), None, None),
]
def require(condition, message):
    if not condition:
        raise SystemExit('FAILED '+message)

def run(*args):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)


def check_flow(output, filename, line, kind, candidates):
    """只读取目标文件、目标行的 x。允许候选重排，拒绝缺失、额外或重复的值。"""
    source = (ROOT / filename).read_text(encoding='utf-8').splitlines()
    require(0 < line <= len(source) and re.fullmatch(r'\s*return\s+x\s*;\s*(?://.*)?', source[line - 1]),
            f'{filename}:{line} 与报告中的 return x; 读取点不符')
    current_file = current_line = None
    matches = []
    for row in output.splitlines():
        if row.startswith('File '):
            current_file = row[5:]
            current_line = None
        elif row.startswith('Line '):
            current_line = row[5:]
        elif current_file == filename and current_line == str(line) and row.strip().startswith('x '):
            matches.append(row.strip())
    label = f'{filename}:{line} x'
    require(len(matches) == 1, f'{label} 值流记录数为 {len(matches)}，期望 1')
    match = re.fullmatch(r'x (always|possible) (.+)', matches[0])
    require(match and match[1] == kind, f'{label} 期望 {kind}，实际 {matches[0]}')
    raw = match[2]
    values = raw[1:-1].split(',') if raw.startswith('{') and raw.endswith('}') else [raw]
    require(sorted(v.strip() for v in values) == sorted(candidates),
            f'{label} 期望 {candidates}，实际 {raw}')
    return raw


def check_diagnostics(output, filename, expected):
    """核对所有主诊断。XML 的位置顺序为读取点、条件、声明。"""
    doc = ET.fromstring(output)
    require(doc.tag == 'results' and doc.get('version') == '2' and doc.find('errors') is not None,
            filename + ' XML 结构不符')
    version = doc.find('cppcheck')
    require(version is not None and version.get('version') == '2.18.0', filename + ' 版本不符')
    actual = []
    for item in doc.findall('errors/error'):
        require(item.get('file0') == filename and item.findall('location') and
                all(loc.get('file') == filename for loc in item.findall('location')),
                filename + ' 诊断文件或位置不符')
        require([sym.text for sym in item.findall('symbol')] == ['x'] and
                item.get('msg') == item.get('verbose') == 'Uninitialized variable: x' and
                item.get('cwe') == '457', filename + ' 诊断变量或消息不符')
        path = [(int(loc.get('line')), int(loc.get('column')), loc.get('info', ''))
                for loc in item.findall('location')]
        actual.append((item.get('id', ''), item.get('severity', ''), path))
    require(sorted(actual) == sorted(expected), f'{filename} 期望诊断 {expected}，实际 {actual}')


def probe(directory):
    # 用 -1 标记分支内没有写入。五个函数都不在条件中读取 x，其他返回值仅可能是 0、1、2。
    directory=Path(directory)
    chunks=['#include <cstdio>']
    names=[]
    for name,filename,*_ in CASES:
        original=(ROOT/filename).read_text(encoding='utf-8')
        require(original.count('int x;')==1,filename+' 需有且只有一处目标声明')
        safe=original.replace('int x;', 'int x = -1;')
        if name=='fixed':
            safe=safe.replace('int nested(', 'int fixed(')
        chunks.append(safe)
        names.append(name)
    chunks.append('int main() {')
    for a in range(2):
        for b in range(2):
            values=', '.join(f'{n}({a}, {b})' for n in names)
            chunks.append('std::printf("%d %d %d %d %d\\n", '+values+');')
    chunks.append('}')
    file=directory/'probe.cpp'
    file.write_text('\n'.join(chunks),encoding='utf-8')
    run(os.getenv('CXX','clang++'), '-std=c++17','-Wall','-Wextra','-Werror',str(file),'-o',str(directory/'probe'))
    results=[[int(x) for x in r.split()] for r in run(str(directory/'probe')).stdout.splitlines()]
    require(results==[[2]*5,[2]*5,[-1]*4+[0],[1]*5],'四组输入的写入情况不符')
    print('a b   '+' '.join(names))
    for index,line in enumerate(results):
        print(index//2,index%2,'  ',*line)
    print('PASS  20 initialized observations (-1 means no branch assignment)')

def static(build):
    for name, filename, ident, level, line, candidates, condition, declaration in CASES:
        paths = []
        for variant in ('cppcheck', 'patched'):
            exe = build / variant / 'cppcheck'
            path = [(line, 12, '')] if ident else []
            if condition:
                path.append((*condition, CONDITION))
            if variant == 'patched' and declaration:
                path.append((*declaration, DECLARATION))
            xml = run(exe, *FLAGS, '--xml', '--xml-version=2', filename).stderr
            check_diagnostics(xml, filename, [(ident, level, path)] if ident else [])
            paths.append([p[0] for p in reversed(path)])
            flow = run(exe, *FLAGS, '--debug-valueflow', filename).stdout
            values = check_flow(flow, filename, line, 'possible', candidates)
            if variant == 'cppcheck':
                original = values
        print(name, ident or '-', level or '-', original, paths[0], '->', paths[1])
    print('PASS  5 sources x 2 builds, independent of the 8-case regression')
if __name__=='__main__':
    if len(sys.argv)!=2:
        sys.exit('Usage: python3 check_variants.py BUILD')
    build=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as temp:
        probe(temp)
    static(build)
