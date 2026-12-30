---
name: neu-thesis-exemplar-miner
description: >-
  按个人学位论文方向，从东北大学校内学位论文系统（或本地 PDF 目录）合规检索同方向优秀硕博论文，
  经客观质量体检与抽取质量校验剔除带伤入库的反面教材，实页对读高分标杆的章节结构、叙事区数字密度、
  论证风格与图表范式，并在本地生成个人领域风格 Skill（local-skills/<my-thesis-style>/）。
---

# 东北大学同方向优秀范文挖掘与个人风格 Skill 生成

不同学科与学位类型的优秀学位论文写法差异明显（例如材料冶金、计算机人工智能、控制工程、经管文法在章节结构、叙事区写法、实验表与图表风格上各有成熟范式）。本技能帮助东北大学硕博研究生围绕个人研究方向，合规筛选本校同方向高质量范文，并在本地构建贴合学科实际的个人风格 Skill。

> **重要合规与隐私边界**（详见仓库 `docs/academic-integrity-and-privacy.md`）：
> 1. 东北大学学位论文系统（`http://210.30.206.190/`）仅限本校师生通过校园网或学校授权 VPN 访问；
> 2. 检索工具内置请求间隔限制（`>= 0.5 s`）与小批量上限保护，**严禁绕过任何验证码或认证页**；
> 3. 下载至本地工作区的参考 PDF 及生成的个人风格 Skill（默认存于 `.gitignore` 忽略的 `workspace/`、`local-skills/`）仅供本人学习规范与结构，**严禁上传公开仓库或摘抄原论文正文**。

---

## 端到端 5 步工作流

### Step 1 · 解析用户论文画像与检索策略
先向用户收集（或从其大纲/摘要中提取）以下 5 项信息：
1. **学位类型**：`prof-master`（专硕）/ `acad-master`（学硕）/ `acad-doctor`（学博）/ `prof-doctor`（专博）；
2. **学院、学科专业与学科形态**：理工实验/算法类（默认 `--profile engineering`）或经管/文法/纯设计类（可用 `--profile general`，免除对消融实验与编号公式的偏科扣分）；
3. **论文主题与 3–6 组核心检索词**：兼顾核心方法词、研究对象词与交叉组合词；
4. **数据源模式**：
   - **模式 A（校内网 / OpenVPN 在线合规检索）**：使用 `tools/neu-thesis-toolkit/neu_portal_search.py` 检索东大校内学位论文库（可叠加 `--award master|doctor` 优先查看校优秀硕/博论文）；
   - **模式 B（纯离线本地 PDF 模式）**：若用户不在校园网，或已自行从图书馆/知网整理好同方向 PDF，直接跳过 Step 2 进入 Step 3。

### Step 2 · （模式 A）合规检索与小批量获取候选范文
读取 [东大校内学位论文库合规检索指南](./references/neu-portal-guide.md)，执行以下操作：
1. 先探测校内网 / OpenVPN 连通性（脚本默认绕过本地系统代理直连校园 VPN）：
   ```powershell
   python tools/neu-thesis-toolkit/neu_portal_search.py --check-connectivity
   ```
2. 执行多关键词或校优论文检索（默认仅采集题录元数据，不自动下载 PDF）：
   ```powershell
   python tools/neu-thesis-toolkit/neu_portal_search.py `
     --query "<核心词1>" --query "<核心词2>" --query "<领域词3>" `
     --degree master --min-year 2023 --pages 2 `
     --fetch-details --max-details 30 `
     --json-out workspace/candidates.json --md-out workspace/candidates.md
   ```
3. 与用户核对 `workspace/candidates.md`，挑选 **10–18 篇最贴近研究方向、同学院/近三年优先** 的候选篇目，小批量下载至本地忽略目录 `workspace/exemplars_raw/`（受 `--max-download` 上限与 `%PDF` 文件头校验保护）。

### Step 3 · 客观质量体检、抽取质量核查与反面教材淘汰
> **关键教训**：
> 1. 并非所有已入库学位论文都是规范标杆，常见“带伤入库”样本（如目录残留 `错误!未定义书签`、大量漏配英文图题/表题、英文关键词格式错乱、摘要篇幅失控）；
> 2. 自动文本截取也容易出现残缺（如终章为空、只截到标题、半句截断或混入页眉与跨页表格），**必须先核验抽取状态再做统计，绝不能把空抽样本计作 0 后求平均**。

读取 [候选范文质量评分与淘汰红线](./references/screening-rubric.md)，运行离线质量筛选器：
```powershell
python tools/neu-thesis-toolkit/exemplar_screener.py `
  --pdf-dir workspace/exemplars_raw `
  --degree auto `
  --profile engineering `
  --json-out workspace/screening_report.json `
  --md-out workspace/screening_report.md `
  --copy-to workspace/exemplars_curated
```
审阅 `workspace/screening_report.md`：
- 精选 **6–10 篇 `A_精选标杆候选`** 作为正向标杆，重点核查其摘要与终章的抽取状态与数字密度基线；
- 将 **`C_反面教材与淘汰`** 检出的典型缺陷记录为个人避坑红线。

### Step 4 · 按印刷页深度对读标杆（实页验证 + 叙事/实验分离观察）
从入选的 `A_精选标杆候选` 中挑选最具代表性的 3–6 篇，**使用 `pdftotext -layout` 或直接查看 PDF 实页**（禁止仅凭脚本摘要碎片下结论），按 4 个维度提炼学科规律（**仅提炼结构模式、表达分工与视觉规范，严禁摘抄原论文正文**）：
1. **篇章与章名公式**：统计常见章数、各章命名结构与递进关系（特别是核心方法章之间如何由前章未解问题自然引出后章）；
2. **叙事区真实写法（摘要、1.3 研究内容、各章小结、终章实页）**：重点观察标杆论文在摘要和终章**究竟放不放实验数字**、如何用文字讲清研究对象困难与设计思路、终章如何用认识回应绪论并落到具体待解问题；**严禁臆造“摘要必须逐条报定量提升”等与标杆相反的条款**；
3. **实验页与系统页组织方式**：观察实验页如何“先总判断、再解释关键分层/机制”，专硕系统章如何按用户/业务操作链路串联完整实例；
4. **图表与三线表视觉范式**：抽查代表性路线图、架构图、实验数据图与主实验三线表（可配合 `pdftoppm` 渲染关键页目视复核排版与配色）。

> **三栏口径原则**：沉淀个人 Skill 时，必须明确标出哪些是**学校 2026 硬规定**、哪些是**标杆实测观察（附有效样本数与例外说明）**、哪些是**个人编辑门槛**，严禁把“标杆中位数”或“个人门槛”包装成“学校硬要求”。

### Step 5 · 生成个人风格 Skill 并接入润色与校验工作流
参照 [个人风格 Skill 生成模板](./references/personal-skill-template.md)，先运行脚手架生成目录与量化基线（自动汇总有效标杆的摘要/终章数字密度分布与抽取告警）：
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
随后由 Agent 将 Step 4 实页对读提炼出的**三栏口径区分、一页研究对应表模板、叙事/实验分区约束、学科章名公式、术语表、图表规范与反面教材红线**完整填入：
- `local-skills/neu-style-<slug>/SKILL.md`
- `local-skills/neu-style-<slug>/references/exemplar-profile.md`
- `local-skills/neu-style-<slug>/references/domain-style-guide.md`
- `local-skills/neu-style-<slug>/references/figure-table-blueprint.md`

最后提示用户将生成的个人 Skill 复制到个人论文目录的 `.agents/skills/`（或 `~/.claude/skills/` / `~/.codex/skills/`），即可与 **`neu-thesis-polish`** 和 **`neu-thesis-format-check`** 协同使用。

---

## 按需加载参考文档

| 场景 | 参考文档 |
|---|---|
| 校园网 / OpenVPN 连通排查、校优论文检索参数与代理绕过说明 | [neu-portal-guide.md](./references/neu-portal-guide.md) |
| 100 分制质量评分规则、学科模式、抽取质量核查与红线淘汰标准 | [screening-rubric.md](./references/screening-rubric.md) |
| 个人领域风格 Skill 目录结构、三栏口径规范与版权合规边界 | [personal-skill-template.md](./references/personal-skill-template.md) |
