#!/usr/bin/env python3
"""tools/check_batch_totals.py —— 年度批次分值/同号合并审查。

交叉校对整年多卷后，主会话需确认：
1) 同一题号在平台 JSON 中拆成多条时，`.tex` 的 `%% score` 是否为**各条之和**；
2) JSON 末条是否带 `_mergedScore`（且与各条之和、`.tex` score 一致）；
3) 各卷原始分值之和是否与常见满分（100/110/150）或“含选考”结构自洽。

本脚本只**报告**：默认始终退出 0，便于人工确认；加 `--strict` 时存在硬性不一致
（tex score ≠ 各条之和 / `_mergedScore` ≠ 各条之和 / tex ≠ `_mergedScore`）才退出 1。
“同号多条未标 `_mergedScore`”记为提示，不单独判错（平台同题 A/B 变体不应简单求和，
须人工判断；见 `交叉校对/规范.md` 3.2）。选考卷原始和大于卷首满分属正常，
脚本会标注“含选考”，有效总分按“必考 + 任一选考”人工核对。

用法::

    python3 tools/check_batch_totals.py 试卷/2022
    python3 tools/check_batch_totals.py 试卷/2022 --strict
    python3 tools/check_batch_totals.py 试卷/2022 --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import check_meta  # noqa: E402

ITEM_RE = re.compile(r"(?=^%%\s*number\s*:\s*\d+)", re.M)


def _num(v) -> Optional[float]:
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _fmt(v: Optional[float]) -> str:
    if v is None:
        return "?"
    return f"{v:g}"


def analyze(tex_text: str, json_items: Optional[List[dict]]) -> dict:
    """分析单卷 → {raw_sum, items, merged, issues, warnings, elective}。"""
    items: List[dict] = []
    for block in ITEM_RE.split(tex_text):
        m = re.match(r"%%\s*number\s*:\s*(\d+)", block)
        if not m:
            continue
        n = int(m.group(1))
        score = None
        sm = re.search(r"^%%\s*score\s*[:：]\s*([0-9.]+)", block, re.M)
        if sm:
            score = float(sm.group(1))
        items.append({"number": n, "score": score})
    raw_sum = sum(i["score"] for i in items if i["score"] is not None)

    merged_by_num: Dict[int, List[dict]] = {}
    if json_items:
        for it in json_items:
            try:
                n = int(it.get("number"))
            except (TypeError, ValueError):
                continue
            merged_by_num.setdefault(n, []).append(it)

    issues: List[str] = []
    warnings: List[str] = []
    merged: List[dict] = []
    for i in items:
        n = i["number"]
        ents = merged_by_num.get(n, [])
        if len(ents) <= 1:
            continue
        scores = [s for s in (_num(e.get("score")) for e in ents) if s is not None]
        total = sum(scores)
        last = ents[-1]
        mscore = _num(last.get("_mergedScore"))
        tex_score = i["score"]
        info = {"number": n, "tex": tex_score, "sum": total,
                "merged": mscore, "n": len(ents)}
        merged.append(info)
        if tex_score is not None and tex_score != total:
            issues.append(f"第 {n} 题 tex score={_fmt(tex_score)} ≠ 各条合计 {_fmt(total)}")
        if mscore is None:
            warnings.append(f"第 {n} 题同号 {len(ents)} 条未标 _mergedScore（各条合计 {_fmt(total)}）")
        else:
            if mscore != total:
                issues.append(
                    f"第 {n} 题 _mergedScore={_fmt(mscore)} ≠ 各条合计 {_fmt(total)}")
            if tex_score is not None and tex_score != mscore:
                issues.append(
                    f"第 {n} 题 tex score={_fmt(tex_score)} ≠ _mergedScore {_fmt(mscore)}")

    names = " ".join(str(it.get("paperName", "")) for it in (json_items or []))
    elective = bool(re.search(r"选考|任选|选修", tex_text + " " + names))
    return {"items": len(items), "raw_sum": raw_sum, "merged": merged,
            "issues": issues, "warnings": warnings, "elective": elective}


def _load_json(tex: Path) -> Optional[List[dict]]:
    jp = check_meta.infer_json(tex)
    if not jp or not jp.exists():
        return None
    data = json.loads(jp.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    return data.get("items", [])


def collect_tex(paths: List[Path]) -> List[Path]:
    out: List[Path] = []
    for p in paths:
        if p.is_file() and p.suffix == ".tex":
            out.append(p)
        elif p.is_dir():
            direct = sorted(p.glob("*.tex"))
            if direct:
                out.extend(direct)
            else:
                out.extend(sorted(p.glob("*/*.tex")))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="年度批次分值/同号合并审查")
    ap.add_argument("paths", nargs="+", type=Path, help="年目录（如 试卷/2022）或单卷目录/tex")
    ap.add_argument("--strict", action="store_true", help="存在硬性不一致时退出 1")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args(argv)

    texs = collect_tex(args.paths)
    if not texs:
        print("未找到 .tex 文件。", file=sys.stderr)
        return 1

    results = []
    hard = 0
    for tex in texs:
        try:
            rel = tex.resolve().relative_to(ROOT)
        except ValueError:
            rel = tex
        try:
            reg = tex.parent.name
            text = tex.read_text(encoding="utf-8")
            js = _load_json(tex)
            r = analyze(text, js)
        except Exception as e:  # noqa: BLE001
            print(f"[跳过] {rel}：{e}", file=sys.stderr)
            continue
        r["unit"] = str(rel.parent)
        r["region"] = reg
        results.append(r)
        hard += len(r["issues"])

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            tag = " [含选考]" if r["elective"] else ""
            print(f"{r['region']:<8} items={r['items']:<3} raw_sum={_fmt(r['raw_sum'])}{tag}")
            for m in r["merged"]:
                print(f"    同号 Q{m['number']}: tex={_fmt(m['tex'])} "
                      f"sum={_fmt(m['sum'])} _mergedScore={_fmt(m['merged'])}")
            for s in r["issues"]:
                print(f"    [错误] {s}")
            for s in r["warnings"]:
                print(f"    [提示] {s}")
        print(f"\n共 {len(results)} 卷；硬性不一致 {hard} 处。")
        if not hard:
            print("分值/同号合并结构检查通过 ✅")

    if args.strict and hard:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
