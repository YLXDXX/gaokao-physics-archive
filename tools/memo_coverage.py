#!/usr/bin/env python3
"""memo_coverage.py —— 统计 \\memoanswer 占位并检查他源答案册是否含【解析】。

用途：批次交叉校对前先判断“缺详解”是真缺，还是本仓库材料缺而他源答案册有解析。
用法：
    python3 tools/memo_coverage.py 2015
    python3 tools/memo_coverage.py 2015/上海 2015/江苏理综 --only-placeholders
    python3 tools/memo_coverage.py 2015 --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "试卷"
SRC = ROOT / "交叉校对" / "材料"
PLACEHOLDER = "本题原卷及材料中未提供详解"


def count_analysis(text: str) -> int:
    """答案册文本中【解析】的出现次数（近似覆盖题数）。"""
    return len(re.findall(r"【解析】", text))


def source_paths(year: str, region: str) -> list[tuple[str, Path]]:
    return [
        ("朱答案", SRC / "1978-2024" / year / f"{year}_{region}_答案" / "merged.md"),
        ("刘", SRC / "1978-2026" / year / f"{year}_{region}" / "merged.md"),
        ("天利答案", SRC / "2025-2026" / year / f"{year}_{region}_答案" / "merged.md"),
        ("哈尔滨六中答案", SRC / "1952-1999" / year / f"{year}_{region}_答案" / "merged.md"),
        # deekur 扫描合订含“解/答案/评分标准”，但通常无【解析】标记，analysis_count 仅供参考。
        ("deekur扫描合订", SRC / "1952-1965" / year / f"{year}_{region}" / "merged.md"),
    ]


def expand_units(args: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for a in args:
        if "/" in a:
            y, r = a.split("/", 1)
            out.append((y, r))
        elif re.fullmatch(r"\d{4}", a):
            for p in sorted((PAPERS / a).iterdir()):
                if p.is_dir() and (p / f"{p.name}.tex").exists():
                    out.append((a, p.name))
        else:
            sys.exit(f"[memo] 无法识别：{a!r}（用 2015 或 2015/上海）")
    return out


def analyze(year: str, region: str) -> dict:
    tex = PAPERS / year / region / f"{region}.tex"
    text = tex.read_text(encoding="utf-8") if tex.exists() else ""
    sources = []
    for label, p in source_paths(year, region):
        if p.exists():
            sources.append({
                "label": label,
                "path": str(p.relative_to(ROOT)),
                "analysis_count": count_analysis(p.read_text(encoding="utf-8")),
            })
    return {"unit": f"{year}/{region}", "placeholders": text.count(PLACEHOLDER),
            "sources": sources}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="统计 \\memoanswer 占位与他源【解析】覆盖")
    ap.add_argument("units", nargs="+", help="年份（2015）或卷（2015/上海）")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--only-placeholders", action="store_true")
    a = ap.parse_args(argv)
    rows = [analyze(y, r) for y, r in expand_units(a.units)]
    if a.only_placeholders:
        rows = [x for x in rows if x["placeholders"] > 0]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    for x in rows:
        srcs = "; ".join(f"{s['label']}={s['analysis_count']}" for s in x["sources"]) or "无他源答案册"
        if x["placeholders"] == 0:
            tip = "无需补"
        elif any(s["analysis_count"] > 0 for s in x["sources"]):
            tip = "可从朱/刘补全，勿臆造"
        else:
            tip = "全源无解析，保留占位"
        print(f"{x['unit']}\tplaceholders={x['placeholders']}\t{srcs}\t-> {tip}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
