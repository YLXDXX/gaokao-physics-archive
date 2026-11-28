"""tools/test_check_batch_totals.py —— 年度批次分值/同号合并审查测试。"""
from __future__ import annotations

import unittest

from tools import check_batch_totals as c


def tex(*items):
    """items: (number, score) 对。"""
    parts = []
    for n, s in items:
        parts.append(
            f"\\item\n%% number: {n}\n%% score: {s}\n%% body:\n题干\n")
    return "\\begin{enumerate}\n" + "".join(parts) + "\\end{enumerate}\n"


class BatchTotalsTest(unittest.TestCase):
    def test_merged_ok(self):
        # Q13 合并：JSON 5+10，末条 _mergedScore=15，tex=15
        js = [
            {"number": 1, "score": 6},
            {"number": 13, "score": 5},
            {"number": 13, "score": 10, "_mergedScore": 15},
        ]
        r = c.analyze(tex((1, 6), (13, 15)), js)
        self.assertEqual(r["raw_sum"], 21)
        self.assertEqual(r["issues"], [])
        self.assertEqual(r["warnings"], [])
        self.assertEqual(r["merged"], [{"number": 13, "tex": 15, "sum": 15,
                                        "merged": 15, "n": 2}])

    def test_tex_uses_last_score(self):
        # 常见错误：tex 用末条 10 分，而不是合计 15
        js = [
            {"number": 13, "score": 5},
            {"number": 13, "score": 10, "_mergedScore": 15},
        ]
        r = c.analyze(tex((13, 10)), js)
        self.assertTrue(any("tex score=10" in s for s in r["issues"]))

    def test_missing_merged_score_is_warning(self):
        js = [{"number": 13, "score": 5}, {"number": 13, "score": 10}]
        r = c.analyze(tex((13, 15)), js)
        self.assertEqual(r["issues"], [])
        self.assertTrue(any("未标 _mergedScore" in s for s in r["warnings"]))

    def test_merged_score_mismatch(self):
        js = [{"number": 13, "score": 5}, {"number": 13, "score": 10,
                                           "_mergedScore": 12}]
        r = c.analyze(tex((13, 12)), js)
        self.assertTrue(any("_mergedScore=12" in s and "合计 15" in s
                            for s in r["issues"]))

    def test_elective_detected(self):
        text = "（二）选考题（共12分。请考生从2道题中任选一题作答）\n" + \
            tex((15, 12), (16, 12))
        r = c.analyze(text, [])
        self.assertTrue(r["elective"])
        self.assertEqual(r["raw_sum"], 24)

    def test_no_json(self):
        r = c.analyze(tex((1, 100)), None)
        self.assertEqual(r["items"], 1)
        self.assertEqual(r["merged"], [])


if __name__ == "__main__":
    unittest.main()
