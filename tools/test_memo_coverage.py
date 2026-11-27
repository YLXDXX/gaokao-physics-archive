"""tools/test_memo_coverage.py —— 缺详解覆盖统计纯函数测试。"""
from __future__ import annotations

import unittest

from tools import memo_coverage as m


class TestMemoCoverage(unittest.TestCase):
    def test_count_analysis(self):
        self.assertEqual(m.count_analysis("14.【解析】…\n15.【解析】…"), 2)
        self.assertEqual(m.count_analysis("仅有答案，无解析"), 0)

    def test_source_paths_contains_zhu_and_liu(self):
        labels = [x[0] for x in m.source_paths("2015", "上海")]
        self.assertIn("朱答案", labels)
        self.assertIn("刘", labels)


if __name__ == "__main__":
    unittest.main()
