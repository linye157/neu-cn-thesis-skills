---
name: neu-thesis-format-check
description: >-
  东北大学硕士（专业学位/学术学位）与博士学位论文官方硬格式规范（2026年6月版）、
  学术图表视觉规范与离线自动化合规测试技能。适用于动笔前锁定学校硬性排版规范、
  绘制或重绘学术插图与三线表，以及在单章定稿、统稿和盲审送审前运行
  tools/neu-thesis-toolkit/neu_thesis_check.py 进行全维度 DOCX/SVG/PNG/PDF 只读体检。
---

# 东北大学硕博学位论文格式规范、图表美学与自动化门禁（2026年版）

本技能沉淀自**东北大学研究生院《申请硕士学位相关表格材料（2026年版）》**中的官方排版打印规范与学位材料要求（条文第 1 节明确适用于申请硕士、博士学位人员），配套零第三方依赖、纯标准库的只读离线检测工具 `tools/neu-thesis-toolkit/neu_thesis_check.py`。

> **权威口径提醒**：若所在学院针对特定年份发布补充细则（例如博士摘要篇幅、旧版校名页眉模板、参考文献标点口径或特殊盲审封面），以东北大学研究生院及所在学院当年最新正式通知为准。

---

## 核心四步工作流（定规 → 绘图制表 → 离线体检 → 终稿/盲审放行）

### 1. 动笔或统稿前锁定官方硬格式基线
按需读取 [东北大学 2026 版硕博硬格式速查](./references/format-spec-neu-2026.md)（完整溯源条文见仓库 `docs/neu-official-rules-2026.md`）：
- **专硕 vs 学硕 vs 博士扉页红线**：专硕/专博中文扉页必填 **`专业学位类别`**（并核对双导师/副导师栏），学硕/学博必填 **`学科门类`**，严禁混用；
- **版芯与页眉页脚**：标准 A4，正文版芯 `160 mm × 247 mm`（四边 `25 mm`），封面/扉页左右 `30 mm`；自摘要起加页眉（2026 新规为 5 号楷体“章号章题”居中，无旧校名前缀；若学院要求旧版“左校名+右章题”，须全篇统一并用 `--header-style template`）；前置罗马页码、正文阿拉伯数字从 `1` 起编，底端居中修饰横线全篇统一（如 `－3－`）；
- **双语题注与关键词**：英文关键词严格为 **`Key words: term1; term2; ...`**（两词空格 + 半角分号）；图下表上双语五号题注；三线表顶/底线 `1.5 pt`、栏目线 `0.5–0.75 pt`、零竖线；图内印刷字号严禁超过五号字 `10.5 pt`。

### 2. 学术插图与三线表视觉规范
绘制或重绘技术路线图、模型/机理架构图、实验数据图、系统架构图与三线表前，先读取 [学术图表视觉规范与三线表标准](./references/figures-and-tables-style.md)：
- 全篇统一低饱和学术配色（莫兰迪/出版级色板），单图主色不超过 4–5 种；
- 矢量图保留「可编辑文字 SVG」与「文字转轮廓 SVG」+ `>= 300 DPI` PNG；
- 按 Word 实际排版宽度（`<= 156 mm`，绝不超 `160 mm` 版芯）换算后，图内最终印刷字号严格落在 **`7.0–9.5 pt`**（红线 `<= 10.5 pt`）。

### 3. 运行离线自动化格式与写作体检（必跑只读门禁）
每次章节精修、图表重绘、统稿更新域或盲审送审前，运行 `tools/neu-thesis-toolkit/neu_thesis_check.py`（纯标准库，**只读不修改原稿**）：

```powershell
# 1) 专业学位硕士（默认）：DOCX + 可编辑 SVG 目录 + 同版 PDF 全维度检查
python tools/neu-thesis-toolkit/neu_thesis_check.py `
  "my-thesis/论文正本.docx" `
  --degree prof-master `
  --figures-dir "my-thesis/figures_editable" `
  --pdf "my-thesis/论文正本.pdf" `
  --json-out "reports/audit.json" `
  --md-out "reports/audit.md"

# 2) 学术学位硕士 / 博士学位论文
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/学硕.docx" --degree acad-master --render-pdf
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/博士.docx" --degree acad-doctor --render-pdf

# 3) 兼容东大旧版“左校名+右章题”页眉模板 + 官方案例中文全角参考文献标点
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/论文.docx" --header-style template --ref-style neu-sample

# 4) 盲审匿名副本终检（请务必在另存副本上检查，严禁覆盖实名定稿！）
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/论文_盲审版.docx" --blind-review --strict --md-out "reports/blind_audit.md"
```

### 4. 按四阶段门禁逐项清零告警并人工终检
对照 [自动化测试门禁与修复 SOP](./references/audit-workflow-sop.md)：
- 所有 `ERROR` 必须 100% 清零；
- 逐项处理 `WARN`（或记录学院口径例外）；
- 结合同版 PDF 在 Word / WPS 实机完成 5 项视觉与隐私终核后放行提交。

---

## 按需加载参考文档

| 任务场景 | 参考文档 |
|---|---|
| 核对 2026 官方封面/扉页/版芯/页眉页脚/标题/图表/公式/文献/盲审硬规定 | [format-spec-neu-2026.md](./references/format-spec-neu-2026.md) |
| 设计或重绘路线图、架构图、实验数据图、系统图与顶会级三线表 | [figures-and-tables-style.md](./references/figures-and-tables-style.md) |
| 执行四阶段测试门禁、解读规则告警与盲审终检 SOP | [audit-workflow-sop.md](./references/audit-workflow-sop.md) |
| 查阅完整官方规范溯源文档（含 2026 学位申请材料枚举与评阅要点） | `docs/neu-official-rules-2026.md` |
| 查阅离线工具全部 CLI 参数与 45+ 规则表 | `tools/neu-thesis-toolkit/README.md` |
