# Cppcheck 如何发现未初始化变量？

[![回归测试](https://github.com/Kxxszy/cppcheck-uninitvar-research/actions/workflows/regression.yml/badge.svg?branch=main)](https://github.com/Kxxszy/cppcheck-uninitvar-research/actions/workflows/regression.yml)

[阅读研究报告（Word）](报告/Cppcheck-未初始化变量检测.docx) · [查看八个案例](复现/cases) · [查看补丁](复现/patches/declaration-note.patch) · [查看实验记录](复现/记录)

华东师范大学《软件分析与验证前沿》小组调研。我们在 Cppcheck 2.18.0 中跟踪了一个局部变量从声明到读取的过程，并修改了告警路径，让读者能直接找到漏掉初始化的声明。

## 从一个分支看告警

[案例 03](复现/cases/03_partial.cpp) 中，只有 `flag` 为真时才给 `x` 赋值。为假时控制流直接到达第 6 行，读取尚未初始化的 `x`。

```cpp
int example(bool flag) {
    int x;
    if (flag) {
        x = 10;
    }
    return x;
}
```

在声明处，值流引擎把未初始化状态记为 `Known`。到读取点时，部分路径已经赋值，未初始化状态变为 `Possible`。检查器据此发出 `warning`。补丁利用值流保存的声明位置，为符合条件的局部变量补上一条提示。

| 案例 03 | 诊断路径（按源码执行顺序） | 主告警 |
| --- | --- | --- |
| [原版](复现/记录/base/03_partial.xml) | 第 3 行条件 → 第 6 行读取 | 第 6 行第 12 列，`uninitvar` |
| [修改版](复现/记录/patched/03_partial.xml) | 第 2 行声明 → 第 3 行条件 → 第 6 行读取 | 第 6 行第 12 列，`uninitvar` |

[八例回归](复现/记录/results.csv) 中，两版各有 5 条主诊断，修改版新增 3 条声明提示。主诊断的编号、级别和位置保持一致。嵌套分支触发了传统检查 `legacyUninitvar`，这条路径未经过补丁。

![局部标量的值流与未初始化检测流程](报告/图2-局部标量值流检测流程.png)

## 怎样复现

### 先用已有记录验证

需要 Python 3.8 或更高版本，仅用标准库。在仓库根目录运行以下命令。第一条测试校验器能否识别错误结果，第二条逐份核对 7 份 LLDB 日志中的断点、变量、诊断与调用栈。

```bash
cd 复现
python3 -m unittest discover -s tests -v
python3 调试/check_trace.py 记录
```

### 从源码重建两版

在同一目录运行。需要 Git、Bash、Make、Clang++ 及支持 C++17 的工具链。首次运行会获取上游源码，校验提交，在新的临时目录中编译原版和修改版。脚本首行 `Output` 会显示构建目录。

```bash
bash scripts/ci.sh
```

已有带 `2.18.0` 标签的本地 Cppcheck Git 仓库时，可以运行 `bash scripts/ci.sh "/path/to/cppcheck"`。脚本会检验以下三组实验，并对比重建的 XML、CSV 和汇总记录。

| 实验 | 输入 | 核对内容 |
| --- | --- | --- |
| 第三章与附录 A | [8 个案例](复现/cases) | 两版的告警编号、级别、位置、提示和完整路径 |
| 第二章 | [4 个函数](复现/uninit_cases.cpp) | 4 处读取点的候选值、确定性和全部主诊断 |
| 附录 E | [嵌套分支](复现/cases/extra/nested.cpp)、[3 种改写](复现/变体)、[修复对照](复现/nested_fixed.cpp) | 5 份源码在两版工具中的结果及 [20 次返回值观察](复现/记录/分支改写.txt) |

原始案例只用于静态分析。附录 E 仅编译运行临时副本，先把 `x` 初始化为 `-1`，用于识别没有执行赋值的路径。三组结果单独统计。

### 查看主案例或运行调试器

把 `BUILD` 换成上面的实际输出目录。前两条检查命令可重复使用已有构建。最后一条会重新启动 7 次调试，需要 macOS、LLDB 和本机调试权限。

```bash
BUILD="/path/to/cppcheck-C.XXXXXXXX"
bash scripts/paths.sh "$BUILD"
python3 check_all.py "$BUILD"
bash 调试/trace-all.sh "$BUILD"
```

[GitHub Actions](.github/workflows/regression.yml) 在向 `main` 推送、提交以 `main` 为目标的拉取请求或手动触发时运行。Linux 任务会执行单元测试、核对已保存的 macOS 断点记录，从源码重建两版并重跑三组实验。实时 LLDB 调试在本机单独进行。

## 资料来源与分工

- [工具架构](报告/图1-工具架构.png)和[值流检测流程](报告/图2-局部标量值流检测流程.png)对应报告第一、二章。A 负责源码定位、环境搭建、扩展实验和报告统写，B 负责值流分析、流程图和四函数对照，C 负责案例、断点调试及补丁。
- [Cppcheck 2.18.0](https://github.com/cppcheck-opensource/cppcheck/tree/bd62c8ca7be207583c60002a5af50e5f1d12660b) 固定到提交 `bd62c8c`。上游许可见 [COPYING](https://github.com/cppcheck-opensource/cppcheck/blob/bd62c8ca7be207583c60002a5af50e5f1d12660b/COPYING)。
- 小组原始实验仓库提供[案例、补丁和基础脚本](https://github.com/mahiru114514/cppcheck-uninitvar-lab/tree/7f8cdcc4bcb8ac0eddbffcc68abd537140fc8e00)及[实验截图](https://github.com/mahiru114514/cppcheck-uninitvar-lab/tree/0982d133a9cb0fa720c1c42c018db2b812420f55/figures)。本仓库另外提供报告、分支改写实验、自动验证和脱敏后的调试记录。
