# 东北大学硕博学位论文润色与格式检查工具包

面向东北大学硕士、博士研究生的学位论文写作辅助仓库（Agent Skills + Python 离线检查脚本），适用于 Claude Code、Codex、Cursor、Antigravity 等支持 `SKILL.md` 的工具。

写毕业论文时，常见的问题其实就三件：AI 帮写的初稿容易套话多、改着改着把实验数字和引用改乱；通用提示词不知道东北大学 2026 版的具体格式要求（比如专硕扉页的“专业学位类别”、居中五号楷体页眉、图内文字不能大于五号字）；不同学科的论文写法差别很大，但学校论文库里并不是每篇入库论文格式都合格。

这个仓库把整个流程拆成两部分：
- **三个 Agent Skills（`skills/`）**：分别管范文检索与风格整理、逐章润色去 AI 腔、格式与图表自检；
- **四个纯标准库 Python 脚本（`tools/neu-thesis-toolkit/`）**：负责把能用程序算清楚的事情交给代码——DOCX/SVG/PNG/PDF 离线检查、校内论文库检索、本地 PDF 质量初筛、个人风格 Skill 目录生成。

仓库里不包含任何个人论文、模板原件或已下载的他人学位论文，`.gitignore` 已默认忽略 `*.pdf`、`*.docx`、`*.doc`、`workspace/` 和 `local-skills/`。

---

## 仓库里有什么

```text
neu-cn-thesis-skills/
├── skills/
│   ├── neu-thesis-exemplar-miner/   # 按课题从东大论文库或本地 PDF 筛范文，生成个人风格 Skill
│   ├── neu-thesis-polish/           # 逐章去 AI 腔与逻辑修改（锁定数字、公式、引用和结论边界）
│   └── neu-thesis-format-check/     # 东大 2026 格式细则、图表规范与送审前检查流程
├── tools/neu-thesis-toolkit/        # Python 3.10+ 零第三方依赖脚本
│   ├── neu_thesis_check.py          # 离线只读检查 DOCX / SVG / PNG / PDF（支持专硕/学硕/博士）
│   ├── neu_portal_search.py         # 校内学位论文系统检索与小批量下载（需校园网或 OpenVPN）
│   ├── exemplar_screener.py         # 本地候选 PDF 客观质量打分，筛出目录报错/缺题注的反面样本
│   ├── skill_scaffold.py            # 在 local-skills/ 下生成个人方向 Skill 骨架
│   └── rules_neu_2026.json          # 格式检查规则参数
├── docs/
│   ├── neu-official-rules-2026.md   # 2026 年版官方硬性格式条文整理与来源对照
│   ├── github-benchmark-and-pitfalls.md  # 同类开源项目实现参考与注意事项
│   └── academic-integrity-and-privacy.md # 学术规范、校库合规与隐私/专利提醒
├── scripts/
│   ├── install.ps1                  # Windows 安装脚本
│   └── install.sh                   # macOS / Linux 安装脚本
└── tests/unit/                      # 离线单元测试（118 项，不访问网络，不依赖真实论文）
```

---

## 安装

需要 Python 3.10 或以上版本，脚本本身不需要 `pip install` 任何包。如果要在命令行里做 PDF 目录/页码核对或筛选本地 PDF，需要安装 Poppler（确保 `pdftotext`、`pdfinfo` 在 `PATH` 中）；使用 `--render-pdf` 时需要本机或 WSL 装有 LibreOffice（`soffice`）。

```bash
git clone https://github.com/linye157/neu-cn-thesis-skills.git
cd neu-cn-thesis-skills
```

将 `skills/` 安装到你常用的工具目录：

**Windows (PowerShell)**
```powershell
.\scripts\install.ps1 -Target claude          # ~/.claude/skills/
.\scripts\install.ps1 -Target codex           # ~/.codex/skills/
.\scripts\install.ps1 -Target cursor          # ~/.cursor/skills/
.\scripts\install.ps1 -Target antigravity     # ~/.gemini/antigravity/skills/
.\scripts\install.ps1 -Target project -ProjectDir "D:\my-thesis"   # 装到单个论文目录的 .agents/skills/
```

**macOS / Linux**
```bash
chmod +x scripts/install.sh
./scripts/install.sh --target claude          # 或 codex / cursor / antigravity / all-user
./scripts/install.sh --target project --project-dir /path/to/my-thesis
```

如果已安装过同名 Skill，加 `-Force`（PowerShell）或 `--force`（Shell）覆盖更新。

---

## 使用流程

三步可以独立使用，也可以按顺序串起来。

### 1. 按自己的课题找同校范文，生成个人风格 Skill（可选）

如果连着东北大学校园网或学校 OpenVPN，可以先测一下校内学位论文系统（`http://210.30.206.190/`）是否连通。脚本默认绕过本机系统代理直连校园 VPN：

```bash
python tools/neu-thesis-toolkit/neu_portal_search.py --check-connectivity
```

按关键词或校优秀论文通道拉取候选清单（默认只拿元数据，不直接下载 PDF）：

```bash
python tools/neu-thesis-toolkit/neu_portal_search.py \
  --query "关键词1" --query "关键词2" \
  --degree master --min-year 2023 --pages 2 \
  --fetch-details --max-details 25 \
  --json-out workspace/candidates.json \
  --md-out workspace/candidates.md

# 也可以查校优秀硕士 / 博士学位论文
python tools/neu-thesis-toolkit/neu_portal_search.py --award master --pages 2
python tools/neu-thesis-toolkit/neu_portal_search.py --award doctor --pages 2
```

看完 `workspace/candidates.md` 后，挑出最相关的 10 篇左右下载，或者把你自己从图书馆/知网下载好的 PDF 直接放到 `workspace/exemplars_raw/`，然后跑离线质量初筛：

```bash
python tools/neu-thesis-toolkit/exemplar_screener.py \
  --pdf-dir workspace/exemplars_raw \
  --degree auto \
  --json-out workspace/screening_report.json \
  --md-out workspace/screening_report.md \
  --copy-to workspace/exemplars_curated
```

初筛会检查页数、目录书签是否报错、中英文图题/表题配对率、摘要字数、英文关键词写法、参考文献数量等，把有明显硬伤的论文分进 `C_反面教材与淘汰`，防止学进错误格式。之后生成个人 Skill 骨架：

```bash
python tools/neu-thesis-toolkit/skill_scaffold.py \
  --skill-name neu-style-my-topic \
  --topic "你的研究方向" \
  --degree prof-master \
  --discipline "所在学院与专业" \
  --keywords "关键词1,关键词2,关键词3" \
  --screening-json workspace/screening_report.json \
  --out-dir local-skills
```

再在对话里调用 `neu-thesis-exemplar-miner`，让 AI 精读 `A_精选标杆候选` 里的几篇 PDF，把本学科的章名习惯、实验表写法和图表风格补进 `local-skills/neu-style-my-topic/`。

### 2. 逐章润色 AI 初稿

不要把整本论文一次性丢给模型重写。按小节或单章调用 `neu-thesis-polish`（如果生成了个人风格 Skill，一起带上）：

> 请按 `neu-thesis-polish` 和 `neu-style-my-topic` 审阅第 3 章 3.2 节。不要改任何实验数值、公式符号和引用编号，先输出逐段修改对照和需要我核实的 `Author Check` 问题，暂不直接修改原文件。

重点会处理四类问题：
- 删掉套话、英文直译腔、连续空洞排比，把“我们”和源码路径/变量名改成中文学位论文习惯表述；
- 核对“显著”“首次”“导致”这类用词有没有对应的统计检验或实验依据；
- 对公式、参数、数值密集段落只做外围微调，本来就通顺的段落跳过不改；
- 先给修改对照表和理由，确认后再落稿。

### 3. 离线格式与盲审检查

改完章节、重画插图或准备送审前，运行只读检查脚本（不会改动原 `.docx` / `.pdf`）：

```bash
# 专业学位硕士：同时检查 DOCX、可编辑 SVG 源图目录和同版 PDF
python tools/neu-thesis-toolkit/neu_thesis_check.py \
  "my-thesis/论文.docx" \
  --degree prof-master \
  --figures-dir "my-thesis/figures_svg" \
  --pdf "my-thesis/论文.pdf" \
  --json-out "reports/audit.json" \
  --md-out "reports/audit.md"

# 学术学位硕士 / 博士（没有现成 PDF 时可加 --render-pdf 用 LibreOffice 临时导出检查）
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/学硕.docx" --degree acad-master --render-pdf
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/博士.docx" --degree acad-doctor --render-pdf

# 学院明确沿用旧版“左校名+右章题”页眉，或文献使用东大样张中文全角标点
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/论文.docx" --header-style template --ref-style neu-sample

# 盲审匿名副本检查（务必另存副本，不要在实名稿上操作）
python tools/neu-thesis-toolkit/neu_thesis_check.py "my-thesis/论文_盲审.docx" --blind-review --strict
```

检查涵盖 A4 与 `160×247 mm` 版芯、专硕/学硕/博士扉页必填项、2026 页眉页脚、四级标题、双语图题表题、三线表线宽、公式编号、引文上标与参考文献闭环、SVG 按 Word 排版宽度换算后的印刷字号（`<= 10.5 pt`）、PNG 有效 DPI，以及 PDF 页码连续性和目录页码核对。完整规则和已知局限见 [`tools/neu-thesis-toolkit/README.md`](tools/neu-thesis-toolkit/README.md)。

---

## 硬性格式规范来源

本仓库整理并编码进检查脚本的硬性规则，来自**东北大学研究生院《申请硕士学位相关表格材料（2026年版）》**中的官方文件：

- `5-硕士学位论文格式（专业学位，2026年6月版）.doc`（15 页，正文版式体例 + 专业学位完整样张）
- `5-硕士学位论文格式（学术学位，2026年6月版）.doc`（15 页，学术学位完整样张）
- `6-最终版硕士学位论文封面.doc`（研究生双 A4 标准封面）
- `9-硕士学位材料（专业学位 / 学术学位，2026年6月版）.doc`（14 类选题来源枚举、4 类论文类型、双导师与评阅要求）
- `8-硕士学位论文或实践成果答辩表决意见票（2025版）.docx`（答辩表决与成绩分级）

说明：
1. 官方文件 `5-硕士学位论文格式` 第 1 节写明，该规范“专为我校申请硕士、博士学位人员撰写打印学位论文时使用”，第 3 节封面亦涵盖博士与硕士标准封面，因此工具同步支持 `prof-master`、`acad-master`、`acad-doctor`、`prof-doctor` 四种参数。
2. 仓库只整理公开条文要点与检查逻辑，不附带学校原始 `.doc` 文件。具体要求请以东北大学研究生院官网和所在学院当年的正式通知为准，完整条文对照见 [`docs/neu-official-rules-2026.md`](docs/neu-official-rules-2026.md)。

---

## 注意事项

- **学术规范**：这些工具只用于语言润色、逻辑排查、格式自检和范文结构参考，不能拿来代写论文、编造数据或试图规避查重/AIGC 检测。所有内容和结论需由作者本人核实负责；若学校或学院要求披露 AI 辅助使用情况，请按规定说明。
- **校库与版权**：`neu_portal_search.py` 只面向已获授权的校内网 / OpenVPN 环境，内置请求间隔（`>= 0.5s`，默认 `1.2s`）和下载数量上限，遇到登录页或验证码会直接停止。下载的 PDF 仅供个人阅读，请勿上传到公开仓库或外传。
- **涉密与待申专利内容**：`neu_thesis_check.py`、`exemplar_screener.py`、`skill_scaffold.py` 全部在本地离线运行，不联网。但在用云端大模型调用润色 Skill 时，文本会发往对应模型接口；如果涉及涉密项目、未申请专利的核心方案或企业保密数据，请先脱敏或改用本地模型。
- **人工复核不可省略**：自动检查无法替代在 Word / WPS 里逐页看最终 PDF，特别是封面签字位、复杂公式换行、转轮廓图片、跨页续表以及盲审文档属性/批注/截图脱敏。更多细节见 [`docs/academic-integrity-and-privacy.md`](docs/academic-integrity-and-privacy.md)。

---

## 测试与协作

运行离线单元测试（需要 `pytest`）：

```bash
python -m pytest tests/unit -q
```

如果使用 LaTeX 写东北大学学位论文，可以配合社区维护的东大 LaTeX 模板（如 `NEUAI/neuthesis-enhanced`、`AIR-hl/neu-master-thesis-template`、`sci-m-wang/NEU-Thesis`）一起使用。同类开源写作技能的调研笔记放在 [`docs/github-benchmark-and-pitfalls.md`](docs/github-benchmark-and-pitfalls.md)。

欢迎东大各学院的同学通过 [CONTRIBUTING.md](CONTRIBUTING.md) 补充学院细则、博士规范细节或合成测试用例。

## License

[MIT](LICENSE)
