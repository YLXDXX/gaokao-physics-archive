"""tools/test_check_layout_cmds.py —— check_layout_cmds 版面微调命令检查测试。"""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tools import check_layout_cmds


def _write(tmp: Path, text: str) -> Path:
    p = tmp / "t.tex"
    p.write_text(text, encoding="utf-8")
    return p


class TestCheckLayoutCmds(unittest.TestCase):
    def test_student_commands_ok(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "\\Snewpage\n\\Svfill\n\\Svfil\n\\Shfill\n\\Shfil\n")
            self.assertEqual(check_layout_cmds.scan(tex), [])

    def test_raw_commands_detected(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "\\newpage\n\\clearpage\n\\vfill\n\\vfil\n\\hfil\n")
            hits = check_layout_cmds.scan(tex)
            self.assertEqual(
                [(n, kind) for _, n, kind in hits],
                [("newpage", "raw"), ("clearpage", "raw"),
                 ("vfill", "raw"), ("vfil", "raw"), ("hfil", "raw")],
            )

    def test_hfill_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "A \\hfill B\n")
            self.assertEqual(check_layout_cmds.scan(tex), [])

    def test_legacy_commands_detected(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "\\gknewpage\n\\gkvfill\n\\gkvfil\n\\gkhfill\n\\gkhfil\n")
            hits = check_layout_cmds.scan(tex)
            self.assertEqual(
                [(n, kind) for _, n, kind in hits],
                [("gknewpage", "legacy"), ("gkvfill", "legacy"),
                 ("gkvfil", "legacy"), ("gkhfill", "legacy"),
                 ("gkhfil", "legacy")],
            )

    def test_comments_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            tex = _write(Path(d), "% \\newpage \\gknewpage\n\\Snewpage\n")
            self.assertEqual(check_layout_cmds.scan(tex), [])

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            bad = _write(Path(d), "\\gknewpage\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(check_layout_cmds.main([str(bad)]), 1)
            self.assertIn("gknewpage", out.getvalue())

            good = Path(d) / "good.tex"
            good.write_text("\\Snewpage\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_layout_cmds.main([str(good)]), 0)


if __name__ == "__main__":
    unittest.main()
