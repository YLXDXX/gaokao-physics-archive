#!/usr/bin/env python3
"""tools/check_units.py —— PhyUnit 单位宏检查

`check_content.py` 负责“裸单位”告警；本脚本补一层**宏定义与空格一致性**：

1. 扫描试卷中用到的 `\\Uxxx` 单位宏，核对是否都在 `PhyUnit.sty` 中定义
   （拼写错误如 `\\Ukmh` 误写为 `\\Ukm/h`、`\\Ukgmc` 误写为 `\\Ukgm3` 可提前发现）；
2. 检查单位宏前是否多写了 `\\ `、`\\,`、`\\quad`、`~` 等空格。PhyUnit 单位宏
   默认已自带 `\\,`（`\\Udu`/`\\Uspace` 以及带 `[a]` 参数时不加），再手工加空格
   会形成双重空隙；`--fix --write` 可批量删除多余空格；
3. `--suggest`：对常见裸单位给出建议的 PhyUnit 宏（默认关闭，避免与 check_content 重复）。

用法::

    python3 tools/check_units.py 试卷/2000/上海/上海.tex
    python3 tools/check_units.py 试卷/ --suggest
    python3 tools/check_units.py 试卷/ --fix --write

退出码：0 通过；1 存在未定义宏或单位宏前多余空格。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
PHYUNIT = ROOT / "PhyUnit.sty"
USED_RE = re.compile(r"\\(U[A-Za-z]+)")
SUGGEST_MAP = [
    (re.compile(r"(?<![A-Za-z])m\s*/\s*s\s*[\^²]?2(?![A-Za-z0-9])"), r"\Umsq"),
    (re.compile(r"(?<![A-Za-z])m\s*/\s*s(?![A-Za-z0-9^])"), r"\Ums"),
    (re.compile(r"(?<![A-Za-z])km\s*/\s*h(?![A-Za-z])"), r"\Ukmh"),
    (re.compile(r"kg\s*/\s*m\s*[\^³]?3"), r"\Ukgmc"),
    (re.compile(r"(?<![A-Za-z])mA(?![A-Za-z])"), r"\UmA"),
    (re.compile(r"(?<![A-Za-z])kPa(?![A-Za-z])"), r"\UkPa"),
    (re.compile(r"(?<![A-Za-z])eV(?![A-Za-z])"), r"\UeV"),
]
CMD_RE = re.compile(r"\\NewDocumentCommand\s+\\(U[A-Za-z]+)\s*")
_SPACE_TOKEN = (
    r"(?:\\[ ,;:>]|\\quad|\\qquad|\\enskip|\\enspace|\\thinspace|\\medspace|"
    r"\\thickspace|\\hspace\*?\{[^{}]*\}|\\mspace\*?\{[^{}]*\}|~)"
)
REDUNDANT_SPACING_RE = re.compile(
    r"(?<!\\)(" + _SPACE_TOKEN + r"(?:\s*" + _SPACE_TOKEN + r")*)\s*"
    r"\\(U[A-Za-z]+)(\[a\])?"
)


def _read_balanced(text: str, start: int) -> Tuple[str, int]:
    """从 text[start] == '{' 起读取平衡花括号内容，返回 (内容, 结束位置后一位)。"""
    depth = 0
    i = start
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    return text[start + 1:], len(text)


def parse_command_defs() -> Dict[str, Tuple[str, str]]:
    """解析 PhyUnit.sty 中所有单位宏定义，返回 {宏名: (参数声明, 宏体)}。"""
    if not PHYUNIT.is_file():
        return {}
    t = PHYUNIT.read_text(encoding="utf-8")
    out: Dict[str, Tuple[str, str]] = {}
    for m in CMD_RE.finditer(t):
        i = m.end()
        while i < len(t) and t[i].isspace():
            i += 1
        spec = ""
        if i < len(t) and t[i] == "{":
            spec, i = _read_balanced(t, i)
        while i < len(t) and t[i].isspace():
            i += 1
        body = ""
        if i < len(t) and t[i] == "{":
            body, _ = _read_balanced(t, i)
        out[m.group(1)] = (spec, body)
    return out


def defined_macros() -> Set[str]:
    return set(parse_command_defs())


def spaced_macros(defined: Optional[Set[str]] = None) -> Set[str]:
    """默认会自动插入 `\\,` 的单位宏集合（排除 `O{a}` 默认无空格与 `[a]` 调用）。"""
    out: Set[str] = set()
    for name, (spec, body) in parse_command_defs().items():
        if defined is not None and name not in defined:
            continue
        if "__phyunit_space:n" not in body:
            continue
        if re.search(r"O\s*\{\s*a\s*\}", spec):
            continue
        out.add(name)
    return out


def _split_comment(line: str) -> Tuple[str, str]:
    """把一行拆成 (代码, 注释)，保留未转义 % 后的原样注释。"""
    for i, ch in enumerate(line):
        if ch != "%":
            continue
        n = 0
        j = i - 1
        while j >= 0 and line[j] == "\\":
            n += 1
            j -= 1
        if n % 2 == 0:
            return line[:i], line[i:]
    return line, ""


def _strip_comments(text: str) -> str:
    out = []
    for line in text.splitlines():
        # 去除未转义 % 及其后内容
        out.append(re.sub(r"(?<!\\)%.*$", "", line))
    return "\n".join(out)


def find_redundant_spacing(
    text: str, spaced: Optional[Set[str]] = None,
) -> List[Tuple[int, str, str]]:
    """返回单位宏前多余空格的命中列表 [(行号, 命中片段, 宏名)]。"""
    if spaced is None:
        spaced = spaced_macros()
    hits: List[Tuple[int, str, str]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        code, _ = _split_comment(raw)
        for m in REDUNDANT_SPACING_RE.finditer(code):
            unit = m.group(2)
            if unit in spaced and not m.group(3):
                hits.append((lineno, m.group(0), unit))
    return hits


def fix_redundant_spacing(
    text: str, spaced: Optional[Set[str]] = None,
) -> Tuple[str, int]:
    """删除单位宏前的多余空格，保留注释与换行；返回 (新文本, 修改处数)。"""
    if spaced is None:
        spaced = spaced_macros()
    out: List[str] = []
    changed = 0
    for raw in text.splitlines(keepends=True):
        if raw.endswith("\r\n"):
            body, end = raw[:-2], "\r\n"
        elif raw.endswith(("\n", "\r")):
            body, end = raw[:-1], raw[-1]
        else:
            body, end = raw, ""
        code, comment = _split_comment(body)

        def repl(m: re.Match) -> str:
            nonlocal changed
            unit, opt = m.group(2), m.group(3)
            if unit in spaced and not opt:
                changed += 1
                return "\\" + unit
            return m.group(0)

        newcode = REDUNDANT_SPACING_RE.sub(repl, code)
        out.append(newcode + comment + end)
    return "".join(out), changed


def check_file(
    tex: Path,
    defined: Set[str],
    suggest: bool = False,
    spaced: Optional[Set[str]] = None,
) -> Tuple[List[str], List[str]]:
    errs: List[str] = []
    warns: List[str] = []
    text = _strip_comments(tex.read_text(encoding="utf-8"))
    for m in set(USED_RE.findall(text)):
        if m not in defined:
            errs.append(f"{tex.name}: 使用了未在 PhyUnit.sty 定义的宏 \\{m}")
    for lineno, matched, unit in find_redundant_spacing(text, spaced):
        errs.append(
            f"{tex.name}:{lineno}: 单位宏 \\{unit} 前有多余空格“{matched}”，"
            "PhyUnit 已自带空格（应直接写 \\" + unit + "）"
        )
    if suggest:
        for pat, rep in SUGGEST_MAP:
            for mm in pat.finditer(text):
                warns.append(f"{tex.name}: 裸单位“{mm.group(0)}”建议改用 {rep}")
    return errs, warns


def collect_tex(paths: List[Path]) -> List[Path]:
    files: List[Path] = []
    for p in paths:
        if p.is_dir():
            for f in sorted(p.rglob("*.tex")):
                if "TikZ" not in f.parts:
                    files.append(f)
        elif p.suffix == ".tex":
            files.append(p)
    return files


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="PhyUnit 单位宏检查")
    ap.add_argument("paths", nargs="*", type=Path, help=".tex 文件或目录；缺省 试卷/")
    ap.add_argument("--suggest", action="store_true", help="对常见裸单位给出建议宏")
    ap.add_argument("--fix", action="store_true",
                    help="删除单位宏前的多余空格（默认预览，配合 --write 写回）")
    ap.add_argument("--write", action="store_true", help="配合 --fix：写回修改")
    args = ap.parse_args(argv)
    if args.write and not args.fix:
        ap.error("--write 需要配合 --fix 使用")
    defined = defined_macros()
    spaced = spaced_macros(defined)
    files = collect_tex(args.paths) if args.paths else collect_tex([ROOT / "试卷"])
    if args.fix:
        total_fix = changed_files = 0
        for f in files:
            text = f.read_text(encoding="utf-8")
            new_text, n = fix_redundant_spacing(text, spaced)
            if not n:
                continue
            total_fix += n
            changed_files += 1
            if args.write:
                f.write_text(new_text, encoding="utf-8")
                print(f"[已修复] {f}：{n} 处")
            else:
                print(f"[待修复] {f}：{n} 处")
                for lineno, matched, unit in find_redundant_spacing(text, spaced):
                    print(f"    - {f.name}:{lineno}: {matched}  →  \\{unit}")
        suffix = "（已写回）。" if args.write else "（预览；加 --write 写回）。"
        print(f"\n修复完成：{changed_files} 个文件、{total_fix} 处{suffix}")
        return 0
    total_err = total_warn = 0
    for f in files:
        errs, warns = check_file(f, defined, suggest=args.suggest, spaced=spaced)
        for w in warns:
            print(f"[提示] {w}")
            total_warn += 1
        if errs:
            total_err += len(errs)
            print(f"[错误] {f}")
            for e in errs:
                print(f"    - {e}")
        else:
            print(f"[通过] {f}")
    if total_err:
        print(f"\n共发现 {total_err} 处问题（{total_warn} 处提示）。")
        return 1
    print(f"\n共检查 {len(files)} 个文件，全部通过（{total_warn} 处提示）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
