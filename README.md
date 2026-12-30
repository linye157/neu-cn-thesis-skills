# 东北大学硕博学位论文润色与格式检查工具包

本项目面向东北大学硕士、博士研究生，提供一套学位论文润色、同方向范文筛选与 2026 版格式合规检查工具包（Agent Skills + Python 离线脚本），适用于 Claude Code、Codex、Cursor、Antigravity 等支持 `SKILL.md` 规范的 AI 工具。

## 项目概述

在硕士、博士学位论文的撰写与定稿阶段，常见难点主要集中在三个方面：其一，AI 辅助生成的初稿常存在模板化套话与表达冗余，且多轮润色容易误改实验数值、公式符号与参考文献编号；其二，通用提示词缺乏对东北大学 2026 年版格式细则的约束（例如专业学位扉页字段、居中五号楷体页眉、图内文字不大于五号字等硬性要求）；其三，不同学科的章节组织与图表表达差异明显，而校内学位论文库中部分入库论文自身存在格式瑕疵，不宜未经筛选直接效仿。

为此，本仓库将语义辅助与确定性校验拆分为两个独立模块：
- **Agent Skills（`skills/`）**：提供三项模块化技能，分别面向同方向优秀范文筛选与风格提炼、保真去 AI 化逐章润色，以及东北大学 2026 版排版与学术图表规范指导。
- **离线 Python 工具包（`tools/neu-thesis-toolkit/`）**：完全基于 Python 3.10+ 标准库编写（无第三方依赖），将可客观量化的规则交由程序校验，包括 DOCX/SVG/PNG/PDF 只读格式检查、可选去技术报告化文风检查、校内学位论文系统限速检索、本地候选 PDF 客观质量与叙事密度初筛以及个人风格 Skill 脚手架生成。

本仓库不包含任何个人学位论文、学校原始 `.doc` 模板或已下载的他人学位论文，`.gitignore` 已默认排除 `*.pdf`、`*.docx`、`*.doc`、`workspace/` 与 `local-skills/`。

---

## 目录结构

```text
neu-cn-thesis-skills/
├── skills/
│   ├── neu-thesis-exemplar-miner/   # 同方向校内范文筛选与个人学科风格 Skill 构建
│   ├── neu-thesis-polish/           # 逐章保真润色与逻辑修订（锁定数值、公式、引用与结论边界）
│   └── neu-thesis-format-check/     # 东北大学 2026 版格式细则、图表规范与送审自检流程
├── tools/neu-thesis-toolkit/        # Python 3.10+ 纯标准库命令行工具
│   ├── neu_thesis_check.py          # DOCX / SVG / PNG / PDF 离线只读检查（支持专硕/学硕/博士与 --style）
│   ├── style_checks.py              # 可选学术文风与去技术报告化检查（分区数字负载、补丁括号、逐格报数等）
│   ├── neu_portal_search.py         # 校内学位论文系统检索与小批量下载（需校园网或 OpenVPN）
│   ├── exemplar_screener.py         # 本地候选 PDF 质量评分、抽取质量校验与叙事区数字密度初筛
│   ├── skill_scaffold.py            # 在 local-skills/ 下生成个人研究方向 Skill 脚手架
│   └── rules_neu_2026.json          # 格式校验规则配置
├── docs/
│   ├── neu-official-rules-2026.md        # 2026 年版官方硬性格式条文汇编与来源说明
│   ├── github-benchmark-and-pitfalls.md  # 同类开源项目实现参考与工程注意事项
│   └── academic-integrity-and-privacy.md # 学术规范、校库合规访问与隐私/专利保护声明
├── scripts/
│   ├── install.ps1                  # Windows 安装脚本
│   └── install.sh                   # macOS / Linux 安装脚本
└── tests/unit/                      # 离线单元测试（127 项，无网络访问，不依赖真实学位论文）
```

---

## 环境要求与安装

### 运行环境

- **基础环境**：Python 3.10 及以上版本，脚本无需通过 `pip` 安装第三方依赖。
- **PDF 文本与页码核对（可选）**：如需执行 PDF 目录/页码校验或本地候选 PDF 初筛，请安装 Poppler 并确保 `pdftotext`、`pdfinfo` 位于系统 `PATH` 中。
- **自动渲染 PDF（可选）**：如需使用 `--render-pdf` 临时导出 DOCX 进行版面检查，本机或 WSL 需安装 LibreOffice（`soffice`）。

### 获取仓库与安装 Skills

```bash
git clone https://github.com/linye157/neu-cn-thesis-skills.git
cd neu-cn-thesis-skills
```

按所使用的工具将 `skills/` 安装至对应目录：

**Windows（PowerShell）**
```powershell
.\scripts\install.ps1 -Target claude          # ~/.claude/skills/
.\scripts\install.ps1 -Target codex           # ~/.codex/skills/
.\scripts\install.ps1 -Target cursor          # ~/.cursor/skills/
.\scripts\install.ps1 -Target antigravity     # ~/.gemini/antigravity/skills/
.\scripts\install.ps1 -Target project -ProjectDir "D:\my-thesis"   # 安装至指定论文目录的 .agents/skills/
```

**macOS / Linux**
```bash
chmod +x scripts/install.sh
./scripts/install.sh --target claude          # 可选 codex / cursor / antigravity / all-user
./scripts/install.sh --target project --project-dir /path/to/my-thesis
```

若目标路径已存在同名 Skill，可追加 `-Force`（PowerShell）或 `--force`（Shell）参数覆盖更新。

---

## 使用说明

以下三个阶段既可独立使用，也可按序组合执行。

### 1. 检索同方向校内范文并构建个人风格 Skill（可选）

在东北大学校园网或校内 OpenVPN 环境下，可先检测校内学位论文系统（`http://210.30.206.190/`）的连通性。脚本默认绕过本机系统代理直连校内网络：

```bash
python tools/neu-thesis-toolkit/neu_portal_search.py --check-connectivity
```

按研究关键词或校优秀学位论文通道检索候选清单（默认仅采集题录元数据，不自动下载正文 PDF）：

```bash
python tools/neu-thesis-toolkit/neu_portal_search.py \
  --query "关键词1" --query "关键词2" \
  --degree master --min-year 2023 --pages 2 \
  --fetch-details --max-details 25 \
  --json-out workspace/candidates.json \
  --md-out workspace/candidates.md

# 检索东北大学优秀硕士 / 博士学位论文列表
python tools/neu-thesis-toolkit/neu_portal_search.py --award master --pages 2
python tools/neu-thesis-toolkit/neu_portal_search.py --award doctor --pages 2
```

查阅 `workspace/candidates.md` 后，可精选约 10 篇高度相关的候选论文进行下载，或将自行从图书馆、知网获取的学位论文 PDF 放入 `workspace/exemplars_raw/`，随后执行离线质量初筛：

```bash
python tools/neu-thesis-toolkit/exemplar_screener.py \
  --pdf-dir workspace/exemplars_raw \
  --degree auto \
  --profile engineering \
  --json-out workspace/screening_report.json \
  --md-out workspace/screening_report.md \
  --copy-to workspace/exemplars_curated
```

初筛脚本将对页数规模、目录书签报错、中英文图题/表题配对率、摘要字数、英文关键词格式、参考文献数量及**摘要/终章抽取状态与数字密度**等指标评分（经管、文法或纯设计类论文可使用 `--profile general` 免除消融实验与公式编号扣分），并将存在明显格式缺陷的样本归入 `C_反面教材与淘汰`。筛选完成后，可生成个人风格 Skill 脚手架：

```bash
python tools/neu-thesis-toolkit/skill_scaffold.py \
  --skill-name neu-style-my-topic \
  --topic "研究方向名称" \
  --degree prof-master \
  --discipline "所在学院与学科专业" \
  --keywords "关键词1,关键词2,关键词3" \
  --screening-json workspace/screening_report.json \
  --out-dir local-skills
```

随后在 AI 工具中调用 `neu-thesis-exemplar-miner`，结合 `A_精选标杆候选` 的 PDF 印刷实页提炼本学科章节结构、叙事区与实验区分工、实验表格组织方式与图表视觉规范，补充完善 `local-skills/neu-style-my-topic/`（严禁仅凭残缺自动摘录下结论，并明确区分学校硬规定、标杆实测观察与个人编辑门槛）。

### 2. 逐章保真润色与逻辑核查

建议按章或按节分批调用 `neu-thesis-polish`（如已生成个人风格 Skill，可一并加载），避免将整篇学位论文一次性交由模型整体改写。示例指令如下：

> 请依据 `neu-thesis-polish` 与 `neu-style-my-topic` 审阅第 3 章 3.2 节。严格保留全部实验数值、公式符号与参考文献编号，先行输出逐段修订对照表及需作者核实的 `Author Check` 清单，暂不直接修改原文档。

润色阶段主要遵循五项原则：
- **先定一页研究对应表，落实叙事区与实验区分流**：中英文摘要、第 1 章研究内容、各章小结与终章重在阐明研究问题、设计思路、凝练认识与可检验展望，不堆砌成组实验数字、$p$ 值、置信区间与单元测试计数；详细定量对照留在本章实验节，并逐项回译核对英文摘要；
- **去模板化与去技术报告腔**：清除常见套话、英文直译句式、第一人称“我们”、源码路径/变量名，同时治理句号后“（注：……）”防御补丁括号、逐格顺读表格整行小数及绪论无数字基线清单；
- **主张与证据校准**：核查“显著”“首次”“导致”等强结论性措辞是否具备相应的统计检验或独立消融支撑；
- **事实锁定与局部保守修改**：正文主表与冻结数值严禁篡改，迁出叙事区的数字须确认在对应实验节保留；对原有表述流畅准确的段落不作无谓改写；
- **先审后改与独立复核**：默认先行输出修改前后对照与修订依据；执笔者不应单独终审自己接手重写的摘要与终章。

### 3. 离线格式与盲审合规检查

完成章节修订、插图重绘或进入送审定稿阶段前，可运行离线只读检查脚本（不会对原 `.docx` 或 `.pdf` 文件进行任何写操作）：

```bash
# 专业学位硕士：联合检查 DOCX、可编辑 SVG 源图目录、同版 PDF 与学术文风严格门禁
python tools/neu-thesis-toolkit/neu_thesis_check.py \
  "my-thesis/论文.docx" \
  --degree prof-master \
  --figures-dir "my-thesis/figures_svg" \
  --pdf "my-thesis/论文.pdf" \
  --style-strict --strict \
  --json-out "reports/audit.json" \
  --md-out "reports/audit.md"

# 学术学位硕士 / 博士（可附加 --style 与 --style-whitelist 补充本学科模型名）
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/学硕.docx" --degree acad-master --style --pdf "my-thesis/学硕.pdf"
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/博士.docx" --degree acad-doctor --style --style-whitelist "MyModelV2" --pdf "my-thesis/博士.pdf"

# 适配沿用“左校名+右章题”页眉的学院模板，或东大样张中文全角标点参考文献格式
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/论文.docx" --header-style template --ref-style neu-sample

# 盲审匿名版本终检（请务必在另存副本上执行，切勿覆盖实名定稿）
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/论文_盲审.docx" --blind-review --style-strict --strict
```

校验范围涵盖 A4 纸张与 `160×247 mm` 版芯、专硕/学硕/博士扉页必填项、2026 版页眉页脚、四级标题体例、中英文双语图题表题、三线表线宽、公式编号、正文上标引用与参考文献闭环、SVG 按 Word 实际排版宽度折算后的印刷字号（`<= 10.5 pt`）、PNG 有效分辨率、PDF 页码连续性与折行/全宽目录页码核对，以及可选的学术文风检查（叙事区双口径数字负载、防御性补丁括号、逐格顺读表格、跨区重复成绩单与空分区拦截）。完整检查项与已知局限参见 [`tools/neu-thesis-toolkit/README.md`](tools/neu-thesis-toolkit/README.md)。

---

## 硬性格式规范来源

本仓库所整理并编码至校验脚本中的硬性格式规则，均依据**东北大学研究生院《申请硕士学位相关表格材料（2026年版）》**中的官方文件：

- `5-硕士学位论文格式（专业学位，2026年6月版）.doc`（15 页，正文版式体例及专业学位完整样张）
- `5-硕士学位论文格式（学术学位，2026年6月版）.doc`（15 页，学术学位完整样张）
- `6-最终版硕士学位论文封面.doc`（研究生双 A4 标准封面）
- `9-硕士学位材料（专业学位 / 学术学位，2026年6月版）.doc`（14 类选题来源、4 类论文类型、双导师与评阅要求）
- `8-硕士学位论文或实践成果答辩表决意见票（2025版）.docx`（答辩表决与成绩评定档次）

适用说明：
1. 官方文件 `5-硕士学位论文格式` 第 1 节明确规定，该规范“专为我校申请硕士、博士学位人员撰写打印学位论文时使用”，第 3 节封面要求亦涵盖博士与硕士标准封面，故校验工具同步提供 `prof-master`、`acad-master`、`acad-doctor` 与 `prof-doctor` 四类学位参数。
2. 本仓库仅公开规则条文整理与校验代码，不附带学校原始 `.doc` 表格与模板文件。具体排版及提交要求请以东北大学研究生院官网及所在学院当年发布的正式通知为准，详细条文对照见 [`docs/neu-official-rules-2026.md`](docs/neu-official-rules-2026.md)。

---

## 合规与安全声明

- **学术规范**：本工具包仅限用于语言润色、逻辑核查、格式自检与范文结构学习，不得用于论文代写、数据编造或规避查重及 AIGC 检测。学位论文的全部观点、实验数据与研究结论均须由作者本人核实并承担学术责任；如学校或学院要求披露 AI 工具辅助情况，请按规定如实声明。
- **校库访问与版权边界**：`neu_portal_search.py` 仅适用于已获授权的校内网或 OpenVPN 环境，内置请求频率限制（`>= 0.5 s`，默认 `1.2 s`）与批量下载上限，遇身份认证或验证码页面将立即中止。下载获取的学位论文 PDF 仅限个人学习参考，严禁上传至公开仓库或二次传播。
- **涉密与未公开成果保护**：`neu_thesis_check.py`、`exemplar_screener.py` 与 `skill_scaffold.py` 均在本地离线运行，不发起外部网络请求。使用云端大语言模型调用润色 Skill 时，提交文本将传输至对应模型服务端；若论文涉及涉密项目、待申请专利的核心技术方案或企业保密数据，请预先脱敏或改用本地部署模型。
- **原生 PDF 导出与人工终审**：`--render-pdf` 仅适合临时核对分页；在 WSL / Linux 环境下若 LibreOffice 缺少 `libreoffice-math`，可能将 DOCX 中的 OMML 公式静默渲染为空白。正式送审 PDF 务必通过原生 Word / WPS 导出，并在最终 PDF 中逐页核验公式可见性、封面签字区布局、转曲插图文字、跨页续表以及盲审版本的文档属性、批注与截图脱敏。完整声明见 [`docs/academic-integrity-and-privacy.md`](docs/academic-integrity-and-privacy.md)。

---

## 测试与贡献

运行离线单元测试（需安装 `pytest`）：

```bash
python -m pytest tests/unit -q
```

若使用 LaTeX 撰写东北大学学位论文，可配合社区维护的东北大学 LaTeX 模板（如 `NEUAI/neuthesis-enhanced`、`AIR-hl/neu-master-thesis-template`、`sci-m-wang/NEU-Thesis`）共同使用。同类开源写作技能的调研与对比分析见 [`docs/github-benchmark-and-pitfalls.md`](docs/github-benchmark-and-pitfalls.md)。

欢迎东北大学各学院师生通过 [CONTRIBUTING.md](CONTRIBUTING.md) 补充学院细则、博士学位论文规范及合成测试用例。

## 许可协议

本项目基于 [MIT License](LICENSE) 开源发布。
