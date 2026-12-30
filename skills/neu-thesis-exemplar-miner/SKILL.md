---
name: neu-thesis-exemplar-miner
description: >-
  按个人学位论文方向，从东北大学校内学位论文系统（或本地 PDF 目录）合规检索同方向优秀硕博论文，
  经客观质量体检自动剔除带伤入库的反面教材，提炼高分标杆的章节结构、写作风格与图表范式，
  并在本地自动生成个人专属领域风格 Skill（如 local-skills/<my-thesis-style>/）。
---

# 东北大学同方向优秀范文挖掘与专属风格 Skill 生成

不同学科与学位类型的优秀学位论文写法差异巨大（例如材料冶金、计算机人工智能、控制工程、经管文法各有成熟的章节范式、实验主表与图表风格）。本技能帮助每位东北大学硕博同学，**围绕自己的论文题目与研究方向，自动化、合规地建立一套“千人千面”的个人专属写作风格 Skill**。

> **重要合规与隐私边界**（详见仓库 `docs/academic-integrity-and-privacy.md`）：
> 1. 东北大学学位论文系统（`http://210.30.206.190/`）仅限本校师生通过校园网或学校授权 VPN 访问；
> 2. 检索工具内置礼貌限速（`>= 0.5s`）与小批量上限保护，**严禁绕过任何验证码或认证页**；
> 3. 下载至本地工作区的参考 PDF 及生成的个人专属 Skill（默认存于 `.gitignore` 忽略的 `exemplars/`、`local-skills/`）仅供本人学习规范与风格，**严禁上传公开仓库或照抄原论文内容**。

---

## 端到端 5 步工作流

### Step 1 · 解析用户论文画像与检索策略
先向用户收集（或从其提供的论文大纲/摘要中提取）以下 5 项信息：
1. **学位类型**：`prof-master`（专硕）/ `acad-master`（学硕）/ `acad-doctor`（学博）/ `prof-doctor`（专博）；
2. **学院与学科专业**：如计算机科学与工程学院、材料科学与工程学院、信息科学与工程学院、工商管理学院等；
3. **论文主题与 3–6 组核心检索词**：兼顾「核心技术词」「应用对象词」「交叉组合词」，避免过宽泛或过狭窄；
4. **数据源模式**：
   - **模式 A（校内网 / OpenVPN 在线合规检索）**：使用 `tools/neu-thesis-toolkit/neu_portal_search.py` 检索东大校内学位论文库（可叠加 `--award master|doctor` 优先查看校优秀硕/博论文）；
   - **模式 B（纯离线本地 PDF 模式）**：若用户不在校园网，或已经手动从学校论文库/知网/课题组整理好一批同方向 PDF，直接跳过 Step 2 进入 Step 3！

### Step 2 · （模式 A）合规检索与小批量获取候选范文
读取 [东大校内学位论文库合规检索指南](./references/neu-portal-guide.md)，执行以下操作：
1. 先探测校内网 / OpenVPN 连通性（脚本默认绕过 Clash/Mihomo 等本地系统代理，直连校园 VPN）：
   ```powershell
   python tools/neu-thesis-toolkit/neu_portal_search.py --check-connectivity
   ```
2. 执行多关键词与校优论文检索（仅获取元数据，先不盲目下载）：
   ```powershell
   python tools/neu-thesis-toolkit/neu_portal_search.py `
     --query "<核心词1>" --query "<核心词2>" --query "<领域词3>" `
     --degree master --min-year 2023 --pages 2 `
     --fetch-details --max-details 30 `
     --json-out workspace/candidates.json --md-out workspace/candidates.md
   ```
3. 与用户快速核对 `workspace/candidates.md`，从中挑选 **10–18 篇最贴近研究方向、同学院/近三年优先** 的候选篇目，小批量下载至本地忽略目录 `workspace/exemplars_raw/`（受 `--max-download` 上限与 `%PDF` 文件头校验保护）。

### Step 3 · 客观质量体检，自动剔除“反面教材”
> **关键教训**：并非所有已入库学位论文都是优秀标杆！实测中常见“带伤入库”的论文（如目录残留 `错误!未定义书签`、漏配大量英文图题/表题、英文关键词错写成 `KEY WORDS:` 或逗号分隔、中文摘要长达 1500+ 字失控）。

读取 [候选范文质量评分与淘汰红线](./references/screening-rubric.md)，运行离线质量筛选器：
```powershell
python tools/neu-thesis-toolkit/exemplar_screener.py `
  --pdf-dir workspace/exemplars_raw `
  --degree master `
  --json-out workspace/screening_report.json `
  --md-out workspace/screening_report.md `
  --copy-to workspace/exemplars_curated
```
审阅 `workspace/screening_report.md`：
- 精选 **6–10 篇 `A_精选标杆候选`** 作为正向写作与图表标杆；
- 记录 **`C_反面教材与淘汰`** 中检出的典型硬伤，写入专属避坑红线（切勿向反面教材学习！）。

### Step 4 · 深度精读标杆（结构 + 语感 + 抽页图表目视审查）
对入选的 6–10 篇标杆 PDF，按以下 4 个维度提炼学科规律（**仅提炼方法论、结构模式与视觉规范，绝不摘抄原论文正文段落**）：
1. **篇章与章名公式**：统计常见章数、各章命名句式（尤其核心方法章、实验章、专硕工程系统章的命名长度与递进逻辑）；
2. **摘要与论证节奏**：提炼本学科高分摘要的段数、字数、问题切入方式与定量结果呈现习惯；
3. **核心章节段落衔接**：总结章首导读、公式引入、主表/消融结果分析、边界讨论与章末承启的典型结构；
4. **图表与三线表视觉范式**：抽查标杆 PDF 中最具代表性的技术路线图、模型/机理图、实验数据图与主实验三线表（若有 `pdftoppm` 可渲染关键页查看版面美学与配色规律）。

### Step 5 · 一键生成个人专属风格 Skill 并接入工作流
参照 [个人专属风格 Skill 生成模板](./references/personal-skill-template.md)，先运行脚手架生成目录与量化基线：
```powershell
python tools/neu-thesis-toolkit/skill_scaffold.py `
  --skill-name "neu-style-<你的方向英文简称>" `
  --topic "<你的论文研究方向概要>" `
  --degree prof-master `
  --discipline "<所在学院与学科专业>" `
  --keywords "<关键词1,关键词2,关键词3>" `
  --screening-json workspace/screening_report.json `
  --out-dir local-skills
```
随后由 Agent 将 Step 4 提炼出的**学科章名公式、论证结构、领域术语表、图表规范与反面教材红线**完整填入：
- `local-skills/neu-style-<slug>/SKILL.md`
- `local-skills/neu-style-<slug>/references/exemplar-profile.md`
- `local-skills/neu-style-<slug>/references/domain-style-guide.md`
- `local-skills/neu-style-<slug>/references/figure-table-blueprint.md`

最后提示用户：将生成的专属 Skill 复制到个人论文项目的 `.agents/skills/`（或 `~/.claude/skills/` / `~/.codex/skills/`），即可与 **`neu-thesis-polish`** 和 **`neu-thesis-format-check`** 协同使用！

---

## 按需加载参考文档

| 场景 | 参考文档 |
|---|---|
| 校园网 / OpenVPN 连通排查、校优论文检索参数与代理绕过说明 | [neu-portal-guide.md](./references/neu-portal-guide.md) |
| 100 分制质量评分规则与 6 类反面教材一票淘汰标准 | [screening-rubric.md](./references/screening-rubric.md) |
| 个人专属领域风格 Skill 目录结构、填充规范与版权合规边界 | [personal-skill-template.md](./references/personal-skill-template.md) |
