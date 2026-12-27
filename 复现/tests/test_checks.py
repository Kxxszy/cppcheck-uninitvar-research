"""在复现目录运行 python3 -m unittest discover -s tests。无需编译 Cppcheck。"""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_all
import check_variants as checks


class FourFunctions(unittest.TestCase):
    def setUp(self):
        self.doc = ET.fromstring('<results version="2"><cppcheck version="2.18.0"/><errors/></results>')
        self.warning = self.add(17, 'warning')
        self.location(self.warning, 14, 9, 'Assuming condition is false')
        self.add(3, 'error')  # 主诊断的输出顺序不影响判定。

    def add(self, line, level, ident='uninitvar'):
        item = ET.SubElement(self.doc.find('errors'), 'error', id=ident, severity=level,
                             file0='uninit_cases.cpp', cwe='457',
                             msg='Uninitialized variable: x', verbose='Uninitialized variable: x')
        self.location(item, line, 12)
        ET.SubElement(item, 'symbol').text = 'x'
        return item

    @staticmethod
    def location(item, line, column, info=''):
        ET.SubElement(item, 'location', file='uninit_cases.cpp', line=str(line),
                      column=str(column), info=info)

    def verify(self, variant='cppcheck'):
        flow = ('File uninit_cases.cpp\nLine 3\n  x always Uninit\nLine 9\n  x always 10\n'
                'Line 17\n  x possible {Uninit,10}\nLine 27\n  x possible {20,10}\n')
        result = CompletedProcess([], 0, stdout=flow, stderr=ET.tostring(self.doc))
        with patch.object(checks, 'run', return_value=result), redirect_stdout(io.StringIO()):
            check_all.check_functions(Path(variant) / 'cppcheck')

    def test_reordered_results_and_required_declaration(self):
        self.verify()
        with self.assertRaises(SystemExit):
            self.verify('patched')
        self.location(self.warning, 13, 9, "Local variable 'x' declared without initialization here.")
        self.verify('patched')

    def test_extra_legacy_diagnostic_is_an_error(self):
        self.add(9, 'error', 'legacyUninitvar')
        with self.assertRaises(SystemExit):
            self.verify()

    def test_wrong_condition_column(self):
        self.warning.findall('location')[1].set('column', '8')
        with self.assertRaises(SystemExit):
            self.verify()

    def test_wrong_symbol(self):
        self.warning.find('symbol').text = 'y'
        with self.assertRaises(SystemExit):
            self.verify()


class ValueFlow(unittest.TestCase):
    def verify(self, output):
        return checks.check_flow('File nested_fixed.cpp\n' + output, 'nested_fixed.cpp',
                                 13, 'possible', ('1', '0', '2'))

    def test_later_variable_does_not_replace_the_return_value(self):
        values = self.verify('Line 13\n  x possible {2,0,1}\nLine 17\n  x always 99')
        self.assertEqual(values, '{2,0,1}')

    def test_wrong_or_missing_return_record_cannot_use_later_values(self):
        for row in ('', 'x always {1,0,2}', 'x possible {1,2}', 'x possible {1,0,2,9}',
                    'x possible {1,0,2,2}', 'x possible {1,0,2}\n  x always 99'):
            with self.subTest(row=row), self.assertRaises(SystemExit):
                self.verify(f'Line 13\n  {row}\nLine 17\n  x possible {{1,0,2}}')


if __name__ == '__main__':
    unittest.main()
