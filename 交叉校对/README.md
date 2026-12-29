# 交叉校对

借助五份独立来源的成品 PDF（**天利 2025–2026**、**朱玉亮 1978–2024**、
**刘芳 1978–2026**、**哈尔滨六中 1952–1999**、**deekur 扫描版 1952–1965**）
交叉校对 `试卷/<年>/<地区>/` 下的题目、答案、解析、公式、配图等。
裁定优先级：天利 ＞ 朱玉亮 ＞ 刘芳 ＞ 哈尔滨六中 ＞ deekur ＞ 本仓库材料
（deekur 主要用于 1952–1965 文字/答案复核，尤其补 1958 三套；图片清晰度与尺寸优先哈尔滨六中）。

- 完整规范：[`规范.md`](规范.md)
- 总表：[`交叉校对表.md`](交叉校对表.md)（自动生成，**勿手改**）
- 源文件映射：[`mapping.json`](mapping.json)（自动生成）
- 人工别名/例外：[`overrides.json`](overrides.json)
- 校对状态：[`status.json`](status.json)（人工维护）
- 重命名记录：[`rename_manifest.json`](rename_manifest.json)（可回滚）
- 高质量矢量配图：[`HighQualityPic表.md`](HighQualityPic表.md)（自动生成）、
  [`hq_mapping.json`](hq_mapping.json)、[`hq_figmap/`](hq_figmap/)、
  [`hq_apply_log.json`](hq_apply_log.json)

素材 `ProofreadPDF/`（含 `HighQualityPic/`）与 OCR 产物 `交叉校对/材料/`、
匹配对照图 `交叉校对/hq_compare/` 均为**本地、Git 忽略**，不入库。

## 快速上手

```bash
# 首次/源有更新：扫描 → 映射 → 刷新总表（同时补齐 status 默认条目）
make proofread-plan
make proofread-source-check   # 预检分离式源试卷↔答案年份/合订本首题是否错配
make proofread-source-content-check ARGS="--year 2026"  # 同地区异卷/复原版/答案速查（候选）

# 仅首次：把源 PDF 按本仓库命名方式就地重命名（默认只预览）
make proofread-rename
make proofread-rename-apply
# 如需回滚：make proofread-rename-revert

# 查看某卷对应哪份源、当前状态、未闭合异常
make proofread-show UNIT=2024/辽宁

# 逐卷预检：源/状态/异常 + 引用风格（\ref 间距、手写图号）+ 全卷 check
make proofread-precheck UNIT=2024/辽宁
# 完成前严格门禁（\ref 间距问题升级为错误）
make proofread-precheck UNIT=2024/辽宁 ARGS=--strict-refs

# 校验映射/源文件/状态/总表一致
make proofread-check

# OCR（先看计划；真正识别极耗时，最后再启动）
make proofread-ocr-plan
make proofread-ocr-batch

# 高质量矢量配图（HighQualityPic）
make hq-plan                         # 扫描 → hq_mapping.json + HighQualityPic表.md
make hq-rename && make hq-rename-apply   # 文件夹/文件规范化（可 revert）
make hq-match UNIT=1978/全国          # 生成逐图匹配草表 + 对照图
# 看对照图，改 hq_figmap/<年>_<地区>.json：status="apply"；必要时填 crop
make hq-apply UNIT=1978/全国 ARGS=--write   # 成功后自动标 applied
make hq-check
```

## 校对要点（与 `规范.md` 第五节配套）

- **源文件成对性**：先跑 `make proofread-source-check`；天利/朱/哈尔滨六中答案册可能整册错配
  （2025 广东答案实为 2024），确认后隔离到 `ProofreadPDF/_misfiled/`，改用次优先源，
  不要改名冒充。详见 `规范.md` 3.4。
- **内容级同卷核验**：再跑 `make proofread-source-content-check ARGS="--year <年>"`；
  对 `[title-region]`（如福建答案册实为海南）、`[marker]`（复原版/模拟卷/回忆版，
  如 2026 上海/广西）、`[answer-key]`（答案速查与仓库选择答案不符，如 2026 江苏）
  候选回源 PDF 确认后隔离/降级；**天利优先级只在确认同卷后成立**。
  若提示 `[key-unparsed]`（答案册无“答案速查”、逐题答案也未能解析），必须人工抽题核对，
  不得视为通过（2024 江苏原稿曾整题错误但 `make check` 通过）。
- **图片**：ABCD 选项、图甲乙丙丁、图 abcd 逐张拆成独立文件；图内不留图题/题注/标号，
  标题与编号由正文/宏生成；正文一律用 `\ref` 自动引用，禁止手写“图甲/图1”；`\ref` 前后留空格
  （或 `~`）。尺寸明显不合适的按 `图片尺寸处理规范.md` 修正并登记。
  HQ 图除形状外还要核对**数值、单位、极性、开关/接线柱标号**；与源图不符者保留原图。
- **公式**：行内、行间统一 `\frac`，不用 `\dfrac`；答案、提示、解析中公式编号连续、无悬空。
- **单位**：一律 `PhyUnit`（宏已自带空格，宏前不要再加 `\ `/`\,` 等空格；`check_units.py` 校验）；缺宏在外部 `../PhyUnit/` 项目新增并按规范写注释、同步手册/文档。
- **填空**：`\tkanswer` 不含句末标点，单位置于宏外（如 `{$8.116$}\Umm`），避免学生版吞单位、
  教师版出现“？。”或与 `\jdanswer` 重复。
- **详解**：缺详解先查朱/刘/哈/扫答案册 `merged.md` 是否含【解析】；有则据以补全（校正 OCR），
  全源均无才保留占位并登记（详见 `规范.md` 3.3）。可先用
  `make memo-coverage ARGS="2015"` 批量查看占位与【解析】覆盖。
- **选项/答案**：源若重排选项而集合相同，不要盲从其字母；以原卷/平台选项顺序与官方答案字母
  自洽为准，保留自洽顺序并登记。原卷明显笔误而朱/刘+物理一致时，按源订正并登记。
- **分值/题号**：平台 `score/paperName/number/typeId` 均可能错；按朱/刘/原卷订正并同步 `.tex`/JSON。
- **合并同号项**：`score` 取各条之和（不是末条）；JSON 末条可加 `_mergedScore`，
  收尾可用 `python3 tools/check_meta.py --merged-score 试卷/<年>` 审查未标注的历史卷。
- **平台整题缺失/题号错位**（如 2023 福建）：不要按字母序号盲判答案错；经维护者授权后
  用 `% pdf-only: true` 补题、按官方题号重编 + 卷级 `%% sourceNumbers`，并同步
  `paperName`、图片名、`figures.manifest/map`、`hq_figmap`、`hq_apply_log` 与全卷总分（详见 `规范.md` §3.5）。
- **异常**：先处理 `异常记录/<年>.md` 中该卷未闭合条目；能解决改 `已解决`，不能解决写明原因。
- **源 JSON**：确认平台 JSON 有误时可修改，但必须同步 `.tex`、记录依据，并重跑
  `check_meta.py`/`make check`。
- **完整性**：题数、小问、答案对应、题目/答案/解析图、公式编号都要逐项核对。
- **无源卷也要自检**：无天利/朱/刘/哈/扫源的卷，须以 `材料处理/`、`OriginPDF/`、JSON 为底本按同一标准
  逐题检查（尤其图片裁切完整性）；状态仍记 `无源`，在 `status.json` note 写“已无源自检”。
  自检时同时跑 `python3 tools/figsize_review.py 试卷/<年>/<地区> --only-issues`，逐张核对
  `d>5%`/`manual` 条目；JSON `body` 与 `.tex` 不一致时按 `.tex`/原 PDF 同步。

## 批量校对（整年，多子任务）

整年多地区可拆给子任务并行，但共享文件必须由主会话统一维护（详见 `规范.md` 第十一节）：

- 子任务只改本卷 `.tex`/`figs`/`figures.*.json`/`.recrop.json`、`JSON/<年>/<年_地区>.json`、
  `hq_figmap/<年>_<地区>.json`；**不改** `status.json`、`异常记录/<年>.md`、`进度记录.md`、
  `mapping.json`、总表、`hq_apply_log.json`。
- 并行 `hq-apply` 必须串行：
  `flock /tmp/opencode/hq_apply.lock make hq-apply UNIT=<年>/<地区> ARGS=--write`。
- HQ 自动匹配必须**逐张看对照图**：选项 A–D 顺序、纸带/表格数据、答案图归属尤要核对。
- 主会话收尾：

```bash
make proofread-table && make proofread-check
make hq-plan && make hq-check
make index && make check-docs
```

`hq-check` 现已校验 figmap `applied` 条目与 `hq_apply_log.json` 是否一致；`hq-apply` 会自动
清理被替换图的过时 `.recrop.json` 条目，收尾仍跑 `ocrpipe check-recrop 试卷/<年>/<地区>`。

## 更新校对进度

编辑 `status.json` 中对应 `"<年>/<地区>"` 条目：

```json
"2024/辽宁": {
  "status": "已完成",
  "date": "2026-11-24",
  "note": "以天利/朱源为底本逐题核对；改正题干 2 处、答案 1 处，配图替换 1 张"
}
```

状态取值：`未开始` / `素材就绪` / `校对中` / `已完成` / `待人工核验` / `无源`。
然后运行：

```bash
make proofread-table
make proofread-check
```

异常/冲突记入 `异常记录/<年>.md`（类别取现有枚举，问题中注明“交叉校对”）。

## 当前概况

> 截至 2026-11-28，以 [`交叉校对表.md`](交叉校对表.md) 为准。

- 本仓库 **415** 套卷；其中有他源可校 **368** 套、各源均无 **47** 套；
  当前 **已完成交叉校对 251 套**、**待人工核验 115 套**、**素材就绪 2 套**。
  2025 年 25 套已完成交叉校对：14 套 `已完成`、11 套 `待人工核验`（源冲突/回忆版/复合图等）。
  2026 年 24 套已完成交叉校对：11 套 `已完成`、13 套 `待人工核验`；HQ 替换 284 张。
  2024 年 22 套已完成交叉校对：11 套 `已完成`、11 套 `待人工核验`；HQ 替换 346 张。
  天利 `2026_福建_答案` 实为 2026 海南答案，已隔离并改用刘源；天利 `2026_上海/广西` 为复原版、
  `2026_江苏` 与刘源/平台为两套异卷，均以刘源/平台为准并登记。
  天利 `2025_广东_答案` 为 2024+2025 合订本（2025 部分为“赠2”），已用 2025 部分核对并订正广东 Q6 答案 D。
- 他源有、本仓库无对应卷 **16 套**：哈尔滨六中 1952–1965（13 套，缺 1958）+
  deekur 1958 上海/北京/河北（3 套）；见总表第三节。
- **他源 OCR**（2026-11-28）：天利 96、朱源 634、刘源 368、哈尔滨六中 73（37 试卷 + 36 答案）、
  deekur 16（扫描合订）均已完成，`merged.md` 齐备，`ocrpipe check` 五树通过；
  可校的 368 套状态为 `素材就绪`/`已完成`，`无源` 卷列在总表第二节。
- **哈尔滨六中图片尺寸候选**：73 个处理目录均已 `figsize layout→draft→extract`，共 173 页、
  569 个候选，`pdf_figures/figures.manifest.json`（含物理尺寸）与对照图齐备，供后续制卷与裁切参考；
  其中 1 个候选 >17cm，制卷时按规范缩到 17cm（见 `交叉校对/材料/1952-1999/figsize_report.md`）。
- **deekur 扫描版图片尺寸候选**：16 个处理目录（91 页）均已完成 `figsize layout→draft→extract`，
  共 104 个候选，物理尺寸清单与对照图齐备；扫描图仅作尺寸/文字参考，清晰图优先哈尔滨六中；
  其中 5 个候选 >17cm，制卷时按规范缩到 17cm（见 `交叉校对/材料/1952-1965/figsize_report.md`）。
- **天利 38 套已接入**（2025–2026，47 套 / 94 份有效卷）：卷名规范化后映射入
  `mapping.json`；另有 1 套 2 份扫描件（2025 `西北四省`）与 `陕晋青宁` 同套，
  已在 `overrides.json` 的 `ignore` 中排除，保留文字版。
- 已知命名差异（如 1991 三南→湖南云南海南、2001 广东河南→粤豫、2024 黑吉辽→辽宁、
  2025 山陕青宁/陕晋青宁→陕晋宁青、辽吉黑蒙→黑吉辽内、2026 黑吉辽蒙/辽吉黑蒙→黑吉辽）
  已在 `overrides.json` 登记并注明依据。
- HighQualityPic：**350/415 套有 HQ 图**（朱玉亮 316 + 天利 34；试题图 6572、
  答案图 1289，共约 7861 个文件）；本仓库无对应卷的 HQ 文件夹为 **0**。
  天利 2025–2026 已接入并规范化为 `_p<页>_Fm<图号>`（保留页号）。已完成试点：
  **1978/全国**（5 张）、**1979/全国**（11 张）、**2025 年 18 套**（替换 319 张，详见 `hq_apply_log.json`），
  不能替换的数值/极性/复合图/跨题错配均保留原图并登记。
- 其余卷按 `交叉校对/规范.md` 第十节逐卷处理：先 `hq-match`，人工看对照图后再
  `hq-apply`；不能替换的原因记入对应年份异常记录。

## 已知缺口与待办（2026-11-28）

> 以下为就绪阶段确认的已知缺口；逐卷明细以 [`交叉校对表.md`](交叉校对表.md)、
> [`HighQualityPic表.md`](HighQualityPic表.md) 为准。

- **无源 47 套**：天利/朱/刘/哈尔滨六中/deekur 均无对应卷，无法交叉校对，状态 `无源`（总表第二节）。
- **源有而我无 16 套**：哈尔滨六中 1952–1965（13 套，缺 1958）+ deekur 1958 上海/北京/河北（3 套），
  暂列总表第三节；是否按授权补建 LaTeX 卷待定。哈尔滨六中缺 1954 答案且无 1966–1977；
  deekur 亦缺 1954 答案，但补足 1958 三套（见 `ProofreadPDF/*/ReadMe.txt`）。
- 2008 四川延考、2015 10月浙江已于 2026-11-26 按授权补建
  （朱/刘源 PDF + OCR，元数据按现有格式补录；源 PDF 复制到 `OriginPDF/`，说明见
  `异常记录/2008.md`、`2015.md`）。两卷均已双版编译、`make check` 通过并标记 `已完成`。
- **同套异名已确认**（2026-11-26 复核）：
  - 2002 `辽宁` = `全国理综旧课程`（朱/刘源已覆盖，重复件排除；HQ `2002_辽宁` 重复件排除）；
  - 2003 `全国旧课程` = `全国理综旧课程`（补足刘源）；
  - 2009 `辽宁` = `辽宁、宁夏卷` = `宁夏理综`（补足朱/刘源，HQ 已归并）；
  - 2025 `西藏新疆` = `全国理综`（重复件排除）。
  - 2003/2009 的源 PDF **保留原名**以对应既有 OCR 材料目录，仅用别名映射；
    不要对这两组执行 `make proofread-rename-apply`。
- **无 HQ 65 套**：源未提供矢量配图，保留现有 `figs/`，不强行替换。
- **HQ 有而我无 0 套**：新建的 2008/2015 两卷已由 HQ 矢量图覆盖，见 `HighQualityPic表.md`。
- **HQ 答案图缺口**：2025 上海、2026 北京/甘肃/黑吉辽的 `_答案` 目录无图
  （表内标“部分”）；不影响题干图，仍以原 PDF/现有答案图为底。
- **逐图匹配未预跑**：`hq-match`/`hq-apply` 是逐卷人工步骤，进入该卷交叉校对时再做；
  不能替换的原因记入 `异常记录/<年>.md`。
