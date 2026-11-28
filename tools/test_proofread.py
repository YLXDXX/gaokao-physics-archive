"""tools/test_proofread.py —— 交叉校对基础设施的纯函数测试。"""
from __future__ import annotations

import unittest

from tools import proofread as p


class TestCleanToken(unittest.TestCase):
    def test_zhu_paper_and_answer(self):
        self.assertEqual(p.clean_token("1978年全国卷物理"), (1978, "全国", False))
        self.assertEqual(p.clean_token("1978年全国卷物理答案"), (1978, "全国", True))
        self.assertEqual(p.clean_token("2003年全国旧课程卷理综物理"), (2003, "全国旧课程理综", False))
        self.assertEqual(p.clean_token("2005年北京春招卷物理"), (2005, "北京春招", False))
        self.assertEqual(p.clean_token("2015年浙江10月卷物理"), (2015, "10月浙江", False))

    def test_liu_noise(self):
        self.assertEqual(p.clean_token("293号2024年北京卷物理（教师版）"), (2024, "北京", False))
        self.assertEqual(p.clean_token("294号 2024年高考广东卷物理真题（教师版）"), (2024, "广东", False))
        self.assertEqual(p.clean_token("357号2026年河南卷（教师版）.docx"), (2026, "河南", False))
        self.assertEqual(p.clean_token("290号_2023年海南卷物理教师版"), (2023, "海南", False))
        self.assertEqual(p.clean_token("2007年全国1－卷教师版"), (2007, "全国1", False))
        self.assertEqual(p.clean_token("2015年福建卷物理+(教师版)"), (2015, "福建", False))

    def test_hrb_1950s(self):
        self.assertEqual(p.clean_token("1952年全国卷物理试题"), (1952, "全国", False))
        self.assertEqual(p.clean_token("1952年全国卷物理答案"), (1952, "全国", True))
        self.assertEqual(p.clean_token("1986年上海高考物理试题"), (1986, "上海", False))

    def test_deekur_1958(self):
        self.assertEqual(p.clean_token("1958_上海"), (1958, "上海", False))
        self.assertEqual(p.clean_token("1958_北京"), (1958, "北京", False))

    def test_reorder_month_zhejiang(self):
        self.assertEqual(p.clean_token("2025浙江6月（教师版)二校"), (2025, "6月浙江", False))
        self.assertEqual(p.clean_token("2026年1月浙江"), (2026, "1月浙江", False))


class TestMatchToken(unittest.TestCase):
    def test_exact(self):
        region, conf, note = p.match_token("辽宁", 2024, {"辽宁", "北京"}, {})
        self.assertEqual((region, conf, note), ("辽宁", "exact", ""))

    def test_alias_and_year_priority(self):
        ov = {"aliases": {"*": {"黑吉辽": "黑吉辽内"},
                          "2024": {"黑吉辽": {"region": "辽宁", "confidence": "alias",
                                             "note": "同卷"}}}}
        region, conf, note = p.match_token("黑吉辽", 2024, {"辽宁", "黑吉辽内"}, ov)
        self.assertEqual(region, "辽宁")
        self.assertEqual(conf, "alias")
        self.assertIn("同卷", note)
        region, conf, _ = p.match_token("黑吉辽", 2025, {"辽宁", "黑吉辽内"}, ov)
        self.assertEqual((region, conf), ("黑吉辽内", "alias"))

    def test_explicit_null_is_source_only(self):
        ov = {"aliases": {"2003": {"全国旧课程": {"region": None,
                                                 "confidence": "uncertain",
                                                 "note": "未收"}}}}
        region, conf, note = p.match_token("全国旧课程", 2003, {"全国理综旧课程"}, ov)
        self.assertIsNone(region)
        self.assertEqual(conf, "source-only")
        self.assertIn("未收", note)

    def test_fuzzy_marks_uncertain(self):
        region, conf, note = p.match_token("全国旧课程", 2003, {"全国理综旧课程"}, {})
        self.assertEqual(conf, "fuzzy")
        self.assertEqual(region, "全国理综旧课程")
        self.assertTrue(note)


class TestAnomalyParsing(unittest.TestCase):
    def test_open_and_resolved_for_region(self):
        text = """## 待人工核验
| 地区 | 题号 | 类别 | 问题 | 处理建议 | 状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 辽宁 | 5 | 缺图 | 第 5 题缺图 | 补图 | 待人工核验 |
| 北京 | 1 | 文字 | 其它卷 | 忽略 | 待处理 |

## 已解决
| 地区 | 题号 | 类别 | 问题 | 处理建议 | 状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 辽宁 | 3 | 公式 | 分式误写 | 已改 \\frac | 已解决 |
| 辽宁 | 4 | 单位 | 裸单位 | 已用 PhyUnit | 已解决 |
"""
        items, resolved = p.parse_anomaly_text(text, "辽宁")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["number"], "5")
        self.assertEqual(items[0]["status"], "待人工核验")
        self.assertEqual(resolved, 2)


class TestNamingAndTable(unittest.TestCase):
    def test_normalized_name(self):
        self.assertEqual(p._normalized_name(2024, "辽宁", False), "2024_辽宁.pdf")
        self.assertEqual(p._normalized_name(2024, "辽宁", True), "2024_辽宁_答案.pdf")
        self.assertEqual(p._normalized_name(2024, "a/b", False), "2024_a_b.pdf")

    def test_collapse_label_notes(self):
        note = "朱玉亮：同一套；刘芳：同一套；刘芳：其它"
        self.assertEqual(p._collapse_label_notes(note), "朱玉亮/刘芳：同一套；刘芳：其它")

    def test_available(self):
        self.assertEqual(p._available({}), "无")
        self.assertEqual(p._available({"zhu": {}}), "朱")
        self.assertEqual(p._available({"zhu": {}, "liu": {}}), "朱+刘")
        self.assertEqual(p._available({"tian": {}, "zhu": {}, "liu": {}}), "天+朱+刘")
        self.assertEqual(p._available({"hrb": {}}), "哈")
        self.assertEqual(p._available({"liu": {}, "hrb": {}}), "刘+哈")
        self.assertEqual(p._available({"hrb": {}, "deekur": {}}), "哈+扫")


if __name__ == "__main__":
    unittest.main()


class TestSourcePairCheck(unittest.TestCase):
    def test_extract_source_year(self):
        self.assertEqual(p.extract_source_year("2025年普通高中学业水平选择性考试（广东卷）"), 2025)
        self.assertEqual(p.extract_source_year("答案详解\n2024 年普通高中学业水平选择性考试（广东卷）"), 2024)
        self.assertIsNone(p.extract_source_year("无年份"))

    def test_answer_year_mismatch(self):
        result = p.classify_source_pair(2025, "2025年广东卷", "2024年广东卷答案")
        self.assertIsNotNone(result)
        self.assertEqual(result[0], "answer-year")

    def test_paper_year_mismatch(self):
        result = p.classify_source_pair(2025, "2024年广东卷", "2025年广东卷答案")
        self.assertIsNotNone(result)
        self.assertEqual(result[0], "paper-year")

    def test_pair_year_mismatch(self):
        result = p.classify_source_pair(2025, "2024年广东卷", "2023年广东卷答案")
        self.assertIsNotNone(result)
        self.assertIn(result[0], ("answer-year", "paper-year"))

    def test_ok(self):
        self.assertIsNone(p.classify_source_pair(2025, "2025年广东卷", "2025年广东卷答案"))

    def test_missing_year_is_not_error(self):
        self.assertIsNone(p.classify_source_pair(2025, "某年广东卷", "某年广东卷答案"))


class TestCombinedSourceCheck(unittest.TestCase):
    def test_single_bad_tag_is_ignored(self):
        text = "（2001·安徽·14）……（2011·安徽·15）……（2011·安徽·16）"
        self.assertIsNone(p.classify_combined_source(2011, text))

    def test_whole_book_mismatch(self):
        text = "2018 年普通高等学校招生全国统一考试（江苏卷）\n（2018·江苏·1）……（2018·江苏·2）……（2018·江苏·3）"
        result = p.classify_combined_source(2011, text)
        self.assertIsNotNone(result)
        self.assertEqual(result[0], "question-year")

    def test_title_typo_but_questions_match(self):
        text = "2025 年甘肃省普通高等学校招生统一考试\n（2026·甘肃·1）……（2026·甘肃·2）"
        self.assertIsNone(p.classify_combined_source(2026, text))


class TestSupplementBooklet(unittest.TestCase):
    def test_previous_year_plus_supplement_is_ok(self):
        answer = "2024 年广东卷答案……\n赠2 2025年普通高中学业水平选择性考试（广东卷）"
        self.assertIsNone(p.classify_source_pair(2025, "2025年广东卷", answer))

    def test_previous_year_only_is_error(self):
        answer = "2024 年广东卷答案……"
        result = p.classify_source_pair(2025, "2025年广东卷", answer)
        self.assertIsNotNone(result)
        self.assertEqual(result[0], "answer-year")


class TestSourceContentCheck(unittest.TestCase):
    def test_parse_key_text(self):
        seq = p._parse_key_text("答案速查\n1—5 ABDCA 6—10 BDACB 11 A")
        self.assertEqual([seq[i] for i in sorted(seq)], list("ABDCABDACBA"))

    def test_title_head_ignores_body_mentions(self):
        text = ("---\ntitle: 2026_四川_答案\n---\n# 主数据源\n\n参考答案\n\n"
                "1.C 动量 真题互鉴 本题与2025年河南卷第3题相似\n")
        head = p._title_head(text)
        self.assertNotIn("河南", head)
        self.assertEqual(p._title_region_tokens(text, {"河南", "四川"}), [])

    def test_title_region_mismatch(self):
        text = "# 2026年普通高中学业水平选择性考试（海南卷）\n\n参考答案\n"
        known = {"海南", "福建"}
        hits = p._title_region_tokens(text, known)
        self.assertIn("海南", hits)
        self.assertFalse(p._region_compatible("海南", "福建", 2026, {}, "福建"))
        self.assertTrue(p._region_compatible("福建", "福建", 2026, {}, "福建"))

    def test_title_region_combined_token(self):
        text = "# 2026年普通高等学校招生选择性考试（辽吉黑内蒙古卷）\n"
        hits = p._title_region_tokens(text, {"内蒙古", "黑吉辽"})
        self.assertIn("内蒙古", hits)
        self.assertTrue(p._region_compatible("内蒙古", "黑吉辽", 2026, {}, "辽吉黑蒙"))

    def test_national_variant(self):
        self.assertTrue(p._national_variant_compatible("全国Ⅰ", "全国理综Ⅰ"))
        self.assertTrue(p._national_variant_compatible("新课标Ⅱ", "全国课标Ⅱ"))
        self.assertFalse(p._national_variant_compatible("全国Ⅰ", "全国理综Ⅱ"))

    def test_best_key_match(self):
        repo = {1: "A", 2: "B", 3: "D", 4: "C", 5: "A"}
        src = {14: "A", 15: "B", 16: "D", 17: "C", 18: "A"}
        hit, total, off, rv, sv = p._best_key_match(repo, src)
        self.assertEqual((hit, total, off), (5, 5, 0))
        self.assertEqual("".join(rv), "ABDCA")
        self.assertEqual("".join(sv), "ABDCA")

    def test_parse_inline_answers(self):
        text = ("1. D【解析】……\n2. D【解析】……\n"
                "10. AC【解析】……\n11. C【解析】……\n")
        seq = p._parse_inline_answers(text)
        self.assertEqual(seq, {1: "D", 2: "D", 10: "AC", 11: "C"})
