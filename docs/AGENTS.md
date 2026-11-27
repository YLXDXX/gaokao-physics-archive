# AGENTS.md · 工具使用与权限约定

> 本文件由本地 `opencode.json` 的 `instructions` 自动加载，**所有（子）会话必须遵守**。
> 目的：避免无关的目录访问授权请求，保证对仓库外零副作用、命令可复现。
> 内容规范仍以根目录 [`AGENTS.md`](../AGENTS.md) 与各制作规范为准；本文件只管**怎么用工具**。

## 1. 工作目录：固定在仓库根，禁止 `cd` / `..`

- 所有 Bash 调用一律 `workdir=<仓库根>`（本仓库顶层目录）。
- **禁止 `cd`**、**禁止用 `..` 做路径穿越**（`../` 会被判为越出工作区，触发外部目录拒绝）。
- 需要到某卷目录执行时，从根目录用：
  - `make -C 试卷/<年>/<地区> student`（不要 `cd 试卷/… && make student`）
  - `python3 tools/xxx.py 试卷/<年>/<地区>/<地区>.tex`
  - `python3 tools/tex_links.py 试卷/<年>/<地区>`（一般无需手动：`make`/`student`/`teacher` 会自动建立软链接）

## 2. 临时文件：只放 `/tmp/opencode/`

- 一切中间/临时产物**只写 `/tmp/opencode/`**（已预授权的仓库外目录）。
- **PDF 渲染页统一在此**，例如：
  `pdftoppm -r 150 -png OriginPDF/2008/2008_上海.pdf /tmp/opencode/上海`
- 禁止写裸 `/tmp`、`~`、仓库的父目录或兄弟项目目录。
- 需要长期保留的中间产物放仓库内、且已被 `.gitignore` 的目录。

## 3. 文件操作：优先用专用工具

- 读、找、改优先用 **Read / Glob / Grep / Edit / Write**；
- 不要用 Bash 的 `cat/head/tail/find/grep/sed/awk` 代替上述专用工具（无收益且易误触目录授权）；
- 复制/删除仓库内文件（如复制模板 `Makefile`、把 JSON 图复制到 `figs/`、删除多余图片）
  可用 `cp/mv/rm`，但路径一律相对仓库根，**不得越界到仓库外**。

## 4. 子代理（Task）约定

派发子任务时，**必须在 prompt 里写明**并确保子代理执行：

- `workdir` 固定为仓库根，禁止 `cd` 与 `..`；
- 临时/渲染文件只写 `/tmp/opencode/`；
- 只改自己负责的目录；不改共享文件（`tools/`、`*.sty`、`*.cls`、文档、`opencode.json`）。
  `PhyUnit.sty`/`ChoiceQuestion.sty` 及手册是指向同级外部项目的软链接，**不要**在子任务中改它们；
  确需修改单位宏/排版命令时应由主会话在对应外部项目内完成并同步手册；
- 收尾仍要跑对应卷的 `make -C 试卷/<年>/<地区> check`。

子代理默认加载根 `AGENTS.md`；当存在本地 `opencode.json` 时，本文件也会被一并加载。

## 5. 越界访问

- 本会话的文件工具**不访问仓库以外的文件**（系统配置、其它项目、`~/.texlive` 等）。
- 项目级 `opencode.json` 把 `external_directory` 设为「默认拒绝、仅允许 `/tmp/opencode/**`」：
  仓库外路径除 `/tmp/opencode/` 与 `/home/shui/Desktop/My/program/OCRPipeLine/**`（OCR 使用说明软链接目标）外会被**直接拒绝**（不再弹窗）。确需访问其它外部路径时，
  先向用户说明理由，由用户临时调整该本地配置。
- 注意：`opencode.json` 为**本地配置、已在 `.gitignore` 忽略、不入库**，本文件只在存在该
  本地配置时才被 `instructions` 自动加载；新克隆环境中**以根目录 `AGENTS.md` 的「工具使用
  与权限」摘要为准**（亦可自行复制一份 `opencode.json`）。
- 修改 `opencode.json` 后需**退出并重启 opencode** 才会生效（配置不热重载）。
- 根目录 `ChoiceQuestion.sty`、`ChoiceQuestion-manual.md`、`PhyUnit.sty`、`PhyUnit-manual.md`
  是指向 `../ChoiceQuestion/`、`../PhyUnit/` 的相对软链接；读取可正常进行，修改等同于修改
  外部项目，须经用户明确要求，并同步对方手册/README 与提交。

## 6. 批量交叉校对子任务派发模板（2020/2005 实践）

整年多卷并行时，主会话派发子任务应在 prompt 中明确：

1. **工作目录**：仓库根；禁止 `cd`/`..`；用 `make -C 试卷/<年>/<地区> …`。
2. **临时文件**：只写 `/tmp/opencode/`；不得访问仓库外路径；若某命令因权限被拒，
   改用仓库内等价做法继续，不要放弃。
3. **只改本卷文件**：`试卷/<年>/<地区>/`（`.tex`/`figs`/`figures.*.json`/`.recrop.json`）、
   `JSON/<年>/<年_地区>.json`、`交叉校对/hq_figmap/<年>_<地区>.json`。
   **不改** `交叉校对/status.json`、`交叉校对/交叉校对表.md`、`mapping.json`、`hq_mapping.json`、
   `hq_apply_log.json`、`HighQualityPic表.md`、`异常记录/<年>.md`、`进度记录.md`、`试卷/<年>/README.md`、
   `tools/`、`*.sty`、`*.cls`、文档。
4. **共享日志串行**：必须运行 `hq-apply` 时用
   `flock /tmp/opencode/hq_apply.lock make hq-apply UNIT=<年>/<地区> ARGS=--write`。
   **不要**运行 `make hq-plan`/`make hq-check`/`make index`/`make proofread-table`
   （会重写共享文件）；这些由主会话收尾统一执行。回退某张 HQ 时同时清理日志条目。
5. **详解处理**：**先查朱/刘答案册 `merged.md` 是否含【解析】**（可先跑
   `make memo-coverage ARGS="<年>"`）；有则据以补全（校正 OCR、`\frac`、单位、公式编号），
   全源均无才保留占位并登记。不要因为“本仓库材料无解析”就一律占位。
6. **选项/答案/元数据**：源重排选项时不要盲从其字母，以原卷/平台与官方答案字母自洽为准；
   原卷明显笔误而朱/刘+物理一致时按源订正；`score/paperName/number/typeId` 错误一并修 JSON+`.tex`。
7. **HQ 核对**：`hq-match` 后逐张看 `hq_compare/` 对照图；选项 A–D 顺序、纸带/表格数据、
   答案图归属、**数值/单位/极性/开关-接线柱标号、同卷跨题错配**必须确认；与源图不符者保留原图并写 note；
   无法确认的保持 `review`/`unmatched`。回退某张 HQ 时同时清理日志/残留 PDF。
8. **收尾命令**：双版编译、`make check`、`proofread-precheck … ARGS=--strict-refs`、
   `figsize_check`、`ocrpipe check-recrop`；`make hq-plan`/`make hq-check` 由主会话执行。
9. **源内容级核验**：进入逐题前先跑 `make proofread-source-content-check ARGS="--year <年>"`；
   对 `[title-region]/[marker]/[answer-key]` 候选回源确认，复原版/异卷/错置答案册登记报告。
10. **报告格式**：结论与底本、改动清单（题号|字段|原→新|依据）、HQ 替换/跳过、旧异常结论、
   建议新增异常行（六列）、实际验证结果。子任务不改共享记录，由主会话汇总落表。
