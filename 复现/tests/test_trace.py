"""基于随附的 LLDB 日志测试验证器。所有反例都在内存中构造。"""
from pathlib import Path
import unittest
from unittest.mock import patch

from 调试 import check_trace

RECORDS = Path(__file__).resolve().parents[1] / "记录"


def read(name):
    return (RECORDS / name).read_text(encoding="utf-8")


class TraceTests(unittest.TestCase):
    def test_all_seven_records(self):
        names = {p.name for p in RECORDS.glob("lldb-*.log")}
        self.assertEqual(len(names), 7)
        self.assertEqual(set(check_trace.CASES), names)
        for name in names:
            with self.subTest(name=name):
                check_trace.validate(name, read(name))

    def test_unsanitized_output_with_crlf(self):
        for name in check_trace.CASES:
            with self.subTest(name=name):
                text = read(name).replace("<pid>", "9827").replace("<addr>", "0x1001f900")
                text = text.replace("$BUILD", "/tmp/sample build").replace("\n", "\r\n")
                check_trace.validate(name, text)

    def reject(self, stem, old, new):
        name = f"lldb-{stem}.log"
        data = read(name)
        self.assertIn(old, data)
        changed = data.replace(old, new, 1)
        self.assertIn("exited with status = 0", changed)
        with self.assertRaises(ValueError):
            check_trace.validate(name, changed)

    def test_baseline_variables_and_caller(self):
        self.reject("01_direct", "v.valueKind = Known", "v.valueKind = Possible")
        self.reject("03_partial", "usage = None", "usage = NotUsed")
        self.reject("03_partial", "uninitValue.valueType = UNINIT", "uninitValue.valueType = INT")
        self.reject("03_partial", "severity = warning", "severity = error")
        self.reject("03_partial", "(int) 6", "(int) 5")
        self.reject("03_partial", "#2 CheckUninitVar::runChecks", "#2 Other::runChecks")

    def test_nested_requires_legacy_stack_and_diagnostic(self):
        self.reject("nested", "#3 CheckUninitVar::checkScopeForVariable", "#3 Other")
        self.reject("nested", "legacyUninitvar", "uninitvar")
        self.reject("nested", "(int) 9", "(int) 8")
        self.reject("nested", "checkuninitvar.cpp:1808", "checkuninitvar.cpp:1807")

    def test_one_branch_checks_both_phases(self):
        self.reject("one_branch", "mFlag = 20", "mFlag = 16")
        self.reject("one_branch", "mFlag = 0", "mFlag = 20")
        self.reject("one_branch", "#2 valueFlowForward", "#2 otherFunction")
        self.reject("one_branch", "(lldb) bt 3", "(lldb) omitted")
        self.reject("one_branch", "mLineNumber == 14", "mLineNumber == 13")
        self.reject("one_branch", "v.valueKind = Possible", "v.valueKind = Known")
        self.reject("one_branch", "Assuming condition is false", "Assuming condition is true")

    def test_patched_each_stop_has_its_own_path(self):
        self.reject("patched-01_direct", "size=0", "size=1")
        self.reject("patched-03_partial", "size=2", "size=3")
        self.reject("patched-03_partial", "checkuninitvar.cpp:1594\n", "checkuninitvar.cpp:1597\n")
        self.reject("patched-03_partial", "second = \"\"", "second = \"unexpected\"")
        self.reject("patched-same_name", "4:13: note:", "2:9: note:")
        self.reject("patched-same_name", "v.valueKind = Possible", "v.valueKind = Known")
        self.reject("patched-same_name", "Local variable 'x'", "Local variable 'outer'")

    def test_unexpected_stop_error_or_exit(self):
        self.reject("nested", "stop reason = breakpoint 1.1", "stop reason = signal SIGABRT")
        self.reject("patched-03_partial", "$BUILD/patched/", "$BUILD/cppcheck/")
        self.reject("one_branch", "(lldb) run", "error: breakpoint unresolved\n(lldb) run")
        name = "lldb-nested.log"
        for text in (read(name).replace("status = 0", "status = 1"), "Process 7 exited with status = 0"):
            with self.assertRaises(ValueError):
                check_trace.validate(name, text)

    def test_invalid_log_fails_cli(self):
        name = "lldb-patched-03_partial.log"
        bad = read(name).replace("size=2", "size=8")
        with patch("sys.argv", ["check_trace.py", str(RECORDS / name)]), \
                patch.object(Path, "read_text", return_value=bad):
            with self.assertRaisesRegex(SystemExit, "FAILED.*errorPath"):
                check_trace.main()


if __name__ == "__main__":
    unittest.main()
