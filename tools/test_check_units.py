"""tools/test_check_units.py —— check_units 单位宏检查测试。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools import check_units


def _write(tmp: Path, text: str) -> Path:
    p = tmp / "t.tex"
    p.write_text(text, encoding="utf-8")
    return p


class TestCheckUnits(unittest.TestCase):
    def test_defined_ok(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "速度 $2\\Ums$，质量 $3\\Ukg$。")
            errs, _ = check_units.check_file(tex, {"Ums", "Ukg"})
            self.assertEqual(errs, [])

    def test_undefined_macro(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "速度 $2\\Uks$。")
            errs, _ = check_units.check_file(tex, {"Ums"})
            self.assertTrue(any("Uks" in e for e in errs))

    def test_suggest_bare_unit(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "速度 10 m/s。")
            _, warns = check_units.check_file(tex, {"Ums"}, suggest=True)
            self.assertTrue(any("Ums" in w for w in warns))

    def test_comment_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "% \\Uks 注释里不算\n速度 $2\\Ums$。")
            errs, _ = check_units.check_file(tex, {"Ums"})
            self.assertEqual(errs, [])

    def test_redundant_spacing_detected(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "速度 $20\\ \\Um$，$10\\,\\Ums$，$5\\Umsq$。")
            errs, _ = check_units.check_file(tex, {"Um", "Ums", "Umsq"})
            self.assertEqual(len(errs), 2)
            self.assertTrue(all("多余空格" in e for e in errs))

    def test_redundant_spacing_ignored_for_opt_a_and_udU(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(
                Path(d),
                "不占用空格：$5\\Um[a]$、$30\\Udu$、$5\\ \\Um[a]$、$30\\ \\Udu$。",
            )
            errs, _ = check_units.check_file(tex, {"Um", "Udu"})
            self.assertEqual(errs, [])

    def test_redundant_spacing_in_comment_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "速度 $2\\Ums$。 % 示例 $20\\ \\Um$ 不算")
            errs, _ = check_units.check_file(tex, {"Um", "Ums"})
            self.assertEqual(errs, [])

    def test_fix_redundant_spacing(self):
        text = (
            "$20\\ \\Um$，$10\\,\\Ums$，$1\\quad\\UN$，$2\\ \\ \\Umsq$，$3~\\Ukg$，$4\\enskip\\UO$\r\n"
            "$5\\Um[a]$、$30\\Udu$、$1\\ \\Udu$。% $9\\ \\Um$ 注释\r\n"
        )
        fixed, n = check_units.fix_redundant_spacing(text)
        self.assertEqual(n, 6)
        self.assertEqual(
            fixed,
            "$20\\Um$，$10\\Ums$，$1\\UN$，$2\\Umsq$，$3\\Ukg$，$4\\UO$\r\n"
            "$5\\Um[a]$、$30\\Udu$、$1\\ \\Udu$。% $9\\ \\Um$ 注释\r\n",
        )

    def test_spaced_macros_excludes_no_space_defaults(self):
        spaced = check_units.spaced_macros()
        self.assertIn("Ums", spaced)
        self.assertIn("UdC", spaced)
        self.assertNotIn("Udu", spaced)
        self.assertNotIn("Uspace", spaced)


if __name__ == "__main__":
    unittest.main()
