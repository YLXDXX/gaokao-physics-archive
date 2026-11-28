#!/usr/bin/env python3
"""tools/proofread.py —— 交叉校对基础设施（他源成品 PDF ↔ 本仓库试卷）

本脚本只做「基础设施」：扫描、映射、规范化重命名、生成交叉校对表、校验。
不改动任何 `试卷/` 下的 LaTeX 内容。

数据源（均在本地、Git 忽略的 `ProofreadPDF/`，见 `.gitignore`）：
- `tian`：天利 38 套，2025–2026，试卷与答案分离（`<年>_<地区>.pdf` +
  `<年>_<地区>_答案.pdf`），出版物源，部分为矢量配图，准确率最高。
- `zhu`：朱玉亮《1978 年至今 高考物理真题分类全汇编》，1978–2024，
  试卷与答案分离（`<年>_<地区>.pdf` + `<年>_<地区>_答案.pdf`），出版物矢量源。
- `liu`：刘芳项目，1978–2026，教师版合订（`<年>_<地区>.pdf`），含简略答案、无详解。
- `hrb`：哈尔滨六中助学网，1952–1999，试卷与答案分离，精校精排、配图清晰。
- `deekur`：deekur/gaokaophysics 扫描版，1952–1965，扫描合订（试卷+答案/解答），
  文字/答案精确度高、图片清晰度较差；含 1958 上海/北京/河北，缺 1954 答案。
冲突裁定优先级：天利 > 朱玉亮 > 刘芳 > 哈尔滨六中 > deekur > 本仓库现有材料
（**仅在确认同卷后成立**；可用 `source-content-check` 预检异卷/复原版/错置答案册）；详见 `交叉校对/规范.md`。

命令：
    python3 tools/proofread.py plan               # 扫描 → 交叉校对/mapping.json
    python3 tools/proofread.py rename [--apply|--revert]  # 源树内规范化重命名 / 回滚
    python3 tools/proofread.py table [--check]    # 生成 交叉校对/交叉校对表.md
    python3 tools/proofread.py check              # 校验 mapping/源文件/仓库卷/status
    python3 tools/proofread.py source-check       # 检查源试卷/答案年份错配
    python3 tools/proofread.py source-content-check  # 检查同地区异卷/复原版/答案速查错配
    python3 tools/proofread.py show 2024/辽宁      # 查看源文件、状态、源 JSON 与未闭合异常
    python3 tools/proofread.py tokens             # 打印解析出的年份/地区 token（调试）

约束：所有路径相对仓库根；临时产物只写 `/tmp/opencode/`（本脚本不写临时文件）。
"""
from __future__ import annotations

import argparse
import datetime as _dt
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROOF_DIR = ROOT / "交叉校对"
MAPPING = PROOF_DIR / "mapping.json"
OVERRIDES = PROOF_DIR / "overrides.json"
STATUS = PROOF_DIR / "status.json"
RENAME_MANIFEST = PROOF_DIR / "rename_manifest.json"
TABLE = PROOF_DIR / "交叉校对表.md"
PAPERS = ROOT / "试卷"
SOURCE_ROOT = ROOT / "ProofreadPDF"
ANOMALY_DIR = ROOT / "异常记录"

SOURCES = {
    "tian": {
        "root": "ProofreadPDF/2025-2026",
        "label": "天利38套",
        "range": "2025–2026",
        "layout": "split",  # 试卷、答案分离
    },
    "zhu": {
        "root": "ProofreadPDF/1978-2024",
        "label": "朱玉亮",
        "range": "1978–2024",
        "layout": "split",  # 试卷、答案分离
    },
    "liu": {
        "root": "ProofreadPDF/1978-2026",
        "label": "刘芳",
        "range": "1978–2026",
        "layout": "combined",  # 教师版合订
    },
    "hrb": {
        "root": "ProofreadPDF/1952-1999",
        "label": "哈尔滨六中",
        "range": "1952–1999",
        "layout": "split",  # 试卷、答案分离
    },
    "deekur": {
        "root": "ProofreadPDF/1952-1965",
        "label": "deekur扫描版",
        "range": "1952–1965",
        "layout": "combined",  # 扫描合订：试卷+答案/解答
        "kind_label": "扫描合订",
    },
}

# 常用状态（可在 status.json 中覆盖，取值见规范）
STATUS_VALUES = ["未开始", "素材就绪", "校对中", "已完成", "待人工核验", "无源"]
CONFIDENCE_LABEL = {
    "exact": "精确",
    "alias": "别名",
    "uncertain": "待确认",
    "fuzzy": "模糊",
    "manual": "人工",
    "source-only": "仅源",
    "repo-only": "仅仓库",
}



# ---------------------------------------------------------------------------
# 基础 I/O
# ---------------------------------------------------------------------------
def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(f"[proofread] JSON 解析失败：{path}: {exc}")


def _save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _today() -> str:
    return _dt.date.today().isoformat()


def _join_notes(*parts: str) -> str:
    seen: list[str] = []
    for part in parts:
        for item in (part or "").split("；"):
            item = item.strip()
            if item and item not in seen:
                seen.append(item)
    return "；".join(seen)


# ---------------------------------------------------------------------------
# 试卷（本仓库）扫描
# ---------------------------------------------------------------------------
def scan_repo_sets() -> dict[tuple[int, str], dict]:
    """返回 {(year, region): {"year","region","path","tex"}}。"""
    sets: dict[tuple[int, str], dict] = {}
    if not PAPERS.is_dir():
        return sets
    for ydir in sorted(PAPERS.iterdir()):
        if not ydir.is_dir() or not ydir.name.isdigit():
            continue
        year = int(ydir.name)
        for rdir in sorted(ydir.iterdir()):
            if not rdir.is_dir() or rdir.name == "README.md":
                continue
            tex = rdir / f"{rdir.name}.tex"
            if not tex.exists():
                continue
            sets[(year, rdir.name)] = {
                "year": year,
                "region": rdir.name,
                "path": _rel(rdir),
                "tex": _rel(tex),
            }
    return sets


# ---------------------------------------------------------------------------
# 源 PDF 文件名解析
# ---------------------------------------------------------------------------
_NOISE = ["教师版", "网络回忆版", "二校", "李景雪", "高考", "真题", "docx", "试题", "题", "省"]
_BRACKETS = str.maketrans({"（": "", "）": "", "(": "", ")": "", "、": "",
                           "-": "", "—": "", "－": "", "–": "", "+": "", "＋": "",
                           "_": "", " ": "", "\u3000": ""})


def clean_token(stem: str) -> tuple[int | None, str, bool]:
    """由源文件名（去扩展名）解析出 (year, token, is_answer)。

    token 已去掉年份、题号前缀、教师版/二校等噪声，以及「物理」「卷」等通用词；
    ``浙江6月`` 会规范为 ``6月浙江``。
    """
    s = stem.strip().replace("_", "")
    s = re.sub(r"^\s*\d+\s*号\s*", "", s)
    m = re.match(r"^\s*(\d{4})\s*年?", s)
    year = int(m.group(1)) if m else None
    if m:
        s = s[m.end():]
    is_answer = "答案" in s
    s = s.replace("答案", "")
    s = s.replace(".docx", "")
    for w in _NOISE:
        s = s.replace(w, "")
    # 去掉仅作标记的 (1)/(2) 之类
    s = re.sub(r"[（(]\s*\d+\s*[)）]", "", s)
    s = s.translate(_BRACKETS)
    s = s.replace("物理", "").replace("卷", "")
    s = re.sub(r"^浙江(\d+月)$", r"\1浙江", s)
    s = s.strip()
    return year, s, is_answer


def _parse_alias_value(value) -> tuple[str | None, str, str]:
    """别名值可为 str（confidence=alias）或对象。返回 (region, confidence, note)。"""
    if isinstance(value, str):
        return value, "alias", ""
    if isinstance(value, dict):
        region = value.get("region")
        conf = value.get("confidence", "alias")
        note = value.get("note", "")
        return region, conf, note
    return None, "alias", ""


def match_token(token: str, year: int, regions: set[str], overrides: dict) -> tuple[str | None, str, str]:
    """把源 token 匹配到本仓库地区名。返回 (region, confidence, note)。"""
    if token in regions:
        return token, "exact", ""

    aliases = overrides.get("aliases", {})
    for scope in (str(year), "*"):
        table = aliases.get(scope, {})
        if token in table:
            region, conf, note = _parse_alias_value(table[token])
            if region and region in regions:
                return region, conf, note
            # 允许显式映射为 None（仅源）
            if region is None:
                return None, "source-only", note
    # 模糊匹配：仅提示，标为待人工确认
    close = difflib.get_close_matches(token, sorted(regions), n=1, cutoff=0.78)
    if close:
        return close[0], "fuzzy", f"自动模糊匹配 {token!r} → {close[0]!r}"
    return None, "source-only", ""


# ---------------------------------------------------------------------------
# 扫描源 PDF → 分组
# ---------------------------------------------------------------------------
def _is_source_dir_ready(source: str) -> bool:
    return (ROOT / SOURCES[source]["root"]).is_dir()


def _rename_index() -> dict[str, dict[str, str]]:
    """{source: {normalized_rel: original_rel}}，用于重命名后仍按原始文件名解析。"""
    manifest = _load_json(RENAME_MANIFEST, {"renames": []})
    idx: dict[str, dict[str, str]] = {}
    for m in manifest.get("renames", []):
        idx.setdefault(m["source"], {})[m["normalized"]] = m["original"]
    return idx


def scan_source_files(source: str) -> dict[tuple[int, str], dict]:
    """返回 {(year, token): {"year","token","paper","answer","files","original"}}。

    `files` / `paper` / `answer` 是**当前**相对源根路径；`original` 是重命名前的
    首个路径（由 `rename_manifest.json` 还原），token 一律按原始文件名解析，
    以保证重命名后仍保留别名/待确认等映射语义。
    """
    cfg = SOURCES[source]
    root = ROOT / cfg["root"]
    groups: dict[tuple[int, str], dict] = {}
    if not root.is_dir():
        return groups
    ren = _rename_index().get(source, {})
    for ydir in sorted(root.iterdir()):
        if not ydir.is_dir() or not ydir.name.isdigit():
            continue
        for pdf in sorted(ydir.glob("*.pdf")):
            rel = pdf.relative_to(root).as_posix()
            orig_rel = ren.get(rel, rel)
            year, token, is_answer = clean_token(Path(orig_rel).stem)
            if year is None:
                year = int(ydir.name)
            if not token:
                token = f"未解析_{Path(orig_rel).stem}"
            key = (year, token)
            g = groups.setdefault(key, {
                "year": year,
                "token": token,
                "paper": None,
                "answer": None,
                "files": [],
                "original": orig_rel,
            })
            g["files"].append(rel)
            if is_answer:
                g["answer"] = g["answer"] or rel
            else:
                g["paper"] = g["paper"] or rel
    return groups


# ---------------------------------------------------------------------------
# 生成映射
# ---------------------------------------------------------------------------
def _normalized_name(year: int, name: str, is_answer: bool) -> str:
    safe = re.sub(r'[\\/:*?"<>|]', "_", name)
    return f"{year}_{safe}{'_答案' if is_answer else ''}.pdf"


def _kind(source: str, group: dict) -> str:
    if SOURCES[source]["layout"] == "combined":
        return SOURCES[source].get("kind_label", "教师版合订")
    if group["paper"] and group["answer"]:
        return "试卷+答案"
    if group["paper"]:
        return "仅试卷"
    if group["answer"]:
        return "仅答案"
    return "—"


def build_mapping() -> dict:
    repo_sets = scan_repo_sets()
    regions_by_year: dict[int, set[str]] = {}
    for (year, region) in repo_sets:
        regions_by_year.setdefault(year, set()).add(region)
    overrides = _load_json(OVERRIDES, {})

    rows: dict[tuple[int, str], dict] = {}
    for (year, region), info in repo_sets.items():
        rows[(year, region)] = {
            "year": year,
            "region": region,
            "repo": info["path"],
            "by_source": {},
            "confidence": "repo-only",
            "note": "",
        }

    source_only: list[dict] = []
    used: dict[tuple[str, int, str], list[str]] = {}

    for source in SOURCES:
        groups = scan_source_files(source)
        for (year, token), group in sorted(groups.items()):
            regions = regions_by_year.get(year, set())
            region, conf, note = match_token(token, year, regions, overrides)
            entry = {
                "token": token,
                "kind": _kind(source, group),
                "confidence": conf,
                "note": note,
                "original": group.get("original") or (group["files"][0] if group["files"] else None),
                "files": group["files"],
                "normalized": {},
            }
            # 明确忽略的源文件；支持全局 token 与按年 "年/token"
            ignored = set(overrides.get("ignore", []))
            if token in ignored or f"{year}/{token}" in ignored:
                continue

            # 规范化命名：已确认（exact/alias/manual）用我们的地区名；
            # 待确认/模糊/仅源用源 token，避免误导。
            use_repo_name = region is not None and conf in ("exact", "alias", "manual")
            name = region if use_repo_name else token
            entry["target_name"] = name
            if group["paper"]:
                entry["normalized"]["paper"] = f"{year}/{_normalized_name(year, name, False)}"
            if group["answer"]:
                entry["normalized"]["answer"] = f"{year}/{_normalized_name(year, name, True)}"

            fnotes = overrides.get("file_notes", {}).get(source, {})
            for norm in entry["normalized"].values():
                if norm and fnotes.get(norm):
                    entry["note"] = _join_notes(entry["note"], fnotes[norm])

            if region is None:
                source_only.append({
                    "year": year,
                    "source": source,
                    "token": token,
                    "original": entry["original"],
                    "files": entry["files"],
                    "normalized_map": entry["normalized"],
                    "normalized": entry["normalized"].get("paper")
                    or entry["normalized"].get("answer"),
                    "kind": entry["kind"],
                    "note": _join_notes(note, entry.get("note", "")) or "本仓库无对应 LaTeX 卷",
                })
                continue

            row = rows.get((year, region))
            if row is None:
                # 理论上不应发生；保留为仅源
                source_only.append({
                    "year": year,
                    "source": source,
                    "token": token,
                    "original": entry["original"],
                    "files": entry["files"],
                    "normalized_map": entry["normalized"],
                    "normalized": entry["normalized"].get("paper")
                    or entry["normalized"].get("answer"),
                    "kind": entry["kind"],
                    "note": _join_notes(note, entry.get("note", "")) or "映射到不存在的仓库卷",
                })
                continue

            used.setdefault((source, year, region), []).append(token)
            row["by_source"][source] = entry
            if conf in ("uncertain", "fuzzy"):
                row["confidence"] = conf
            elif row["confidence"] not in ("uncertain", "fuzzy"):
                row["confidence"] = conf
            label = SOURCES[source]["label"]
            entry_note = entry.get("note", "")
            if entry_note:
                row["note"] = _join_notes(row["note"], f"{label}：{entry_note}")
            elif conf in ("uncertain", "fuzzy"):
                row["note"] = _join_notes(row["note"], f"{label}：源映射待确认")

    # 同一源同一年同一卷被多个 token 命中 → 标待确认
    for (source, year, region), tokens in used.items():
        if len(tokens) > 1:
            row = rows[(year, region)]
            row["confidence"] = "uncertain"
            row["note"] = _join_notes(
                row["note"], f"{SOURCES[source]['label']}源有多个候选：{', '.join(tokens)}"
            )

    mapping = {
        "version": 1,
        "generated": _today(),
        "sources": {
            k: {
                "root": v["root"],
                "label": v["label"],
                "range": v["range"],
                "layout": v["layout"],
            }
            for k, v in SOURCES.items()
        },
        "rows": sorted(rows.values(), key=lambda r: (r["year"], r["region"])),
        "source_only": sorted(source_only, key=lambda r: (r["year"], r["source"], r["token"])),
    }
    return mapping


# ---------------------------------------------------------------------------
# 重命名
# ---------------------------------------------------------------------------
def _rename_plan(mapping: dict) -> list[dict]:
    plan = []
    for row in mapping["rows"]:
        for source, entry in row["by_source"].items():
            root = SOURCES[source]["root"]
            files = entry.get("files", [])
            for kind, rel in entry.get("normalized", {}).items():
                if not rel:
                    continue
                want_answer = kind == "answer"
                chosen = next(
                    (f for f in files if clean_token(Path(f).stem)[2] == want_answer),
                    None,
                )
                if chosen is None and not want_answer:
                    chosen = entry.get("original")
                if chosen:
                    plan.append({
                        "source": source,
                        "root": root,
                        "original": chosen,
                        "normalized": rel,
                    })
    for item in mapping.get("source_only", []):
        # 仅源条目按文件逐一重命名（可能同时有试卷与答案）
        source = item["source"]
        files = item.get("files") or ([item["original"]] if item.get("original") else [])
        norm = item.get("normalized_map") or {}
        for original in files:
            _, _, is_answer = clean_token(Path(original).stem)
            normalized = norm.get("answer" if is_answer else "paper")
            if normalized:
                plan.append({
                    "source": source,
                    "root": SOURCES[source]["root"],
                    "original": original,
                    "normalized": normalized,
                })
    # 去重（同一 original）
    seen = set()
    out = []
    for p in plan:
        key = (p["root"], p["original"])
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def _revert_renames() -> int:
    manifest = _load_json(RENAME_MANIFEST, {"version": 1, "renames": []})
    renames = manifest.get("renames", [])
    if not renames:
        print("[proofread] rename_manifest.json 为空，无需回滚。")
        return 0
    conflicts = []
    for m in renames:
        root = SOURCES[m["source"]]["root"]
        src = ROOT / root / m["normalized"]
        dst = ROOT / root / m["original"]
        if not src.exists():
            conflicts.append(f"当前文件不存在：{root}/{m['normalized']}")
        if dst.exists() and dst != src:
            conflicts.append(f"原文件名已被占用：{root}/{m['original']}")
    if conflicts:
        print("[proofread] 回滚中止，发现冲突：", file=sys.stderr)
        for c in conflicts:
            print("  - " + c, file=sys.stderr)
        return 2
    for m in reversed(renames):
        root = SOURCES[m["source"]]["root"]
        (ROOT / root / m["normalized"]).rename(ROOT / root / m["original"])
    manifest["renames"] = []
    _save_json(RENAME_MANIFEST, manifest)
    _save_json(MAPPING, build_mapping())
    print(f"[proofread] 已回滚 {len(renames)} 个文件；已更新 {MAPPING.relative_to(ROOT)}；"
          f"请运行 make proofread-table 刷新总表")
    return 0


def cmd_rename(args) -> int:
    if not SOURCE_ROOT.is_dir():
        print("[proofread] 未找到 ProofreadPDF/，跳过重命名。")
        return 0
    if getattr(args, "revert", False):
        return _revert_renames()
    mapping = build_mapping()
    plan = _rename_plan(mapping)

    conflicts = []
    for p in plan:
        if p["original"] == p["normalized"]:
            continue
        src = ROOT / p["root"] / p["original"]
        dst = ROOT / p["root"] / p["normalized"]
        if not src.exists():
            conflicts.append(f"源文件不存在：{p['root']}/{p['original']}")
            continue
        if dst.exists() and dst != src:
            conflicts.append(f"目标已存在：{p['root']}/{p['normalized']}")
    # 目标重名检测
    targets = [p["root"] + "/" + p["normalized"] for p in plan if p["original"] != p["normalized"]]
    dup = {x for x in targets if targets.count(x) > 1}
    if dup:
        conflicts.extend(f"目标重名：{x}" for x in sorted(dup))
    if conflicts:
        print("[proofread] 重命名中止，发现冲突：", file=sys.stderr)
        for c in conflicts:
            print("  - " + c, file=sys.stderr)
        return 2

    manifest = _load_json(RENAME_MANIFEST, {"version": 1, "renames": []})
    existing = {(m["source"], m["original"], m["normalized"]) for m in manifest["renames"]}
    applied = 0
    for p in plan:
        if p["original"] == p["normalized"]:
            continue
        src = ROOT / p["root"] / p["original"]
        dst = ROOT / p["root"] / p["normalized"]
        if args.apply:
            src.rename(dst)
            applied += 1
            print(f"  {p['source']}: {p['original']} → {p['normalized']}")
        else:
            print(f"  [预览] {p['source']}: {p['original']} → {p['normalized']}")
        key = (p["source"], p["original"], p["normalized"])
        if key not in existing:
            manifest["renames"].append({
                "source": p["source"],
                "original": p["original"],
                "normalized": p["normalized"],
                "date": _today(),
            })
            existing.add(key)

    if args.apply:
        _save_json(RENAME_MANIFEST, manifest)
        # 重命名后重新扫描，写入最新 mapping
        _save_json(MAPPING, build_mapping())
        print(f"[proofread] 已重命名 {applied} 个文件；已更新 {MAPPING.relative_to(ROOT)}；"
              f"请运行 make proofread-table 刷新总表")
    else:
        print(f"[proofread] 预览 {len([p for p in plan if p['original'] != p['normalized']])} 个待重命名文件；加 --apply 执行。")
    return 0


# ---------------------------------------------------------------------------
# 表格
# ---------------------------------------------------------------------------
def _source_cell(entry: dict | None) -> str:
    if not entry:
        return "—"
    kind = entry.get("kind", "")
    if entry.get("confidence") in ("uncertain", "fuzzy"):
        kind += "（待确认）"
    return kind


def _available(by_source: dict) -> str:
    s = []
    if "tian" in by_source:
        s.append("天")
    if "zhu" in by_source:
        s.append("朱")
    if "liu" in by_source:
        s.append("刘")
    if "hrb" in by_source:
        s.append("哈")
    if "deekur" in by_source:
        s.append("扫")
    return "+".join(s) if s else "无"


def _collapse_label_notes(note: str) -> str:
    """把“天利38套：X；朱玉亮：X；刘芳：X”合并为“天利38套/朱玉亮/刘芳：X”。"""
    parts = note.split("；") if note else []
    labels = {v["label"] for v in SOURCES.values()}
    grouped: dict[str, list[str]] = {}
    out: list[str] = []
    for part in parts:
        head, sep, tail = part.partition("：")
        if sep and head in labels:
            grouped.setdefault(tail, [])
            if head not in grouped[tail]:
                grouped[tail].append(head)
        else:
            out.append(part)
    for text, labs in grouped.items():
        out.append(f"{'/'.join(labs)}：{text}")
    return "；".join(out)


def _row_cells(r: dict, sets_status: dict) -> str:
    by = r["by_source"]
    key = f"{r['year']}/{r['region']}"
    st = sets_status.get(key, {})
    status_txt = st.get("status", "无源" if not by else "未开始")
    date_txt = st.get("date", "")
    note_parts = []
    if r.get("note"):
        note_parts.append(r["note"])
    if st.get("note"):
        note_parts.append(st["note"])
    note = _collapse_label_notes(_join_notes(*note_parts))
    if not by and st.get("status") not in STATUS_VALUES:
        status_txt = "无源"
    return (
        "| {year} | {region} | {tian} | {zhu} | {liu} | {hrb} | {deekur} | {avail} | {status} | {date} | {note} |".format(
            year=r["year"],
            region=r["region"],
            tian=_source_cell(by.get("tian")),
            zhu=_source_cell(by.get("zhu")),
            liu=_source_cell(by.get("liu")),
            hrb=_source_cell(by.get("hrb")),
            deekur=_source_cell(by.get("deekur")),
            avail=_available(by),
            status=status_txt,
            date=date_txt,
            note=note.replace("|", "\\|"),
        )
    )


def render_table(mapping: dict) -> str:
    status = _load_json(STATUS, {"sets": {}})
    sets_status = status.get("sets", {})
    rows = mapping["rows"]

    total = len(rows)
    with_source = sum(1 for r in rows if r["by_source"])
    without_source = total - with_source
    done = sum(
        1 for r in rows
        if sets_status.get(f"{r['year']}/{r['region']}", {}).get("status") == "已完成"
    )
    source_only = mapping.get("source_only", [])
    years = sorted({r["year"] for r in rows})

    lines: list[str] = []
    lines.append("# 交叉校对表")
    lines.append("")
    lines.append("> 本表由 `python3 tools/proofread.py table` 依据 `交叉校对/mapping.json`、")
    lines.append("> `交叉校对/status.json` 自动生成，**请勿手工编辑**；")
    lines.append("> 进度请改 `status.json` 后重新生成。规范见 `交叉校对/规范.md`，")
    lines.append("> 源文件对应关系见 `交叉校对/mapping.json`（或 `make proofread-show UNIT=2024/辽宁`）。")
    lines.append("")
    lines.append(f"- 生成日期：{mapping.get('generated', _today())}")
    lines.append(f"- 本仓库卷数：{total}；有他源可校：{with_source}；无他源可校：{without_source}")
    lines.append(f"- 已完成交叉校对：{done} 套（逐卷状态见下表与 `status.json`）")
    uniq_source_only = len({(s["year"], s["token"]) for s in source_only})
    lines.append(f"- 他源有、本仓库无：{uniq_source_only} 套源卷（{len(source_only)} 条来源记录；见第三节）")
    lines.append("- 源冲突裁定：天利38套（2025–2026，出版物，最优）＞ 朱玉亮（1978–2024，出版物矢量）＞ 刘芳（1978–2026，教师版）＞ 哈尔滨六中（1952–1999，精校精排）＞ deekur扫描版（1952–1965，文字/答案核对）＞ 本仓库材料")
    lines.append("")
    lines.append("## 一、逐卷交叉校对表")
    lines.append("")
    for year in years:
        yrows = [r for r in rows if r["year"] == year]
        ysrc = sum(1 for r in yrows if r["by_source"])
        ydone = sum(
            1 for r in yrows
            if sets_status.get(f"{r['year']}/{r['region']}", {}).get("status") == "已完成"
        )
        lines.append(f"### {year} 年（{len(yrows)} 套，有源 {ysrc}，已完成 {ydone}）")
        lines.append("")
        lines.append("| 年份 | 地区 | 天利源 | 朱玉亮源 | 刘芳源 | 哈尔滨六中源 | deekur扫描源 | 可用源 | 校对状态 | 最后更新 | 备注 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
        for r in yrows:
            lines.append(_row_cells(r, sets_status))
        lines.append("")

    lines.append("## 二、本仓库有卷、他源均无（无法交叉校对）")
    lines.append("")
    no_src = [r for r in rows if not r["by_source"]]
    if not no_src:
        lines.append("（无）")
    else:
        lines.append("| 年份 | 地区 | 说明 |")
        lines.append("| :--- | :--- | :--- |")
        for r in no_src:
            lines.append(f"| {r['year']} | {r['region']} | 天利、朱、刘、哈尔滨六中、deekur扫描版各源均无对应试卷 |")
    lines.append("")

    lines.append("## 三、他源有、本仓库无对应卷")
    lines.append("")
    if not source_only:
        lines.append("（无）")
    else:
        groups: dict[tuple[int, str], list[dict]] = {}
        for item in source_only:
            groups.setdefault((item["year"], item["token"]), []).append(item)
        lines.append("| 年份 | 源地区 token | 来源 | 源文件（原始名） | 类型 | 备注 |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for (year, token), items in sorted(groups.items()):
            labels = "、".join(sorted({SOURCES[i["source"]]["label"] for i in items}))
            files = "；".join(
                f"{SOURCES[i['source']]['label']}：{i.get('original') or ''}" for i in items
            )
            kinds = "、".join(sorted({i.get("kind", "") for i in items}))
            note = _join_notes(*[i.get("note", "") for i in items])
            lines.append(
                "| {year} | {token} | {src} | {orig} | {kind} | {note} |".format(
                    year=year,
                    token=token,
                    src=labels,
                    orig=files.replace("|", "\\|"),
                    kind=kinds,
                    note=note.replace("|", "\\|"),
                )
            )
    lines.append("")

    lines.append("## 四、状态说明")
    lines.append("")
    lines.append("- `未开始`：尚未开始交叉校对。")
    lines.append("- `素材就绪`：已找到对应他源 PDF（及必要 OCR/材料）。")
    lines.append("- `校对中`：正在逐题核对题目/答案/解析/公式/配图。")
    lines.append("- `已完成`：该卷已完成交叉校对并记录结论（异常见 `异常记录/<年>.md`）。")
    lines.append("- `待人工核验`：存在疑点或源映射不确定，需人工复核。")
    lines.append("- `无源`：各他源均无对应试卷，无法交叉校对。")
    lines.append("")
    lines.append("> 更新方式：编辑 `交叉校对/status.json` 的 `sets.\"<年>/<地区>\"`，")
    lines.append("> 至少填写 `status`、`date`、`note`（结论/用了哪份源/发现的问题），再执行 `make proofread-table`。")
    lines.append("")
    return "\n".join(lines)


def cmd_table(args) -> int:
    mapping = _load_json(MAPPING, None)
    if mapping is None:
        print("[proofread] 缺少 交叉校对/mapping.json；请先运行 make proofread-plan。", file=sys.stderr)
        return 2
    text = render_table(mapping)
    if args.check:
        old = TABLE.read_text(encoding="utf-8") if TABLE.exists() else ""
        if old != text:
            print("[proofread] 交叉校对表与 mapping/status 不一致；请运行 make proofread-table。", file=sys.stderr)
            return 1
        print("[proofread] 交叉校对表一致。")
        return 0
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    TABLE.write_text(text, encoding="utf-8")
    print(f"[proofread] 已生成 {TABLE.relative_to(ROOT)}（{len(mapping['rows'])} 卷）")
    return 0


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------
def cmd_check(args) -> int:
    errs: list[str] = []
    warns: list[str] = []
    mapping = _load_json(MAPPING, None)
    if mapping is None:
        print("[proofread] 缺少 mapping.json；请先运行 make proofread-plan。", file=sys.stderr)
        return 2

    repo_sets = scan_repo_sets()
    keys = set()
    for r in mapping.get("rows", []):
        key = (r["year"], r["region"])
        if key in keys:
            errs.append(f"mapping 重复卷：{r['year']}/{r['region']}")
        keys.add(key)
        if key not in repo_sets:
            errs.append(f"mapping 指向不存在的试卷：{r['year']}/{r['region']}")
        for src, e in r.get("by_source", {}).items():
            if src not in SOURCES:
                errs.append(f"{r['year']}/{r['region']} 未知源：{src}")
                continue
            root = ROOT / SOURCES[src]["root"]
            for kind, rel in e.get("normalized", {}).items():
                if not rel:
                    continue
                if root.is_dir() and not (root / rel).exists():
                    # 重命名前可能还是原名，检查原始文件
                    if not any((root / f).exists() for f in e.get("files", [])):
                        errs.append(f"{r['year']}/{r['region']} {src}/{kind} 文件不存在：{rel}")
    for s, info in repo_sets.items():
        if s not in keys:
            errs.append(f"试卷未纳入 mapping：{info['year']}/{info['region']}")

    if not SOURCE_ROOT.is_dir():
        warns.append("未找到 ProofreadPDF/（本地忽略），跳过源文件存在性校验。")

    for item in mapping.get("source_only", []):
        if SOURCE_ROOT.is_dir():
            root = ROOT / SOURCES[item["source"]]["root"]
            if item.get("normalized") and not (root / item["normalized"]).exists():
                if item.get("original") and not (root / item["original"]).exists():
                    errs.append(f"仅源文件不存在：{item['source']} {item['original']}")

    # overrides.json 别名校验
    overrides = _load_json(OVERRIDES, {})
    all_regions = {region for (_, region) in repo_sets}
    regions_by_year = {}
    for (year, region) in repo_sets:
        regions_by_year.setdefault(str(year), set()).add(region)
    for scope, table in overrides.get("aliases", {}).items():
        if scope != "*" and not scope.isdigit():
            warns.append(f"overrides.json 别名作用域非法：{scope}")
            continue
        for token, value in table.items():
            region, conf, _ = _parse_alias_value(value)
            if region is None:
                continue
            target = regions_by_year.get(scope) if scope != "*" else all_regions
            if target is not None and region not in target:
                warns.append(f"overrides.json 别名指向不存在的地区：{scope}/{token} → {region}")

    # status.json 校验
    st = _load_json(STATUS, {"sets": {}})
    st_sets = st.get("sets", {})
    row_keys = {f"{r['year']}/{r['region']}" for r in mapping.get("rows", [])}
    for key, val in st_sets.items():
        if not isinstance(val, dict):
            errs.append(f"status.json 条目应为对象：{key}")
            continue
        if val.get("status") not in STATUS_VALUES:
            errs.append(f"status.json 状态非法：{key} → {val.get('status')!r}"
                        f"（允许：{'/'.join(STATUS_VALUES)}）")
        if key not in row_keys:
            warns.append(f"status.json 含未知卷：{key}")
    for key in row_keys:
        if key not in st_sets:
            warns.append(f"status.json 缺少卷：{key}（运行 make proofread-plan 补齐）")

    # 表格一致性
    table_text = render_table(mapping)
    old = TABLE.read_text(encoding="utf-8") if TABLE.exists() else ""
    if old != table_text:
        warns.append("交叉校对表未刷新（运行 make proofread-table）。")

    for w in warns:
        print("[proofread] 警告：" + w)
    if errs:
        print("[proofread] 校验失败：", file=sys.stderr)
        for e in errs:
            print("  - " + e, file=sys.stderr)
        return 1
    print(f"[proofread] 校验通过：{len(mapping['rows'])} 卷、{len(mapping.get('source_only', []))} 条仅源记录。")
    return 0


# ---------------------------------------------------------------------------
# 异常记录（交叉校对前先看该卷未闭合条目）
# ---------------------------------------------------------------------------
ANOMALY_STATUS = ("待补充", "待处理", "处理中", "待人工核验")


def _split_md_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def parse_anomaly_text(text: str, region: str) -> tuple[list[dict], int]:
    """从某年异常记录 Markdown 中提取该地区未闭合条目与已解决计数。

    返回 ``(未闭合条目列表, 已解决条数)``；条目字段含
    ``status/number/category/problem/suggestion``。
    """
    items: list[dict] = []
    resolved = 0
    section = ""
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if not line.lstrip().startswith("|"):
            continue
        cells = _split_md_row(line)
        if len(cells) < 6 or cells[0] in ("地区", "---"):
            continue
        if re.fullmatch(r":?-{2,}:?", cells[0]):
            continue
        r, number, category, problem, suggestion, status = cells[:6]
        if r != region:
            continue
        status = status or section
        if status == "已解决":
            resolved += 1
            continue
        if status not in ANOMALY_STATUS and section == "已解决":
            status = "已解决"
            resolved += 1
            continue
        items.append({
            "line": lineno,
            "number": number,
            "category": category,
            "problem": problem,
            "suggestion": suggestion,
            "status": status,
        })
    return items, resolved


def parse_anomalies(year: int, region: str) -> tuple[list[dict], int]:
    path = ANOMALY_DIR / f"{year}.md"
    if not path.is_file():
        return [], 0
    return parse_anomaly_text(path.read_text(encoding="utf-8"), region)


# ---------------------------------------------------------------------------
# 调试：打印 token
# ---------------------------------------------------------------------------
def cmd_show(args) -> int:
    mapping = _load_json(MAPPING, None)
    if mapping is None:
        print("[proofread] 缺少 mapping.json；请先运行 make proofread-plan。", file=sys.stderr)
        return 2
    key = args.unit.replace("\\", "/").strip("/")
    if "/" not in key:
        print("用法：python3 tools/proofread.py show <年>/<地区>，例如 2024/辽宁", file=sys.stderr)
        return 2
    year_s, region = key.split("/", 1)
    try:
        year = int(year_s)
    except ValueError:
        print(f"[proofread] 年份非法：{year_s}", file=sys.stderr)
        return 2
    row = next((r for r in mapping["rows"] if r["year"] == year and r["region"] == region), None)
    if row is None:
        print(f"[proofread] 未找到：{key}", file=sys.stderr)
        return 1
    st = _load_json(STATUS, {"sets": {}}).get("sets", {}).get(key, {})
    print(f"# {year}/{region}")
    print(f"本仓库：{row['repo']}")
    print(f"校对状态：{st.get('status', '未开始' if row['by_source'] else '无源')}"
          f"（{st.get('date', '')}）")
    if st.get("note"):
        print(f"进度备注：{st['note']}")
    json_path = ROOT / "JSON" / str(year) / f"{year}_{region}.json"
    print(f"源 JSON：{_rel(json_path) if json_path.is_file() else '缺失（' + _rel(json_path) + '）'}")
    if not row["by_source"]:
        print("他源：无（无法交叉校对）")
    for source, e in row["by_source"].items():
        print(f"\n## {SOURCES[source]['label']}（{SOURCES[source]['range']}）")
        print(f"类型：{e.get('kind')}；置信度：{CONFIDENCE_LABEL.get(e.get('confidence'), e.get('confidence'))}")
        if e.get("note"):
            print(f"备注：{e['note']}")
        root = SOURCES[source]["root"]
        ren = _rename_index().get(source, {})
        for kind, norm in e.get("normalized", {}).items():
            path = f"{root}/{norm}"
            exists = "存在" if (ROOT / path).exists() else "缺失"
            orig = ren.get(norm)
            orig_txt = f"；原始名 {root}/{orig}" if orig and orig != norm else ""
            print(f"- {kind}: {path}（{exists}{orig_txt}）")

    items, resolved = parse_anomalies(year, region)
    print(f"\n## 异常记录（异常记录/{year}.md）")
    if not items and not resolved:
        print("无该卷记录。")
    else:
        if resolved:
            print(f"已解决：{resolved} 条")
        if items:
            print(f"未闭合：{len(items)} 条（交叉校对前逐条处理，能解决则改“已解决”）")
            for a in items:
                print(f"- [{a['status']}] 第 {a['number']} 题 / {a['category']}："
                      f"{a['problem']}")
        else:
            print("未闭合：0 条。")
    return 0


def cmd_tokens(args) -> int:
    for source in SOURCES:
        if not _is_source_dir_ready(source):
            continue
        print(f"## {source} ({SOURCES[source]['label']})")
        groups = scan_source_files(source)
        for (year, token), g in sorted(groups.items()):
            print(f"{year}\t{token}\t{_kind(source, g)}")
    return 0


def seed_status(mapping: dict) -> None:
    """为每个仓库卷补一条默认状态（不覆盖已有手工记录）。"""
    status = _load_json(STATUS, {"sets": {}})
    sets = status.setdefault("sets", {})
    for r in mapping["rows"]:
        key = f"{r['year']}/{r['region']}"
        default = "未开始" if r["by_source"] else "无源"
        if key not in sets:
            sets[key] = {"status": default, "date": "", "note": ""}
            continue
        cur = sets[key]
        # 仅修正“自动默认值”（无日期、无人工备注）的过时状态
        if (not cur.get("date") and not cur.get("note")
                and cur.get("status") in ("未开始", "无源")
                and cur.get("status") != default):
            cur["status"] = default
    _save_json(STATUS, status)


def cmd_plan(args) -> int:
    if not SOURCE_ROOT.is_dir():
        print("[proofread] 未找到 ProofreadPDF/；无法扫描源 PDF。", file=sys.stderr)
        return 2
    mapping = build_mapping()
    _save_json(MAPPING, mapping)
    seed_status(mapping)
    n_src = sum(len(r["by_source"]) for r in mapping["rows"])
    print(f"[proofread] 已生成 {MAPPING.relative_to(ROOT)}："
          f"{len(mapping['rows'])} 卷（有源 {n_src} 卷次）、"
          f"{len(mapping['source_only'])} 条仅源记录。")
    return 0


# ---------------------------------------------------------------------------
# 源文件成对性检查（试卷/答案年份错配）
# ---------------------------------------------------------------------------
_OCR_ROOTS = {
    "tian": "交叉校对/材料/2025-2026",
    "zhu": "交叉校对/材料/1978-2024",
    "hrb": "交叉校对/材料/1952-1999",
    "deekur": "交叉校对/材料/1952-1965",
}


def extract_source_year(text: str) -> int | None:
    """返回文本中首个 19xx/20xx 年份，找不到返回 None。"""
    m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", text or "")
    return int(m.group(1)) if m else None


def extract_question_years(text: str, limit: int = 10) -> list[int]:
    """从教师版合订本的题号标记（如 ``（2018·江苏·1）``）提取前若干题年份。"""
    years = [int(m.group(1)) for m in re.finditer(r"[（(]\s*((?:19|20)\d{2})\s*[·•]", text or "")]
    return years[:limit]


def extract_question_year(text: str) -> int | None:
    years = extract_question_years(text, limit=1)
    return years[0] if years else None


def classify_combined_source(file_year: int, text: str) -> tuple[str, str] | None:
    """判定合订本是否整册年份错配。

    合订本偶有单题题号年份笔误（如 2011 安徽首题印 2001），因此以“前若干题中
    是否出现文件年份”为准；只有整册都不匹配且同一错误年份重复出现时才报错。
    """
    years = extract_question_years(text)
    if not years or file_year in years:
        return None
    from collections import Counter
    common, count = Counter(years).most_common(1)[0]
    if count >= 2:
        return "question-year", f"前 {len(years)} 题标记年份多为 {common}，均非文件名年份 {file_year}"
    return None


def _answer_has_supplement(text: str, year: int) -> bool:
    """答案册是否含“赠N YYYY年……”的当年补充答案（如 2025 广东赠2）。"""
    return bool(re.search(rf"赠\s*[0-9]*\s*{year}\s*年", text or ""))


def classify_source_pair(file_year: int, paper_text: str, answer_text: str) -> tuple[str, str] | None:
    """判断一对源文件是否疑似年份错配。

    返回 None 表示未发现异常；否则返回 (kind, detail)，kind 为
    ``answer-year`` / ``paper-year`` / ``pair-year``。

    兼容“上一年答案 + 赠N 本年答案”的合订本：答案首个年份是上一年，但文本中
    含 ``赠N <file_year> 年`` 时视为合订本，不报错；此时只再核试卷年份。
    """
    py = extract_source_year(paper_text)
    ay = extract_source_year(answer_text)
    if ay is not None and ay != file_year:
        if not _answer_has_supplement(answer_text, file_year):
            return "answer-year", f"答案标题年份 {ay} ≠ 文件名年份 {file_year}"
        if py is not None and py != file_year:
            return "paper-year", f"试卷标题年份 {py} ≠ 文件名年份 {file_year}"
        return None
    if py is not None and py != file_year:
        return "paper-year", f"试卷标题年份 {py} ≠ 文件名年份 {file_year}"
    if py is not None and ay is not None and py != ay:
        return "pair-year", f"试卷年份 {py} ≠ 答案年份 {ay}"
    return None


def _read_source_head(pdf: Path, ocr_dir: Path | None) -> str:
    """优先读 OCR merged.md 的标题/开头，再补 pdftotext 前两页。"""
    parts: list[str] = []
    if ocr_dir is not None:
        merged = ocr_dir / "merged.md"
        if merged.exists():
            try:
                parts.append(merged.read_text(encoding="utf-8", errors="ignore")[:6000])
            except OSError:
                pass
    try:
        out = subprocess.run(
            ["pdftotext", "-f", "1", "-l", "2", str(pdf), "-"],
            capture_output=True, text=True, timeout=30,
        )
        if out.returncode == 0 and out.stdout:
            parts.append(out.stdout[:6000])
    except (OSError, subprocess.SubprocessError):
        pass
    return "\n".join(parts)


def check_source_pairs(verbose: bool = False) -> list[dict]:
    """扫描各源，返回疑似年份错配条目（分离式核对试卷/答案；合订本核对首题年份）。"""
    problems: list[dict] = []
    for source, cfg in SOURCES.items():
        root = ROOT / cfg["root"]
        if not root.is_dir():
            continue
        ocr_root = ROOT / _OCR_ROOTS.get(source, "")
        for ydir in sorted(root.iterdir()):
            if not ydir.is_dir() or not ydir.name.isdigit():
                continue
            year = int(ydir.name)
            for pdf in sorted(ydir.glob("*.pdf")):
                stem = pdf.stem
                is_answer = stem.endswith("_答案")
                base = stem[:-len("_答案")] if is_answer else stem
                paper = ydir / f"{base}.pdf"
                ocr_dir = ocr_root / ydir.name / stem if ocr_root.is_dir() else None
                text = _read_source_head(pdf, ocr_dir)
                if cfg.get("layout") == "combined":
                    # 刘源合订本标题页可能写错年份（如 2026 甘肃页眉印 2025），
                    # 以“前若干题是否出现文件年份”为准，避免单题题号笔误误报。
                    result = classify_combined_source(year, text)
                    if result:
                        kind, detail = result
                        problems.append({
                            "source": source, "file": pdf.relative_to(ROOT).as_posix(),
                            "kind": kind, "detail": detail,
                        })
                    elif verbose:
                        print(f"[OK] {pdf.relative_to(ROOT).as_posix()}")
                    continue
                got = extract_source_year(text)
                if got is not None and got != year:
                    problems.append({
                        "source": source, "file": pdf.relative_to(ROOT).as_posix(),
                        "kind": "file-year",
                        "detail": f"正文标题年份 {got} ≠ 文件名年份 {year}",
                    })
                if is_answer and paper.exists():
                    paper_text = _read_source_head(
                        paper,
                        (ocr_root / ydir.name / base) if ocr_root.is_dir() else None,
                    )
                    result = classify_source_pair(year, paper_text, text)
                    if result:
                        kind, detail = result
                        problems.append({
                            "source": source,
                            "file": pdf.relative_to(ROOT).as_posix(),
                            "paper": paper.relative_to(ROOT).as_posix(),
                            "kind": kind,
                            "detail": detail,
                        })
                elif verbose:
                    print(f"[OK] {pdf.relative_to(ROOT).as_posix()}")
    # 去重（同一答案文件可能同时命中 file-year 与 pair-year；保留信息更具体者）
    seen: set[tuple[str, str]] = set()
    unique: list[dict] = []
    for p in problems:
        key = (p["file"], p["kind"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(p)
    return unique


def cmd_source_check(args) -> int:
    problems = check_source_pairs(verbose=getattr(args, "verbose", False))
    if not problems:
        print("[source-check] 未发现源试卷/答案年份错配（天利/朱/哈尔滨六中分离式 + 刘源/deekur 合订本）。")
        return 0
    print(f"[source-check] 发现 {len(problems)} 条疑似年份错配：")
    for p in problems:
        print(f"  - [{p['kind']}] {p['file']}：{p['detail']}")
    if getattr(args, "warn", False):
        print("[source-check] --warn：仅提示，退出码 0。")
        return 0
    return 1


# ---------------------------------------------------------------------------
# 源内容级检查（同地区异卷 / 复原版 / 答案速查错配）
#
# 年份一致不代表“同卷”：2026 实践出现
#   1) 福建答案册实为海南卷答案（同地区、同年份，内容错置）；
#   2) 上海、广西天利自标“考场试题信息复原版”（复原/模拟，系统性差异）；
#   3) 江苏天利与刘源/平台是两套不同试卷（同地区异卷）。
# 本检查只做“候选提示”，最终仍须回源 PDF 目视确认。
# ---------------------------------------------------------------------------
_CONTENT_OCR_ROOTS = {
    "tian": "交叉校对/材料/2025-2026",
    "zhu": "交叉校对/材料/1978-2024",
    "liu": "交叉校对/材料/1978-2026",
    "hrb": "交叉校对/材料/1952-1999",
    "deekur": "交叉校对/材料/1952-1965",
}
_MARKER_RE = re.compile(r"复原版|试题信息复原|模拟卷|模拟试题|网络回忆版|回忆版")
# 标题里可能出现的“XX卷”token（不足的由仓库地区名/别名补齐）
_EXTRA_REGION_TOKENS = {
    "全国", "新课标", "课标", "海南", "福建", "江苏", "上海", "北京", "天津", "重庆",
    "浙江", "山东", "广东", "广西", "河北", "河南", "湖北", "湖南", "江西", "安徽",
    "四川", "贵州", "云南", "甘肃", "陕西", "山西", "青海", "宁夏", "辽宁", "吉林",
    "黑龙江", "内蒙古", "新疆", "西藏",
}


def _base_region_names(region: str) -> set[str]:
    region = (region or "").strip()
    return {x for x in (region, re.sub(r"^\d+月", "", region)) if x}


def _load_alias_map() -> dict:
    return _load_json(OVERRIDES, {}).get("aliases", {}) or {}


_NATIONAL_KEYWORDS = ("全国", "课标", "新课标", "大纲")
_ROMAN_CANON = {
    "Ⅰ": "1", "Ⅱ": "2", "Ⅲ": "3", "Ⅳ": "4",
    "I": "1", "II": "2", "III": "3", "IV": "4",
    "1": "1", "2": "2", "3": "3", "4": "4",
}


def _national_numbers(text: str) -> set[str]:
    return {
        _ROMAN_CANON[m.group(0)]
        for m in re.finditer(r"Ⅰ|Ⅱ|Ⅲ|Ⅳ|III|II|IV|I|[1-4]", text or "")
        if m.group(0) in _ROMAN_CANON
    }


def _national_variant_compatible(token: str, target: str) -> bool:
    """“全国Ⅰ卷/新课标Ⅱ卷”与“全国理综Ⅰ/全国课标Ⅱ”视为同一卷。"""
    if not any(k in token for k in _NATIONAL_KEYWORDS):
        return False
    if not any(k in target for k in _NATIONAL_KEYWORDS):
        return False
    return _national_numbers(token) == _national_numbers(target)


_PROVINCE_ABBR = {
    "内蒙古": "蒙", "辽宁": "辽", "吉林": "吉", "黑龙江": "黑", "陕西": "陕",
    "山西": "晋", "青海": "青", "宁夏": "宁", "河北": "冀", "河南": "豫",
    "山东": "鲁", "江苏": "苏", "浙江": "浙", "福建": "闽", "江西": "赣",
    "湖北": "鄂", "湖南": "湘", "广东": "粤", "广西": "桂", "海南": "琼",
    "四川": "川", "贵州": "黔", "云南": "滇", "甘肃": "甘",
}


def _region_compatible(token: str, target: str, year: int, aliases: dict,
                       source_token: str = "") -> bool:
    """判断源标题 token 是否可视为目标地区（别名/月份前缀/包含/省份简称）。"""
    token = (token or "").strip()
    if not token or not target:
        return True
    cands = {token}
    for scope in (str(year), "*"):
        scope_map = aliases.get(scope)
        if not isinstance(scope_map, dict):
            continue
        val = scope_map.get(token)
        if isinstance(val, str):
            cands.add(val)
        elif isinstance(val, dict) and val.get("region"):
            cands.add(val["region"])
    # 合卷标题（如“辽吉黑内蒙古卷”“陕晋宁青卷”）与源 token 的包含/简称关系
    if source_token:
        if token in source_token or source_token in token:
            return True
        abbr = _PROVINCE_ABBR.get(token)
        if abbr and abbr in source_token:
            return True
    if _national_variant_compatible(token, target):
        return True
    target_bases = _base_region_names(target)
    for cand in cands:
        for base in _base_region_names(cand):
            if base == target or base in target or target in base:
                return True
            if base in target_bases or target in _base_region_names(cand):
                return True
    return False


def _title_head(text: str) -> str:
    """截取卷首“标题区”：去掉参考答案/答案解析之后的正文，避免正文提及他省卷。"""
    if not text:
        return ""
    cut = len(text)
    for pat in ("参考答案", "答案速查", "名师解析", "## 答案速查"):
        idx = text.find(pat)
        if idx != -1:
            cut = min(cut, idx)
    head = text[:min(cut, 3000)]
    lines: list[str] = []
    for ln in head.splitlines()[:25]:
        s = ln.strip()
        if s.startswith("#") or "卷" in s or "考试" in s:
            lines.append(ln)
    return "\n".join(lines)


def _title_region_tokens(text: str, known: set[str]) -> list[str]:
    """从卷首标题提取“XX卷”中的地区 token（长 token 优先，去包含项）。"""
    head = _title_head(text)
    hits: list[str] = []
    for tok in sorted(known, key=len, reverse=True):
        if tok and re.search(re.escape(tok) + r"\s*卷", head):
            if not any(tok in h for h in hits):
                hits.append(tok)
    return hits


def _parse_key_text(text: str) -> dict[int, str]:
    """解析“答案速查”（1—5 ABDCA 6—10 ... / 14—18 DADBC 19 AC ...）。"""
    seq: dict[int, str] = {}
    if not text:
        return seq
    for m in re.finditer(r"(\d+)\s*[—–\-~]\s*(\d+)\s*([A-D]+)", text):
        start, end, letters = int(m.group(1)), int(m.group(2)), m.group(3)
        for i, ch in enumerate(letters):
            if 1 <= start + i <= 40:
                seq[start + i] = ch
    stripped = re.sub(r"\d+\s*[—–\-~]\s*\d+\s*[A-D]+", " ", text)
    for m in re.finditer(r"(?<![\dA-D])(\d+)\s*([A-D]{1,4})(?![\dA-D])", stripped):
        n = int(m.group(1))
        if 1 <= n <= 40:
            seq.setdefault(n, m.group(2))
    return seq


def _source_answer_text(text: str) -> str:
    """取“答案速查/参考答案”附近的一段文本，避免把整册解析都当答案。"""
    if not text:
        return ""
    m = re.search(r"答案速查", text)
    if not m:
        m = re.search(r"参考答案", text)
    if not m:
        return text[:4000]
    return text[m.start():m.start() + 4000]


def _parse_inline_answers(text: str) -> dict[int, str]:
    """解析朱源答案册的逐题格式，如 ``1. D【解析】`` / ``10. AC【解析】``。

    部分答案册没有“答案速查”，只有逐题解析；此时仅靠答案速查会静默跳过
    （2024 江苏即因此漏检整题错误）。优先取题号行首的答案字母。
    """
    seq: dict[int, str] = {}
    for m in re.finditer(r"(?m)^\s*(\d+)\s*[.．、]\s*([A-D]{1,4})\s*(?=【|$|\s)",
                         text or ""):
        n = int(m.group(1))
        if 1 <= n <= 40 and n not in seq:
            seq[n] = m.group(2)
    return seq


def _repo_duplicate_numbers(year: int, region: str) -> set[int]:
    """JSON 中同号题（合并题）的题号集合；此类题号不适合直接按序号比答案。"""
    path = ROOT / "JSON" / str(year) / f"{year}_{region}.json"
    if not path.exists():
        return set()
    try:
        items = json.loads(path.read_text(encoding="utf-8")).get("items", [])
    except (OSError, json.JSONDecodeError):
        return set()
    counts: dict[int, int] = {}
    for item in items:
        num = item.get("number")
        if isinstance(num, int):
            counts[num] = counts.get(num, 0) + 1
    return {n for n, c in counts.items() if c > 1}


def _repo_choice_answers(year: int, region: str) -> dict[int, str]:
    tex = PAPERS / str(year) / region / f"{region}.tex"
    if not tex.exists():
        return {}
    text = tex.read_text(encoding="utf-8", errors="ignore")
    out: dict[int, str] = {}
    for item in re.split(r"\n\\item\n", text):
        num = re.search(r"%% number:\s*(\d+)", item)
        typ = re.search(r"%% type:\s*(\S+)", item)
        if not num or not typ:
            continue
        if "单选" not in typ.group(1) and "多选" not in typ.group(1):
            continue
        ans = re.search(r"%% answer:\s*([A-D]+)\s*$", item, re.M)
        if not ans:
            ans = re.search(r"\\xzanswer\{([A-D]+)\}", item) or re.search(
                r"\\fourchoices\[[^\]]*answer=([A-D]+)", item)
        if ans:
            out[int(num.group(1))] = ans.group(1)
    return out


def _best_key_match(repo: dict[int, str], src: dict[int, str]):
    """返回 (一致数, 比较长度, 偏移, 仓库序列, 源序列)；无法比较时 None。"""
    rv = [repo[k] for k in sorted(repo)]
    sv = [src[k] for k in sorted(src)]
    if not rv or not sv:
        return None
    compare_len = min(len(rv), len(sv))
    best = (0, None)
    for off in range(-5, 6):
        hit = 0
        for i in range(compare_len):
            j = i + off
            if 0 <= j < len(sv) and rv[i] == sv[j]:
                hit += 1
        if best[1] is None or hit > best[0]:
            best = (hit, off)
    return best[0], compare_len, best[1], rv, sv


def _read_ocr_text(source: str, year: str, stem: str) -> str:
    tree = _CONTENT_OCR_ROOTS.get(source)
    if not tree:
        return ""
    merged = ROOT / tree / year / stem / "merged.md"
    if merged.exists():
        try:
            return merged.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""
    return ""


def check_source_content(source_filter: str | None = None,
                         year_filter: int | None = None) -> list[dict]:
    """扫描映射中的源文件，返回内容级疑似问题（标题地区/复原标记/答案速查）。"""
    mapping = build_mapping()
    aliases = _load_alias_map()
    repo_sets = scan_repo_sets()
    known: set[str] = set(_EXTRA_REGION_TOKENS)
    for (_y, region) in repo_sets:
        known |= _base_region_names(region)
    for scope_map in aliases.values():
        if isinstance(scope_map, dict):
            known |= {k for k in scope_map if isinstance(k, str)}
    known = {k for k in known if k}

    problems: list[dict] = []
    for row in mapping["rows"]:
        year, region = row["year"], row["region"]
        if year_filter and year != year_filter:
            continue
        for source, entry in row.get("by_source", {}).items():
            if source_filter and source != source_filter:
                continue
            files = entry.get("files") or []
            if not files:
                continue
            papers: list[str] = []
            answers: list[str] = []
            answer_file = ""
            source_token = entry.get("token", "")
            for rel in files:
                stem = Path(rel).stem
                year_dir = Path(rel).parent.name
                text = _read_ocr_text(source, year_dir, stem)
                if not text:
                    pdf = ROOT / SOURCES[source]["root"] / rel
                    text = _read_source_head(pdf, None)
                if not text:
                    continue
                if stem.endswith("_答案"):
                    answers.append(text)
                    answer_file = answer_file or rel
                else:
                    papers.append(text)
                # 1) 复原版/模拟卷/回忆版标记（扫描全文，标记常在文末）
                marks = _MARKER_RE.findall(text)
                if marks:
                    problems.append({
                        "source": source, "year": year, "region": region,
                        "file": rel, "kind": "marker",
                        "detail": f"含“{marks[0]}”标记，优先级需降级并回源确认",
                    })
                # 2) 卷首“XX卷”地区与目标地区不符
                hits = _title_region_tokens(text, known)
                compatible = [h for h in hits
                              if _region_compatible(h, region, year, aliases, source_token)]
                if hits and not compatible:
                    problems.append({
                        "source": source, "year": year, "region": region,
                        "file": rel, "kind": "title-region",
                        "detail": f"卷首作“{hits[0]}卷”，目标地区为“{region}”",
                    })
            # 3) 答案速查 vs 本仓库选择题答案（仅对“试卷+答案”分离源比较；
            #    合订本整册含解析，抽“答案速查”易误判，改为人工核对）
            if answers and not _repo_duplicate_numbers(year, region):
                full_answer_text = "\n".join(answers)
                key_text = _source_answer_text(full_answer_text)
                src_key = _parse_key_text(key_text)
                if len(src_key) < 3:
                    # 无“答案速查”的朱源答案册：退回逐题行首答案
                    src_key = _parse_inline_answers(full_answer_text)
                repo_key = _repo_choice_answers(year, region)
                match = _best_key_match(repo_key, src_key)
                if match:
                    hit, total, off, rv, sv = match
                    if total < 3 and len(repo_key) >= 5:
                        problems.append({
                            "source": source, "year": year, "region": region,
                            "file": answer_file or files[0],
                            "kind": "key-unparsed",
                            "detail": (f"答案册仅解析出 {total} 条选择答案（仓库有 {len(repo_key)} 条），"
                                       "未能校验答案一致性，请人工抽题核对"),
                        })
                        continue
                    # 源答案速查若只有一个字母（OCR/版式误抽），不作为判断依据
                    if len(set(sv)) < 2:
                        continue
                    if total >= 5 and hit / total < 0.9:
                        problems.append({
                            "source": source, "year": year, "region": region,
                            "file": answer_file or files[0],
                            "kind": "answer-key",
                            "detail": (f"答案速查与仓库选择答案仅 {hit}/{total} 一致"
                                       f"（仓库 {''.join(rv)} / 源 {''.join(sv)}，偏移 {off}）"),
                        })
                elif len(repo_key) >= 5:
                    # 答案册与仓库都应有答案却无法比较：明确提示，避免“静默通过”
                    problems.append({
                        "source": source, "year": year, "region": region,
                        "file": answer_file or files[0],
                        "kind": "key-unparsed",
                        "detail": (f"答案册未解析出答案速查/逐题答案（仓库有 {len(repo_key)} 个选择答案），"
                                   "未能校验答案一致性，请人工抽题核对"),
                    })
    # 去重
    seen: set[tuple[str, str, str]] = set()
    unique: list[dict] = []
    for p in problems:
        key = (p["file"], p["kind"], p["detail"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(p)
    return unique


def cmd_source_content_check(args) -> int:
    problems = check_source_content(
        source_filter=getattr(args, "source", None),
        year_filter=getattr(args, "year", None),
    )
    if not problems:
        print("[source-content-check] 未发现同地区异卷/复原版/答案速查错配的候选。")
        return 0
    print(f"[source-content-check] 发现 {len(problems)} 条内容级候选（须回源 PDF 目视确认）：")
    for p in problems:
        print(f"  - [{p['kind']}] {p['year']}/{p['region']} {p['file']}：{p['detail']}")
    print("[source-content-check] 说明：本检查只提示；确认后按规范隔离/降级，并用 --strict 作为门禁。")
    print("[source-content-check] 注意：[answer-key] 低一致率也可能由选项重排/改写造成；"
          "先按选项内容核对，若仓库选项与答案自洽则保留并登记来源差异，不要直接隔离。")
    return 1 if getattr(args, "strict", False) else 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="交叉校对基础设施（他源 PDF ↔ 本仓库试卷）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_plan = sub.add_parser("plan", help="扫描源 PDF 与本仓库试卷，生成 mapping.json")
    p_plan.set_defaults(func=cmd_plan)
    p_ren = sub.add_parser("rename", help="源树内就地规范化重命名（默认预览）")
    p_ren.add_argument("--apply", action="store_true", help="真正执行重命名")
    p_ren.add_argument("--revert", action="store_true",
                       help="按 rename_manifest.json 回滚到原始文件名")
    p_ren.set_defaults(func=cmd_rename)
    p_tab = sub.add_parser("table", help="生成 交叉校对表.md")
    p_tab.add_argument("--check", action="store_true", help="只校验表格是否最新")
    p_tab.set_defaults(func=cmd_table)
    p_chk = sub.add_parser("check", help="校验 mapping / 源文件 / 仓库卷 / status")
    p_chk.set_defaults(func=cmd_check)
    p_show = sub.add_parser("show", help="查看某卷的源文件对应关系与校对状态")
    p_show.add_argument("unit", help="<年>/<地区>，例如 2024/辽宁")
    p_show.set_defaults(func=cmd_show)
    p_src = sub.add_parser("source-check", help="检查源试卷/答案是否年份错配")
    p_src.add_argument("--verbose", action="store_true", help="同时列出正常条目")
    p_src.add_argument("--warn", action="store_true", help="只提示，不返回失败")
    p_src.set_defaults(func=cmd_source_check)
    p_ct = sub.add_parser("source-content-check",
                          help="检查同地区异卷/复原版/答案速查错配（候选提示）")
    p_ct.add_argument("--source", choices=sorted(SOURCES), help="只查某个源")
    p_ct.add_argument("--year", type=int, help="只查某年，例如 2026")
    p_ct.add_argument("--strict", action="store_true", help="有候选时返回非零")
    p_ct.set_defaults(func=cmd_source_content_check)
    p_tok = sub.add_parser("tokens", help="打印解析出的年份/地区 token（调试）")
    p_tok.set_defaults(func=cmd_tokens)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
