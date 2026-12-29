# tools 脚本索引

本项目所有脚本集中在 `tools/`，供**真题制作**与**材料处理**使用。根目录 `Makefile`
封装了常用入口，见 `README.md`「编译方法」。

## 一、制作主流程

| 脚本 | 用途 | 典型用法 |
| :--- | :--- | :--- |
| `json_to_tex.py` | 由平台 JSON 生成某卷 LaTeX **初稿** + 图片素材（复制到 `试卷/…/figs/`；HTML/公式经 `html2latex.py` 转换）。支持：缺 memo 占位、非选择题自动 `\jdanswer`、同题多图 `\twopicture`、图片选项 `\fourchoices[ispicture=true]`、`--paper-type` 卷级标记；`--renumber` 重编号并写 `%% sourceNumbers`（`check_meta`/`check_review` 据此映射回原题号） | `python3 tools/json_to_tex.py JSON/2026/2026_湖北.json` |
| `html2latex.py` | HTML（含 MathJax 公式）→ LaTeX 的 **DOM 转换器**（由 `json_to_tex.py` 调用；移植自 texgen，正确处理上下标、表格、公式片段合并与字符映射） | 见 `test_html2latex.py` |
| `check_paper.py` | 试卷**规范自查**：文档骨架（含两版开关 `\gkver`）、13 项元数据顺序、图片命令、引用标签、图片存在、每题基本详解 | `python3 tools/check_paper.py 试卷/2025/湖北/湖北.tex` |
| `check_meta.py` | **元数据 ↔ 平台 JSON 逐字段一致**（防转换漂移，含选择题 `%% answer`；`% pdf-only: true` 的 PDF 补充题跳过比对；合并同号项支持 JSON 末条 `_mergedScore`，`--merged-score` 可审查未标注项并提示各条 score 合计；该提示仅为线索：平台同题 A/B 变体重复项不应简单求和，异题误挂同号（如 2024 北京 Q3/Q4）应拆分而非合并） | `python3 tools/check_meta.py 试卷/2000/上海/上海.tex` |
| `check_formula_numbers.py` | **解析公式编号检查**：只识别公式编号（过滤 `①过程`、`图象为②`、小问标签），要求 ①–⑳ 从 ① 起连续、无悬空引用 | `python3 tools/check_formula_numbers.py 试卷/` |
| `check_answers.py` | **非选择题答案对应**：必须有 `\jdanswer`/`\tkanswer`；计算题比对小问数与 `\jdanswer` 项数，实验题（typeId=4）免项数比对（答案可手动编号） | `python3 tools/check_answers.py 试卷/` |
| `check_units.py` | **PhyUnit 宏检查**：`\Uxxx` 是否均已定义；**单位宏前是否多余空格**（PhyUnit 已自带空格，`\ `/`\,`/`\quad`/`~` 等会被拦截；`--fix --write` 可批量删除）；`--suggest` 给出裸单位建议宏 | `python3 tools/check_units.py 试卷/`；`--fix --write` 修复多余空格 |
| `tex_to_json.py` | 由成品 `.tex` **反向抽取档案 JSON**（元数据/题干/答案/详解），`--compare` 与平台 JSON 核对 | `python3 tools/tex_to_json.py 试卷/2000/上海/上海.tex --compare JSON/2000/2000_上海.json` |
| `check_content.py` | 试卷**内容书写检查**：裸单位（应用 PhyUnit）、图片充当公式；并提示段落未分行 / 中英文间距（见 `LaTeX_format_ReadMe.md`） | `python3 tools/check_content.py 试卷/` |
| `check_layout_cmds.py` | **版面微调命令检查**：禁止原生 `\newpage`/`\clearpage`/`\vfill`/`\vfil`/`\hfil`，应改用 ChoiceQuestion 仅学生版生效的 `\Snewpage` 等（并报出已移除的旧 `\gk*` 命令；见 `LaTeX_format_ReadMe.md` 第 34 条） | `python3 tools/check_layout_cmds.py 试卷/` |
| `textfix/` | **共性问题正则修正模块**（数字间全角冒号、行内公式连字符、`\dfrac`→`\frac`），默认只检查、`--write` 写回 | `python3 tools/textfix/textfix.py --check 试卷/` |
| `tex_links.py` | 为各卷目录创建指向根公共文件（`gaokaozhenti.cls`/`PhyUnit.sty`/`ChoiceQuestion.sty`）的相对软链接（各卷 Makefile 的 `make`/`student`/`teacher` 会**自动执行**，便于 TeXStudio 直接编译） | `python3 tools/tex_links.py` |
| `gen_index.py` | **索引/进度生成与共享库**：扫描 `试卷/`，生成 `试卷/<年>/README.md`、刷新 README 进度概要、回填 `进度记录.md` 题数与总览概数（`--check` 校验）；图片数只统计 `figs/` 下非隐藏文件，不计 `.ocr_before/` 等备份 | `python3 tools/gen_index.py --write`（`make index`） |
| `review_to_ledger.py` | 由**复核结果 JSON** 生成/更新 `异常记录/<年>.md` 台账（按 `地区/题号/类别/问题` 去重、更新状态；按状态并入对应分区、状态变化时移动分区） | `python3 tools/review_to_ledger.py 复核结果.json --write` |
| `check_docs_text.py` | **文档体检**：扫描根 / `docs/` / `tools/` / `交叉校对/` 的 Markdown，检查过时 `cd` 用法与失效相对链接 | `python3 tools/check_docs_text.py` |
| `check_docs.py` | **文档一致性校验**：`进度记录.md` ↔ `试卷/` 双向一致、状态取值、题数相符、年份索引与 `异常记录/<年>.md` 表头/状态规范及**统一结构**（制作说明 + 状态分区顺序，已解决置末） | `python3 tools/check_docs.py`（`make check-docs`，已接入 `make check`） |
| `status.py` | **各年份进度概要**：套数、题数、进度表“已完成”计数 | `python3 tools/status.py`（`make progress`） |

> **并行编译包装**：`bin/inkscape` 用 `flock` 串行化 Inkscape 调用，规避 `make -jN` 并发时
> `Gio::DBus::Error` 崩溃；各卷 Makefile 已把 `tools/bin` 加入 `PATH`，无需手动调用
> （无 `flock` 的系统退化为直接调用，此时应串行编译）。

## 一之二、交叉校对（他源成品 PDF）

规范见 [`../交叉校对/规范.md`](../交叉校对/规范.md)；素材 `ProofreadPDF/` 与
`交叉校对/材料/` 本地忽略，映射/状态/总表入库。

| 脚本 | 用途 | 典型用法 |
| :--- | :--- | :--- |
| `proofread.py plan` | 扫描 `ProofreadPDF/` 与本仓库 `试卷/`，按 `交叉校对/overrides.json` 生成 `交叉校对/mapping.json`，并补齐 `status.json` 默认条目 | `make proofread-plan` |
| `proofread.py rename` | 源树内就地规范化重命名（`<年>_<地区>.pdf` / `_答案.pdf`；默认预览，`--apply` 执行，`--revert` 回滚），原文件名写入 `rename_manifest.json`（可回滚、幂等） | `make proofread-rename-apply` / `proofread-rename-revert` |
| `proofread.py table` | 由 `mapping.json` + `status.json` 生成 `交叉校对/交叉校对表.md`（按年份分组；含“无源可校”“源有而我无”清单） | `make proofread-table` |
| `proofread.py check` | 校验 mapping↔试卷、源文件存在、status 取值/键、总表是否最新；并调用 `source-check` | `make proofread-check` |
| `proofread.py source-check` | 扫描各源：分离式（天利/朱/哈尔滨六中）比较**文件名年份、试卷首年份、答案首年份**；合订本（刘源/deekur）按可用题号标记抽检（旧扫描无标记时跳过）；检出答案册/试卷年份错配（如 2025 广东答案册为 2024+2025 合订，需定位“赠2”2025 部分；含“赠N 本年”的合订本不误报）；`--warn` 只提示，`--verbose` 列出正常项 | `make proofread-source-check` |
| `proofread.py source-content-check` | 内容级同卷预检（候选提示）：`[title-region]` 卷首地区与仓库不符、`[marker]` 复原版/模拟卷/回忆版标记、`[answer-key]` 答案速查/朱源逐题答案与仓库答案一致率过低、`[key-unparsed]` 答案册无答案速查且逐题答案未解析（需人工抽题）；支持 `--year/--source/--strict` | `make proofread-source-content-check ARGS="--year 2026"` |
| `proofread.py show` | 查看某卷对应天利/朱/刘/哈尔滨六中/deekur 源文件、置信度、备注、校对状态、源 JSON 路径，以及 `异常记录/<年>.md` 中该卷未闭合/已解决条目 | `make proofread-show UNIT=2024/辽宁` |
| `proofread.py tokens` | 打印源文件名解析出的年份/地区 token（调试别名） | `python3 tools/proofread.py tokens` |
| `make proofread-precheck` | 交叉校对预检：`proofread-show` + `check_review.py --ref-audit`（`\ref` 间距、手写图号）+ 全卷 `make check`；`ARGS=--strict-refs` 作完成前门禁 | `make proofread-precheck UNIT=2024/辽宁` |
| `check_batch_totals.py` | 年度批次分值/同号合并审查：比对 `.tex` `%% score`、JSON 同号各条之和与 `_mergedScore`，标注选考卷原始和；`--strict` 存在硬性不一致时退出 1 | `python3 tools/check_batch_totals.py 试卷/2022 --strict` |

`交叉校对/overrides.json` 的 `ignore` 支持全局 token 或按年 `"年/token"`，用于排除同套异名重复源；
`hq_ignore` 同理用于排除重复的 HighQualityPic 文件夹（仅影响 HQ 映射）。修改后跑 `make proofread-plan` / `make hq-plan`。

他源 OCR（复用外部 `ocrpipe`；输出到 `交叉校对/材料/<源>/<年>/…`）：

```bash
make proofread-ocr-plan     # 只 dry-run 列计划
make proofread-ocr-batch    # 全量识别（极耗时，最后再启动；ARGS 可传 --only）
```

### HighQualityPic 高质量矢量配图

规范见 [`../交叉校对/规范.md`](../交叉校对/规范.md) 第十节。素材 `ProofreadPDF/HighQualityPic/`
（本地忽略）是朱玉亮 1978–2024 + 天利 2025–2026 的逐图矢量 PDF；文件夹先规范化为
`<年>_<地区>[_答案]`，文件按来源规范化为 `…_FmN.pdf`（朱）或
`…_p<页>_Fm<图号>.pdf`（天利，保留页号避免跨页重名）。

| 脚本 | 用途 | 典型用法 |
| :--- | :--- | :--- |
| `hqpics.py plan` | 扫描 HQ 文件夹 → `交叉校对/hq_mapping.json` + `HighQualityPic表.md` | `make hq-plan` |
| `hqpics.py rename` | HQ 文件夹/文件规范化（`--apply` 执行，`--revert` 回滚），写 `hq_rename_manifest.json` | `make hq-rename-apply` |
| `hqpics.py match` | 渲染 HQ 与现有 `figs/`，一对一匹配，写 `hq_figmap/<年>_<地区>.json` 与对照图（本地忽略） | `make hq-match UNIT=1978/全国` |
| `hqpics.py apply` | 按 figmap 中 `status: "apply"` 替换图片：备份旧图、复制 HQ PDF、回填 `.tex` 尺寸、更新 manifest/map、记 `hq_apply_log.json`，并清理被替换图的过时 `.recrop.json` 条目 | `make hq-apply UNIT=1978/全国 ARGS=--write` |
| `hqpics.py check` | 校验 mapping/表/figmap/重命名清单/apply 日志；**双向**校验 figmap `applied` ↔ 日志（含回退后日志残留），并检查 HQ 是否属于本卷、同一 HQ 是否被多图无 crop 复用 | `make hq-check` |
| `memo_coverage.py` | 统计 `\memoanswer` 占位，并检查朱/刘/天利/哈尔滨六中/deekur 答案册（合并本）是否含【解析】，给出补全建议；deekur 合订多为“解/答案/评分标准”，不一定有【解析】标记 | `make memo-coverage ARGS="2015"` |

- 支持 `\onepicture` 与 `\twopicture`…`\ninepicture`、`\fourchoices[ispicture=true]`
  的自动路径/尺寸更新；其他图片命令会跳过并提示人工处理。
- 图内“图1/甲”等编号可用 figmap 的 `crop: [x0,y0,x1,y1]` 裁除；尺寸取裁剪后 PDF。
- 低分匹配必须人工看 `交叉校对/hq_compare/` 对照图，不得直接全量 `--mark-apply`。
- `apply` 成功后对应条目自动改为 `applied`；重新 `match` 需 `--force`，避免覆盖已替换结果。
- `apply` 支持同 stem（`07.png→07.pdf`）与 `_an` 兄弟图（如 `07_an.png`）；若仍提示“未支持的
  图片引用”，先确认是否真的有 `\twopicture`/`\fourchoices[ispicture=true]` 等未改写引用。

## 二、材料处理（PDF → Markdown / 图片）

> 角色固定：**OvisOCR3 底本 + PaddleOCR-VL 验证 + pdftotext 旁证**；详见
> [`../材料处理与OCR规范.md`](../材料处理与OCR规范.md)。

| 脚本 | 用途 | 典型用法 |
| :--- | :--- | :--- |
| 外部 `ocrpipe`（OCRPipeLine） | **统一 OCR 流水线**：OvisOCR3 + PaddleOCR-VL，`text→images→paddle→ovis→merge→check`；逐页 `raw/structured/layout/pages` 源数据、批量、断点续跑、Paddle 自动分片/自动启停 | `make material PDF=… OUT=…`；`make ocr-batch ARGS="--auto-serve"` |
| `ocrpipe serve start` / `ocrpipe serve stop` | 启动 / 关闭 PaddleOCR-VL 服务（默认端口 8203；`--auto-serve` 自动调用） | `ocrpipe serve start` |
| `ocrpipe merge` | 以 Ovis 为底本合并三路，生成/校验 `merged.md` | `ocrpipe merge --root 材料处理` |
| `ocrpipe images` | `pdfimages -all` 无损提取原 PDF 内嵌图；纯矢量页可加 `--render` | `ocrpipe images --root 材料处理 --render` |
| `ocrpipe check` | 四要素/图片引用/逐页源数据/底稿漂移 | `ocrpipe check --root 材料处理` |

环境（可用环境变量覆盖，见脚本头）：

- `CONDA_ROOT=/opt/anaconda`；`OVIS_ENV=ovis_ocr`、`PADDLE_ENV=BaiduPaddle`；
- `OVIS_MODEL`（OvisOCR3 模型目录，默认 `/home/shui/AI/ATH-MaaS/OvisOCR3`）；
- PaddleOCR-VL pipeline：`PADDLE_PIPELINE`（示例 `~/myservice/OCR/PaddleOCR/my_PaddleOCR-VL-1.6.yaml`）；
- poppler：`pdftotext` / `pdfimages`。

## 三、多子图裁剪（依赖外部 **splitpicture**）

| 脚本 | 用途 |
| :--- | :--- |
| `ocrpipe recrop` | 按 recipe（`.recrop.json`）用 splitpicture 裁剪内嵌图 → 回填 `figs/`；并生成 `crop_compare/` 前后对比、`crop_preview/` 只读叠加预览 |
| `ocrpipe match` | 旧 `figs/*` → 源内嵌图/裁剪框 匹配草表（分诊，仅候选） |
| `ocrpipe check-recrop` | 校验 `.recrop.json` 的 source/rect/target 与 `figs/` 结构/尺寸/文件头一致 |

常用：`scan`（分诊）→ `split`/`labels`（预览框）→ 写 recipe → `preview`（叠加核对）
→ `apply`（裁剪回填）→ 打开 `crop_compare/` 逐张核对。
`splitpicture` 需在 `PATH`，或用 `SPLITPICTURE=/path/to/splitpicture` 指定。

> **splitpicture 的完整用法（三种检测模式、标签擦除、CLI/GUI、调参与难例）见
> [`splitpicture使用说明.md`](splitpicture使用说明.md)。**

## 四、TikZ 重绘核对

| 脚本 | 用途 |
| :--- | :--- |
| `ocrpipe tikz-compare` | 生成「左＝原图 / 右＝重绘 TikZ」对比图到 `tikz_compare/`，供人工逐张核对；**默认**也为**未接入正文/未登记**的 `TikZ/*.tex`（“只上传 TikZ 文件夹”）出图（原图按 `TikZ/originals/<名>` → `figs/<名>` **同名**自动推断，`.svg` 自动渲染）；`--no-orphans` 可只处理已接入的 |
| `ocrpipe check-tikz` | 校验 `TikZ/tikz_sources.json` 的登记与 `TikZ/*.pdf` 引用一致；并提示**已上传但未被引用、也未登记**的 `TikZ/*.tex`（不推荐做法；若同名 `figs/` 原图缺失会额外告警） |

登记文件 `试卷/<年>/<地区>/TikZ/tikz_sources.json` 格式：

```json
{
  "entries": [
    { "tikz": "01", "original": "试卷/2026/湖北/TikZ/originals/43162.png",
      "note": "2026 湖北第 4 题 v–t 图，人工重绘" }
  ]
}
```

- `tikz`：`TikZ/<tikz>.pdf` 的文件名（去扩展名）；
- `original`：相对项目根的原图路径（**必须存在**）；确无原题图者写 `null`（如自编题）。
  **原图已在 `figs/` 时直接指向** `试卷/<年>/<地区>/figs/<名>.png` 即可（`figs/` 已入库，
  **无需**再建 `TikZ/originals/`）。仅当原图不在 `figs/` 时，才把原图**随源码入库**到该卷
  `TikZ/originals/<名>.png`（原为矢量图时用 `pdftoppm`/Inkscape 渲染为 PNG）再指向它。
- 命名：`TikZ/<名>.tex` 建议与 `figs/<名>` **同名**；有登记且正文已接入时可用其它名，但不推荐。

## 五、图片尺寸（重排）

详见根目录 [`../图片尺寸处理规范.md`](../图片尺寸处理规范.md)。

| 脚本 | 用途 | 典型用法 |
| :--- | :--- | :--- |
| `figsize_audit.py` | 全库/分卷审计图片尺寸现状（只读）：源 PDF、材料、SVG/JPG、recipe、`figures.manifest.json`、当前尺寸键覆盖情况；跳过 `figs/.ocr_before/` 等隐藏目录；标记 `dual_format`（同名 SVG+位图）与 `unreferenced`（未被 tex 引用） | `python3 tools/figsize_audit.py`；`make figsize-audit ARGS="--json /tmp/opencode/figsize-audit.json"` |
| `figsize_automap.py` | 自动生成 `figures.map.json`：去白边图像相似度 + 完整纵横比组成代价矩阵，一对一匈牙利指派；只接受 `sim≥0.20` 且 `d≤15%` 的候选（可调），其余留给 `--keep-current`；`--report` 打印每张资产匹配情况，`sim<0.35` 建议人工抽查 | `python3 tools/figsize_automap.py 试卷/2026/北京 --report --write`；`make figsize-automap ARGS="试卷/2026/北京 --report --write"` |
| `figsize_unit.sh` | 单卷编排：JPG→PNG、候选生成（无候选时）、automap、plan、merge fallback、fix-refs、apply/check、双版编译与 `make check`；默认跳过 done 卷，日志写 `/tmp/opencode/figsize_logs/` | `tools/figsize_unit.sh 试卷/2026/北京`；`make figsize-unit UNIT=试卷/2026/北京 ARGS='--force --skip-compile'` |
| `figsize_merge_fallback.py` | 为 `missing_source` 复合图回退生成 merge：枚举同页 free candidates 的 1–4 组合，渲染 union bbox 与资产做相似度，选最佳组合写回 map；未引用图跳过 | `python3 tools/figsize_merge_fallback.py 试卷/2023/湖南 --report --write`；`make figsize-merge-fallback ARGS="…"` |
| `figsize_plan.py` | 按人工 `figures.map.json` + 候选 manifest 生成 `figures.manifest.json`，应用 5%/15% 纵横比规则与 17cm 上限；`reference=width/height` 可人工指定基准；`merge: [1,2]` 可合并同页候选；无候选时可用 `final_width_cm/final_height_cm` 直接定尺寸；`--skip-unreferenced` 可跳过未引用 figs；缺少最终尺寸时告警 | `python3 tools/figsize_plan.py 试卷/2000/天津 --write` |
| `figsize_fix_refs.py` | 给实际为 PNG 的无扩展名引用补 `.png`（仅当同名 `.svg` 不存在），消除外部 `ocrpipe figsize check` 的“未找到尺寸键”误报；默认预览 | `python3 tools/figsize_fix_refs.py 试卷/2025/河南 --write`；`make figsize-fix-refs ARGS="试卷/2025/河南 --write"` |
| `figsize_apply.py` | 只按 manifest 回填 `.tex` 尺寸键，不改未登记图片；默认预览；`--write` 同时给登记 PNG 写 `pHYs` | `python3 tools/figsize_apply.py 试卷/2000/天津 --write` |
| `figsize_check.py` | 校验 manifest ↔ `.tex` 尺寸键，并校验 PNG `pHYs`、PDF `MediaBox` 与 SVG 纵横比；`--strict-assets` 拒绝 SVG | `python3 tools/figsize_check.py 试卷/2000/天津` |
| `figsize_status.py` | 列出图片尺寸 done / todo；done = manifest 存在且 check 全绿，**或该卷无配图**（`figs/` 为空且正文无图片命令）；全面铺开时跳过 | `python3 tools/figsize_status.py --only-todo`；`make figsize-status` |
| `figsize_review.py` | 批量复核清单（只读）：列出缺 manifest、`None` 尺寸、`d>5%`、异常尺寸（宽<0.3/高<0.2/>17cm）、超 17cm 缩放、未引用 figs；`--check` 可同时跑 `figsize_check` | `python3 tools/figsize_review.py 试卷/2000 试卷/2001 --only-issues`；`make figsize-review ARGS="试卷/2000 试卷/2001"` |
| 外部 `ocrpipe figsize` | 3.1.1：`probe/layout/draft/extract/measure/migrate/apply/check/status/svg-to-pdf`；PNG/PDF/SVG 混合资产，manifest 安全模式 | 见 [`../OCR识别转换流程说明.md`](../OCR识别转换流程说明.md) |
| 外部 `ocrpipe figsize migrate` | JPG → PNG（只转一次，更新 `.tex` 引用；`--delete-jpg` 删除旧 JPG） | `ocrpipe figsize migrate 试卷/2024/北京 --write --delete-jpg` |

> `figures.map.json`、`figures.manifest.json` 均为本地工作文件，已在 `.gitignore` 忽略。

**已知坑（2026-11-22 第二轮试点）**

- `figsize_apply.py` / `figsize_check.py` 已修复“原命令没有尺寸选项”时漏解析、漏补方括号的问题；
  对应回归测试在 `test_figsize_tools.py`。
- `figsize_check.py` 现在同时校验 PNG `pHYs`、PDF `MediaBox` 与 SVG 纵横比；`--strict-assets` 可要求 SVG 必须先迁 PDF；若提示缺 pHYs，
  先跑 `figsize_apply.py --write`。`figsize_audit.py` 已跳过隐藏备份目录，并标记
  `dual_format` / `unreferenced`，处理前先核对是否可改用 SVG。
- OCRPipeLine 3.1.1 起外部 `figsize apply/check/status/measure` 已支持 manifest 安全模式；
  本仓库 Makefile 仍用本地包装，便于统一 5%/15% 阈值与离线运行；交叉验证用
  `make figsize-check-ext UNIT=…` / `figsize-apply-ext UNIT=…` / `figsize-status-ext`。
- OCRPipeLine 3.1.1 已修复多页 PDF `extract` 错页（`pages[]` 被展平）；如仍复现，
  用 `--debug-pages` 打印页码/rect/输出路径，并提供 `--keep-temp` 的中间文件。
- 复合图与候选拆分不一致时，用 `ocrpipe figsize draft --merge` 或 `final_width_cm/final_height_cm`
  人工定尺寸；`d > 15%` 的条目必须补 `reference`，否则 manifest 会出现 `None×None` 且不会被回填。
- **双栏扫描页**（如 2003 全国理综旧课程）：OCRPipeLine 3.1.1 已能自动检测双栏并默认 1:1；
  极端版式仍可用 `--columns 1|2` 或 `--scale-mode 1` 覆盖。
- `figsize_audit` / `figsize_plan --keep-current` 均跳过 `figs/.ocr_before/` 等隐藏备份目录；
  统计“实际引用图数”时仍以 TeX 引用为准。

**已知坑（2026-11-23 批量铺开：2026–2013、1978–2003）**

- **映射必须一对一**：早期逐张取最优候选会把多个子图/选项图映射到同一个候选（尤其 A–D
  四选项），造成尺寸系统性偏差。`figsize_automap.py` 用匈牙利算法做全局一对一指派；
  若无候选，不要硬套，交给 `figsize_plan --keep-current`。
- **相似度低不等于映射错，但必须抽查**：`sim<0.35` 的条目（矢量渲染差异、白边/标注不同）
  应出「资产 vs 候选」对照图人工确认；`d>15%` 的条目按 `reference` 人工裁定。
- **SVG 根标签可能是 `<ns0:svg …>`**：`figsize_plan.py` / `figsize_check.py` 已支持带命名
  空间前缀的根标签（2026 江西选项 SVG），并有回归测试。
- **SVG 无 width/height/viewBox**：若仅有 `<clipPath><rect …></clipPath>`（如 2020 全国理综Ⅰ
  `04a–04d.svg`），已回退用裁剪矩形求纵横比；但外部 `ocrpipe figsize check` 仍可能报
  “SVG 纵横比无法确定”，此时优先用 Inkscape 转 PDF 并改引 `.pdf`。
- **无扩展名 PNG 引用**：`\\onepicture{figs/02_an}` 本地检查可通过，但外部 check 会误报；
  用 `figsize_fix_refs.py` 补 `.png`（不要给 `\\includesvg{figs/05}` 补，脚本已排除同名 SVG）。
- **未引用图 / 行内小图**：`figs/.ocr_before` 外仍可能有被拆分替代的复合图或
  `\\includesvg[height=1.1em]` 行内符号。它们不应强行纳入 manifest；可保留源文件、
  在异常记录登记后从 manifest 排除（`figsize_check` 会报“未找到尺寸键”）。
- **旧候选 manifest 可能没有 `candidate` 字段**：`figsize_automap.py` / `figsize_merge_fallback.py`
  已按 `figures[]` 的 1 基序号回退（试点卷常见）；不要再手工补 `candidate` 字段。
- **`--force` 会重跑已完成卷**：automap 可能把试点的人工映射降级为 keep-current；除非明确要重做，
  否则让 `figsize_unit.sh` 默认跳过 done 卷。
- **`--keep-current` 不会给“有引用但完全无尺寸键”的图造尺寸**：若 automap 留空，
  plan 会得到 `None×None`。先跑 `figsize_merge_fallback.py`（复合图/整行选项），
  再 `figsize_plan --keep-current`；仍无候选时手工给 `final_width_cm/final_height_cm`。
- **未引用图会反复被加回**：`figsize_plan --keep-current` 会重新加入未引用 figs；
  用 `--skip-unreferenced`（或 plan 后手动过滤）避免 `figsize_check` 报缺尺寸键。
- **旧候选 manifest 可能带错误 scale**：`figsize_unit.sh` 若发现
  `材料处理/.../pdf_figures/figures.manifest.json` 已存在会直接复用。旧试点或误判双栏的候选
  可能整体放大 1.86 倍（如 2000 苏浙吉）。先看候选 `columns`/`scale_info`；确属误判时备份并
  删除旧候选 manifest，重跑 `layout/draft/extract` 并加 `--scale-mode 1` 或 `--columns`。
- **新生成候选也可能 scale 误判**：2004 全国理综Ⅰ 新候选 `content_mm=105`（实际约 164mm），
  整卷放大 1.617×。生成候选后先核对 `content_mm`/主栏宽，异常时用 `--scale-mode 1` 重生成。
- **无配图卷**：`figs/` 为空且正文无图片命令的卷（如 2001 广东综合）无需 manifest；
  `figsize_status.py` 从 2026-11-23 起将其判为 done（reason=无配图）。
- **`.recrop.json` source 扩展名过期**：重新提取 `pdfimages` 后常见 `.png` ↔ `.jpg` 变化，
  `check-recrop` 报“source 不存在或非图片”时，把 source 改为现存同名文件即可，不要删 recipe；
  2026-11-23 已修 2017/11月浙江、2017/4月浙江、2020/7月浙江、2021/6月浙江。
- **批量验收用 `figsize_review.py`**：每批先 `--strict` 看 issue（缺 manifest / `None` / 异常尺寸），
  再人工处理 `d>5%` 与未引用图；不要只依赖 `figsize_status`。全库收尾再跑一次
  `figsize_review 试卷 --strict`；异常尺寸阈值（宽 0.3/高 0.2cm）只是提示，
  刻度条等细长图可能合法（如 2014 上海 `10.svg` 0.37×4.00cm），须人工确认。

## 六、检查项汇总

**每卷目录** `make check` 按下列顺序执行（与各卷 `Makefile` 的 `check` 目标一致）：

1. `check_paper.py`（结构 / 13 项元数据 / 图片命令 / 标签 / 答案；并提示 `\onepicture` 有 label 无 num、同题重复引用同一图）；
2. `check_content.py`（内容：裸单位 / 图片公式 / 数学模式内 CJK / `\mathrm{汉字}`，并提示段落分行、中英文间距）；
3. `textfix/textfix.py --check`（共性问题：全角冒号、公式连字符、en/em 破折号、`\dfrac`）；
4. `check_layout_cmds.py`（版面微调命令：禁止原生断页 / 撑开命令，并报出已移除的旧 `\gk*` 命令）；
5. `check_glyphs.py`（编译日志缺字 `Missing character`，如 `\mathrm` 内汉字丢字）；
6. `check_review.py`（成品跨项复查：解析引图必在、选择题三处答案一致、与 JSON 答案一致、`\ref` 已定义、重复标签、公式编号悬空、占位详解计数；`% pdf-only: true` 的补充题跳过 JSON 答案比对。可选 `--ref-audit` 检查 `\ref` 前后空格与手写“图甲/图1”，`--strict-refs` 把间距问题升级为错误；`make proofread-precheck` 已接入）；
7. `check_meta.py`（元数据逐字段与平台 JSON 一致）；
8. `check_answers.py`（非选择题答案命令与小问对应）；
9. `check_formula_numbers.py`（解析公式编号 ①②③… 连续、无悬空引用）；
10. `check_units.py`（`\Uxxx` 是否已在 `PhyUnit.sty` 定义，以及单位宏前是否有多余空格）。

**根目录** `make check` 在各卷之上再执行：

11. `ocrpipe check-tikz`（TikZ 原图登记 / 未接入的“孤儿源” / 引用却缺 `.tex` 源）；
12. `ocrpipe check-recrop`（裁剪 recipe；并提示孤儿 figs）；
13. 外部 `ocrpipe check`（材料完整性：四要素 / 图片引用 / 逐页源数据 / 底稿漂移）；
14. `check_glyphs.py`（全库编译日志缺字兜底）；
15. `check_review.py`（全库成品跨项复查兜底）；
16. `check_docs.py`（进度 / 年份索引 / 异常记录 文档一致性，`make check-docs`）；
17. `check_docs_text.py`（文档体检：过时 `cd` 用法、失效相对链接）。

> `make check YEAR=2000` 只查该年；`make check-changed` 只查工作树**未提交**改动
> （审查他人 PR 分支用 `make pr-check`）；`make ci` 抽样构建 + 全量自查。

## 七、tools 单元测试

```bash
make tools-test
# 等价于：
python3 -m unittest tools.textfix.test_textfix \
    tools.test_check_content tools.test_check_review tools.test_gen_index \
    tools.test_json_to_tex tools.test_html2latex tools.test_check_meta \
    tools.test_check_answers tools.test_check_units \
    tools.test_check_formula_numbers tools.test_review_to_ledger tools.test_tex_to_json
```

覆盖正则规则（含裸单位）/ 引用风格（`\ref` 间距、手写图号）/ 批量映射 / 裁剪 recipe /
TikZ 登记 / 图片匹配 / 无损提图 / 裁剪回填 / 元数据·JSON 一致性 / 非选择题答案对应 /
单位宏 / 反向抽取 / 索引生成 / HTML→LaTeX 转换（公式片段合并、上下标、表格、图片命名）
等纯函数与端到端逻辑。
