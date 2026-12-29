# 新增年份 / 制作一份卷 · 操作 SOP

> 依据 `高考物理真题制作规范.md`、`LaTeX_format_ReadMe.md`、`材料处理与OCR规范.md`。
> 本文件是可勾选清单；命令详见 `docs/编译方法.md`，异常/进度登记见 `异常记录.md` 与 `进度记录.md`。

## A. 制作一份卷（逐卷）

1. **取数**：`python3 tools/json_to_tex.py JSON/<年>/<年_地区>.json`
   （生成 `试卷/<年>/<地区>/<地区>.tex` 初稿与 `figs/`；初稿已自动补缺详解占位、
   非选择题 `\jdanswer`、多图/图片选项；**理综 / 理基节选**加 `--paper-type 理综物理部分`）。
   新建卷目录只需复制一份 `Makefile`（模板见任一已有卷）；`make` / `student` / `teacher`
   会自动执行 `tools/tex_links.py` 在本卷建立软链接（供 TeXStudio 直接编译）。
   > 默认元数据 `%% number` **保留平台原题号**（显示序号由 `enumerate` 自动生成）。
   > 若确需重编号，用 `--renumber`：会写卷级 `%% sourceNumbers`，`check_meta.py` /
   > `check_review.py` 会按该映射回平台原题号比对。
   >
   > **缺卷例外**：无平台 JSON 的缺卷默认不建；仅经维护者明确授权时，可按
   > `异常记录/2008.md`、`2015.md` 的方式以高优先级源 PDF + OCR 生成 JSON，
   > 并在 JSON 顶层 `_sourceNote`、`异常记录/<年>.md`、`进度记录.md` 标注“非平台数据”，
   > 完成答案/图片/双版编译/`make check` 验收。不得把该例外当作默认流程。
2. **材料处理**（有 PDF 时）：`make material PDF=OriginPDF/<年>/<年_地区>.pdf OUT=材料处理/<年>/<地区>`；
   无 PDF 时登记到 `异常记录.md` 的“源文档缺失清单”，仅依 JSON 制作。
3. **逐题校对**：以 `merged.md` / JSON / 原 PDF 为准，核对题干、数据、单位、上下标、公式、选项与答案、
   图片（子图拆分与摆放）、详解；公式编号①②③与评分标准若原卷有则**忠实保留**。
3b. **图片尺寸专项**（如本轮做尺寸重排）：先 `make figsize-status`，**done 的卷直接跳过**；
    再 `make figsize-audit`；JPG 卷先
    `ocrpipe figsize migrate 试卷/<年>/<地区> --write --delete-jpg`，再按 `图片尺寸处理规范.md`
    建立 `figures.map.json` → `figsize-plan` → `figsize-apply --write` → `figsize-check`；
    可直接用 `tools/figsize_unit.sh 试卷/<年>/<地区>`（或 `make figsize-unit UNIT=…`）
    跑完整单卷编排；也可先 `python3 tools/figsize_automap.py … --report --write` 生成
    一对一映射初稿，再对 `sim<0.35` 的条目出对照图人工抽查；
    扫描件只作尺寸参考，不替换 JSON 清晰图。复合图先在 `ocrpipe figsize draft` 用 `--merge`
    合并候选，或在 `figures.map.json` 中写 `"merge": [2, 3]`，或人工定
    `final_width_cm/final_height_cm`；`d > 15%` 必须补 `reference`，
    manifest 不得留 `None×None`。若 automap 后仍有 `None×None`（复合图/整行选项常见），
    先跑 `python3 tools/figsize_merge_fallback.py 试卷/<年>/<地区> --report --write`
    再重跑 plan；未引用图可用 `figsize-plan --skip-unreferenced` 跳过。
    回填前如引用省略 `.png` 扩展名，跑
    `python3 tools/figsize_fix_refs.py 试卷/<年>/<地区> --write`；
    未引用复合图/行内小图不要强行纳入 manifest。双栏扫描页 3.1.1 已能自动检测并默认 1:1；极端版式
    再用 `--columns 1|2` 或 `ocrpipe figsize extract … --scale-mode 1` 覆盖。
    若该卷已有旧试点候选 manifest，先核对 `columns`/`scale_info`；双栏被误判时备份并删除
    `材料处理/<年>/<地区>/pdf_figures/figures.manifest.json` 后重生成，不要直接复用。
    批量收尾用 `make figsize-review ARGS="试卷/<年>"`（可加 `--strict`）核对 `None`/`d>5%`/异常尺寸/未引用图；
    无配图卷（`figs/` 为空、正文无图片命令）无需 manifest，`figsize_status` 视为 done。
4. **图格式**：矢量图优先迁成 PDF（SVG 能迁则迁，不能迁才保留）；保留 SVG 时在 manifest 记录物理尺寸，并在 `.tex` 插图命令写 `w=`/`h=`。同名 SVG+位图先核对内容，复合 SVG 按面板拆分后也优先转 PDF。
5. **规范化排版**：单顶层 `enumerate`；13 项元数据（PDF 补充题加 `% pdf-only: true`）；图片一律 ChoiceQuestion 命令；单位一律 PhyUnit（宏已自带空格，宏前不再加 `\ `/`\,` 等空格）；
   非选择题必须有 `\jdanswer`（多小问）或 `\tkanswer`（填空）；计算题答案 `enumerate` 与小问一一对应、
   实验题答案可手动编号对应；每题一条基本 `\memoanswer{}`。
   （如有**人工手绘 TikZ**：命名与 `figs/<名>` 同名、在 `TikZ/tikz_sources.json` 登记原图、
   正文接入 `\onepicture{TikZ/<名>.pdf}`，见 `高考物理真题制作规范.md` §5.4。）
6. **编译**：在仓库根执行 `make -C 试卷/<年>/<地区> student && make -C 试卷/<年>/<地区> teacher`（两版均须成功）。
7. **自查**：`make -C 试卷/<年>/<地区> check`（结构/元数据、元数据↔JSON、答案对应、单位宏、内容、共性问题、版面、缺字、跨项复查）。
7. **登记**：更新 `进度记录.md` 对应行；在 `异常记录/<年>.md` 登记缺题/缺图/缺详解/公式疑误等
   （统一结构：`## 制作说明` + 状态分区表，`已解决` 置末）；
   `make index`；`make check-docs`。

## B. 新增一个年份

1. `异常记录/` 下复制 `_模板.md` 为 `<年份>.md`（首行改为 `# 异常记录 · <年份> 年`；模板已含统一结构）。
2. `进度记录.md` 新增 `### <年份> 年（N 套）` 小节与表头，逐卷加行（题数、状态、说明、异常链接）。
3. 完成 A 的各卷后执行 `make index`（生成 `试卷/<年份>/README.md`、刷新 README 概要）。
4. `make check-docs` 校验一致；`make progress` 查看含“欠账台账”的概要。

## C. 卷级标记（可选）

放在 `\chapter{…}` 之后、`\begin{enumerate}` 之前（注释，不参与排版；不进入题目元数据块）：

```latex
\chapter{2026年上海}
%% recalled: true          % 回忆版（题目不全）
%% paperType: 理综物理部分  % 特殊卷性质（如理综节选）
```

`make index` 会在年份索引中显示“标记”列。

## E. 交叉校对（存量卷，借助他源成品 PDF）

规范：[`../交叉校对/规范.md`](../交叉校对/规范.md)；总表：[`../交叉校对/交叉校对表.md`](../交叉校对/交叉校对表.md)。

1. `make proofread-plan`（扫描 `ProofreadPDF/` → `交叉校对/mapping.json`，刷新总表）。
1b. `make proofread-source-check`：预检天利/朱/哈尔滨六中分离式源**试卷 ↔ 答案**、刘源/deekur 合订本年份/首题是否错配
   （2025 广东答案册为 2024+2025 合订，“赠2”才是 2025）。纯错配按 `规范.md` 3.4 隔离到
   `ProofreadPDF/_misfiled/`，OCR 材料移到 `交叉校对/材料/_misfiled/`，改用次优先源并登记；
   合订本则定位当年“赠N”部分使用，不要直接改名冒充对应年份。
2. `make proofread-show UNIT=<年>/<地区>` 确认天利/朱/刘/哈尔滨六中/deekur 源文件与映射；映射错改
   `交叉校对/overrides.json` 后重跑 `make proofread-plan`。
3. 以 **天利（2025–2026）> 朱玉亮 > 刘芳 > 哈尔滨六中（1952–1999）> deekur 扫描版（1952–1965）> 本仓库材料**
   为优先级逐题核对题干/选项/答案/公式/单位/配图，
   修正 LaTeX 后双版编译 + `make -C 试卷/<年>/<地区> check`。逐项执行 `规范.md` 第五节：
   - **图片**：ABCD 选项、图甲乙丙丁、图 abcd 逐张独立；图内去图题/标号；正文用 `\ref`
     自动引用、前后留空格，禁止手写“图甲/图1”；尺寸异常按 `图片尺寸处理规范.md` 修正/登记。
   - **公式**：行内、行间统一 `\frac`，禁 `\dfrac`；答案、提示、解析公式编号连续、无悬空。
   - **单位**：一律 PhyUnit（宏已自带空格，宏前不再加 `\ `/`\,` 等空格；`check_units.py` 校验，可 `--fix --write` 修复）；缺宏在外部 `../PhyUnit/` 项目按规范新增并同步手册/文档。
   - **完整性**：题数、小问、答案对应、题目/答案/解析图、公式编号逐项核对；
     逐卷 `%% score` 求和与卷首满分核对。
   - **平台整题缺失/题号错位**（如 2023 福建）：不要按字母序号盲判答案错；按题干内容映射
     确认后，经授权补题（`% pdf-only: true`）并按官方题号重编号，写卷级 `%% sourceNumbers`；
     同步 `paperName`、图片文件名、`figures.manifest/map`、`hq_figmap`、`hq_apply_log`；
     复核全卷总分。详见 `规范.md` §3.5。
   - **合并同号项**：先分清“同一大题多小问”与“不同题误挂同号”；前者 `score` 取各条之和
     （不是末条），JSON 末条可加 `_mergedScore`；后者应拆成独立 `\item` 并按官方题号重编
     （如 2024 北京 Q3/Q4、Q5/Q6），不得合并/求和。收尾跑
     `python3 tools/check_meta.py --merged-score 试卷/<年>/<地区>` 审查未标注/疑似误合并项。
   开始前可先跑 `make proofread-precheck UNIT=<年>/<地区>` 摸清源/状态/未闭合异常与规范问题；
   并跑 `python3 tools/figsize_review.py 试卷/<年>/<地区> --only-issues`，对 `d>5%`/`manual`
   条目逐张与源 PDF 对照（尤其检查裁切是否完整）；完成后用
   `make proofread-precheck UNIT=<年>/<地区> ARGS=--strict-refs` 作引用间距门禁。
   **无源卷**（状态 `无源`）也须用本仓库 `材料处理/`、`OriginPDF/`、JSON 按同一标准自检，
   尤其逐张核对图片裁切完整性；状态仍记 `无源`，在 note 写“已无源自检”，不得写成已交叉校对。
   若该卷有 `ProofreadPDF/HighQualityPic/` 矢量配图：`make hq-match UNIT=<年>/<地区>` →
   **逐张看** `交叉校对/hq_compare/`（重点：选项 A–D 顺序、数值/单位/极性/开关-接线柱、
   答案图归属、同卷跨题错配）→ 在 `hq_figmap/<年>_<地区>.json` 标 `status: "apply"`
   （必要时 `crop`）→ `make hq-apply UNIT=<年>/<地区> ARGS=--write`，并按 HQ PDF 尺寸
   同步 `.tex`/`figures.manifest.json`/`figures.map.json`（规范第十节）。
   HQ 复合图拆成多幅时，不能单幅替换原合图；与源图不符者保留原图并登记。
4. 更新 `交叉校对/status.json`（`未开始/素材就绪/校对中/已完成/待人工核验/无源`）；
   先处理 `异常记录/<年>.md` 中该卷未闭合条目（**能解决的尽量改到“已解决”**，解决不了的
   保留原状态并写明交叉校对结论）；新冲突/异常记入 `异常记录/<年>.md`（类别取现有枚举，
   注明“交叉校对”）。若确认源 JSON 有误，可修改 `JSON/<年>/<年_地区>.json`，但须同步 `.tex`、
   记录依据并重跑 `check_meta.py`/`make check`。更新 `进度记录.md`。
5. `make proofread-table && make proofread-check`；必要时 `make index && make check-docs`。
6. 他源 OCR 极耗时：先 `make proofread-ocr-plan` 看计划，最后再 `make proofread-ocr-batch`。

## D. 提交前

- [ ] `make check` 全绿；`make tools-test` 通过；`make check-docs` 通过。
- [ ] `进度记录.md` / `异常记录/<年>.md` 已更新；`make index` 已刷新。
- [ ] 无编译产物入库（`*_学生版.pdf`/`*_教师版.pdf`/日志/`svg-inkscape/` 已忽略）；**`试卷/**/figs/*.pdf` 是源图，必须入库**。
