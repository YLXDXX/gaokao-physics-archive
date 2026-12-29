# AGENTS.md

给在本仓库工作的 AI / 协作者：**动手前先读本文件**，再读
`高考物理真题制作规范.md`（核心）、`LaTeX_format_ReadMe.md`（排版）、
`材料处理与OCR规范.md`（材料/OCR）、`图片尺寸处理规范.md`（图片尺寸重排）、
`docs/新增年份SOP.md`（操作清单）。

> **工具使用与权限（所有会话，含子代理，均须遵守）**：
> ① 一律在**仓库根**执行命令，用 `make -C 试卷/…`，**不要 `cd`、不要用 `..`**；
> ② 临时文件与 **PDF 渲染页只写 `/tmp/opencode/`**；
> ③ 文件读写优先用 Read/Glob/Grep/Edit/Write，不要用 Bash 的 `cat/find/grep/sed` 代替；
> ④ 派发子任务时须在 prompt 中写明以上各点。
> 详细说明见 [`docs/AGENTS.md`](docs/AGENTS.md)（由**本地、不入库**的 `opencode.json`
> 经 `instructions` 加载；无该文件时以本段为准）。

## 仓库是什么

高考物理真题 LaTeX 档案库：每年/地区一份**可独立编译**的文档，
一份源文件经 `\gkver` 开关生成**学生版 + 教师版**；
题目均有元数据、答案与详解，图片一律用 `ChoiceQuestion` 命令，单位用 `PhyUnit`。

## 目录约定

- `试卷/<年>/<地区>/`：`<地区>.tex`、`Makefile`、`figs/`、`TikZ/`；`试卷/<年>/README.md` 为年份索引（**自动生成**）。
- `JSON/`、`OriginPDF/`、`材料处理/`：**本地、Git 忽略**（源数据与 OCR 产物）。
- `ProofreadPDF/`：**本地、Git 忽略**的交叉校对他源成品 PDF（天利 2025–2026、朱玉亮 1978–2024、刘芳 1978–2026）。
- `交叉校对/`：交叉校对规范、映射、状态与总表（**入库**；`材料/` 本地忽略）。
- `进度记录.md`：逐卷进度明细（人工维护表）；`异常记录/<年>.md`：按年异常（统一结构：
  `## 制作说明` + 状态分区表，待补充 → 待处理/处理中 → 待人工核验 → 已解决）；
  `异常记录.md`：总索引 + 跨年份说明。
- `docs/`：从 README 移出的编译方法与运行环境。
- `tools/`：转换、材料、检查、索引脚本；`tools/bin/`：并行编译包装（见 `tools/README.md`）。
- **OCR / 切图 / 尺寸 / TikZ 对比由独立 OCRPipeLine 提供**（`ocrpipe`，默认 `~/.local/bin/ocrpipe`）；
  本仓库不保留 OCR 流水线与切图程序，只保留使用说明软链接 `OCR识别转换流程说明.md`。

## 制作一份卷的固定顺序

```bash
python3 tools/json_to_tex.py JSON/<年>/<年_地区>.json        # 1 初稿 + 图片
# 2 对照 材料处理/<年>/<地区>/merged.md、原 PDF 逐题校对重写
# 2.5 图片尺寸专项（可选）：先 make figsize-status 跳过 done；再 figsize-audit /
#     单卷可直接 tools/figsize_unit.sh 试卷/<年>/<地区>（或 make figsize-unit UNIT=…）；
#     也可分步 figsize-automap（sim<0.35 抽查）/ figsize-merge-fallback（None×None 时）/
#     figsize-fix-refs / figsize-plan / figsize-apply / figsize-check；见 图片尺寸处理规范.md
#     批量收尾：make figsize-review ARGS="试卷/<年>"；全库收尾 ARGS="试卷 --strict"
make -C 试卷/<年>/<地区> student && make -C 试卷/<年>/<地区> teacher   # 3 两版编译
make -C 试卷/<年>/<地区> check                                # 4 自查（须 0 错误）
```

> 统一在**仓库根**执行命令，用 `make -C 试卷/…` 进入卷目录；**不要** `cd`。
> 新建卷目录时复制一份 `Makefile`（模板见任一已有卷）即可；`make`（含 `student`/`teacher`）
> 会自动执行 `tools/tex_links.py` 在本卷建立指向根公共文件的相对软链接（供 TeXStudio 直接编译）。

## 交叉校对（存量卷，借助他源成品 PDF）

规范：`交叉校对/规范.md`；总表：`交叉校对/交叉校对表.md`（自动生成，勿手改）。
素材优先级：**天利（2025–2026）> 朱玉亮 > 刘芳 > 哈尔滨六中（1952–1999）> deekur 扫描版（1952–1965）> 本仓库材料/JSON**。`ProofreadPDF/` 与 `交叉校对/材料/` 本地忽略。

```bash
make proofread-plan                 # 扫描源 PDF + 本仓库 → mapping.json（并刷新总表）
make proofread-source-check         # 预检天利/朱源试卷↔答案年份/首题错配（已并入 proofread-check）
make proofread-source-content-check ARGS="--year 2026"  # 同地区异卷/复原版/答案速查（候选）
make proofread-show UNIT=2024/辽宁   # 查看该卷源文件、状态与未闭合异常
make proofread-precheck UNIT=2024/辽宁  # 预检：引用风格 + 全卷 check（ARGS=--strict-refs 门禁）
make proofread-table                # 改完 status.json 后刷新总表
make proofread-check                # 校验 mapping/源文件/status/总表
# 仅首次：源文件规范化重命名（默认预览；回滚：make proofread-rename-revert）
make proofread-rename && make proofread-rename-apply
# 他源 OCR（极耗时；先看计划，最后再启动）
make proofread-ocr-plan && make proofread-ocr-batch
```

- 校对进度只改 `交叉校对/status.json`（状态：`未开始/素材就绪/校对中/已完成/待人工核验/无源`）；
  异常/冲突记入 `异常记录/<年>.md`（类别取现有枚举，问题中注明“交叉校对”）。
- **交叉校对中能解决的异常尽量解决**（改到 `已解决`）；解决不了的仍留在异常记录（`待处理/待人工核验`）。
- 逐题核对须覆盖：图片选项/子图**逐张拆分**、图内去图题/标号、正文用 `\ref` 自动引用且前后留空格；
  行内/行间统一 `\frac`；单位一律 PhyUnit（缺宏在外部项目新增）；答案与公式编号一一对应；
  题目/答案/解析图齐全。详见 `交叉校对/规范.md` 第五节 3.1。
- **缺详解先查朱/刘/哈/扫答案册** `merged.md` 是否含【解析】（可先跑
  `make memo-coverage ARGS="<年>"`）：有则据以补全（校正 OCR，不臆造），
  全源均无才写占位并登记；补全后同步更新异常记录与“制作说明”的占位题数（规范 3.3）。
- 源重排选项时不要盲从其字母：以原卷/平台选项顺序与官方答案字母自洽为准并登记；
  原卷明显笔误而朱/刘+物理一致时按源订正（规范 3.2）。
- 确认平台 JSON 有误时可修改 `JSON/<年>/<年_地区>.json`，但须同步 `.tex`、在异常记录写明依据，
  并重跑 `check_meta.py`/`make check`。
- **无源卷也须自检**：无天利/朱/刘/哈/扫源的卷，用本仓库 `材料处理/`、`OriginPDF/`、JSON 按同一标准
  逐题检查（含图片裁切完整性）；状态仍记 `无源`，在 `status.json` note 写“已无源自检”。
- 自检/交叉校对时跑 `python3 tools/figsize_review.py 试卷/<年>/<地区> --only-issues`，对
  `d>5%`/`manual` 条目逐张对照源 PDF；JSON `body` 与 `.tex` 不一致时按 `.tex`/原 PDF 同步
  （只改正文、不动元数据；`check_meta.py` 不查 body）。
- 映射不一致改 `交叉校对/overrides.json` 后重跑 `make proofread-plan`，不要手改 `mapping.json`。
- **源答案可能整册错配或为“上年 + 赠N 本年”合订**（如天利 2025 广东答案册含 2024 与 2025 赠2）：先跑 `make proofread-source-check`；
  纯错配确认后隔离到 `ProofreadPDF/_misfiled/`、OCR 材料移到 `交叉校对/材料/_misfiled/`，改用次优先源；合订本则定位当年“赠N”部分核对，
  在 `status.json`/异常记录登记；禁止改名冒充对应年份。
- **年份/地区一致也可能异卷或复原版（2026 实践）**：先跑 `make proofread-source-content-check ARGS="--year <年>"`，
  对 `[title-region]`（福建答案册实为海南）、`[marker]`（上海/广西天利复原版）、`[answer-key]`（江苏天利异卷）
  候选回源确认；天利优先级只在确认同卷后成立，确认后隔离/降级并登记。
- **多卷同年批量校对**（可派子任务）：子任务只改本卷 `.tex`/`figs`/`JSON`/`hq_figmap`，
  `status.json`、`异常记录/<年>.md`、`进度记录.md`、总表与 `hq_apply_log.json` 由主会话统一维护；
  并行 `hq-apply` 必须串行（`flock /tmp/opencode/hq_apply.lock make hq-apply …`），
  收尾跑 `make hq-plan && make hq-check` 与 `ocrpipe check-recrop`，避免日志丢失/recrop 失效。
- **合并同号项/选考分值**：`score` 取各条之和，JSON 末条 `score` 保留子项分并加
  `_mergedScore`=合计；选考卷原始和可大于卷首满分，按“必考 + 任一选考”核有效总分；
  收尾跑 `make check-batch-totals ARGS="试卷/<年> --strict"`，同批次同类卷口径必须一致。
- **异常台账批量维护**：子任务按结构化 JSON 报告，主会话用
  `python3 tools/review_to_ledger.py <目录> --write` 合并，避免手工重写大表；`JSON/` 为本地
  忽略，改 JSON 后另跑 `tex_to_json.py --compare` 抽查 body/answer。
- **`[answer-key]`/笔误判定**：低一致率先按**选项内容**对齐；选项顺序相同而答案字母不同
  = 平台/答案真错（改 JSON+`.tex`），顺序不同=可能重排（保留仓库自洽）。三源一致笔误：
  仅用字/病句保留并登记 `待人工核验`；卷内自相矛盾按题干/物理订正；平台与源不一致改 JSON+`.tex`。
- 平台 JSON 把计算/实验题标成单选（`typeId=1`）等确有错误时，按 `交叉校对/规范.md` 3.2
  修改 JSON 并同步 `.tex`，不要只保留错误字段；同批次口径要统一。
- HQ 矢量配图（`ProofreadPDF/HighQualityPic/`，朱玉亮 1978–2024 + 天利 2025–2026，规范第十节）：
  `make hq-plan` → `make hq-match UNIT=<年>/<地区>` → 看 `交叉校对/hq_compare/` →
  在 `交叉校对/hq_figmap/<年>_<地区>.json` 标 `status: "apply"`（必要时 `crop`）→
  `make hq-apply UNIT=<年>/<地区> ARGS=--write` → 双版编译 + `make check` +
  `python3 tools/figsize_check.py 试卷/<年>/<地区>`。旧图备份到 `figs/.ocr_before/`，
  尺寸取 HQ PDF 物理尺寸，并同步 `figures.manifest.json`/`figures.map.json`。
  不能替换的图片命令、复杂版面或 HQ 缺图，记入 `异常记录/<年>.md`。
  HQ 图除形状外还须核对**数值、单位、极性、开关/接线柱标号**；与源图不符者保留原图。
  `hq-apply` 会自动清理被替换图的过时 `.recrop.json` 条目；收尾仍须 `make hq-plan`、
  `make hq-check`、`ocrpipe check-recrop`，并逐张确认选项 A–D 顺序、纸带数据与答案图归属。

## 硬性规则（会被 `make check` 检查）

- 骨架：顶部 `\ifdefined\gkver\else\def\gkver{student}\fi` + `\documentclass[\gkver]{gaokaozhenti}`；
  单个顶层 `enumerate`；`\chapter{<年>年<地区>}`。
- 每题 `\item` 后 13 项元数据注释，顺序固定，**取值须与 JSON 一致**（`check_meta.py`）；
  PDF 补充题在 `%% duplicateId` 后加单 `%` 注释 `% pdf-only: true`。
- 答案：选择 `\xzanswer`/`\fourchoices[answer=]`/`%% answer` 三处一致；
  非选择题必须有 `\jdanswer`（多小问）或 `\tkanswer`（填空）；计算题答案 `enumerate` 与小问一一对应，
  实验题答案可在 `\jdanswer` 内手动编号对应（`check_answers.py`）。
- 每题一条基本 `\memoanswer{}`；缺原卷详解时写 `\memoanswer{本题原卷及材料中未提供详解，待补充。}` 并登记异常。
- 图片只用 ChoiceQuestion 命令（`\onepicture`/`\twopicture`/`\fourchoices[ispicture=true]`），路径 `figs/`，
  尺寸用绝对 cm；**严禁 TikZ 重绘**（确需人工手绘并登记）。图片选项/子图逐张独立，图内不留
  图题/标号；正文引用一律 `\ref`，禁止手写“图甲/图1”，`\ref` 前后留空格（`check_review.py --ref-audit`）。
- 单位一律 `PhyUnit` 宏（`check_units.py` 校验未定义宏与宏前多余空格；`check_content.py`
  查裸单位）；PhyUnit 宏已自带空格，不写 `$20\ \Um$` 这类多余空格；缺宏在
  外部 `../PhyUnit/` 项目按规范新增并同步手册/文档。
- 公式用 `\frac`（禁 `\dfrac`）；核素/化学式用 `\ce{}`；数字间半角冒号；`$x-t$` 不为 `$x$-$t$`。
- 不手工编号（列表/图片自动编号）；版面微调统一用 ChoiceQuestion 的 `\Snewpage` / `\Svfill` /
  `\Svfil` / `\Shfill` / `\Shfil` / `\Svspace` / `\Shspace` 等（仅学生版生效），不用原生
  `\newpage/\vfill/\hfil`。

## 共享宏包（外部项目软链接）

- 根目录 `ChoiceQuestion.sty`、`ChoiceQuestion-manual.md`、`PhyUnit.sty`、`PhyUnit-manual.md`
  是维护者本地指向同级项目 `../ChoiceQuestion/`、`../PhyUnit/` 的**相对软链接**；
  本仓库不再保存副本，`package/` 已移除（ChoiceQuestion v0.12 已内置原 exam-zh-choices）。
- 修改宏包/单位宏等同于修改对应外部项目：应修改 `../ChoiceQuestion/` 或 `../PhyUnit/`
  中的源文件，并同步更新其手册/README、重新编译测试；需要时在那些项目单独提交。
- 只改本仓库内容时，不要删除或替换这些软链接；外部克隆若无同级项目，需自行放置对应版本。

## 收尾

```bash
make index          # 刷新 试卷/<年>/README.md、README 进度概要、进度记录总览概数
make check-docs     # 进度 / 年份索引 / 异常记录 一致性
make progress       # 查看各年概要 + 欠账台账（未闭合异常、缺详解）
make tools-test     # 工具单元测试
make fetch-pr PR=1  # 接取协作者 PR 到本地分支 pr/1（审查，见 docs/代码审查指南.md）
make pr-check PR=1  # 接取并对 PR 改动卷先 make all 再 check
```

- 新增/更新异常写入 `异常记录/<年>.md`（统一结构：`## 制作说明` + 状态分区表，表头
  `地区|题号|类别|问题|处理建议|状态`，`已解决` 置末），并在 `进度记录.md` 更新该卷行。
- **不要**手工编辑 `试卷/<年>/README.md`（由 `make index` 生成）。
- 只改自己负责的目录，避免动共享文件（`tools/`、`*.sty`、`*.cls`、文档）引起冲突。
