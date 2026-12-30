# 个人专属领域风格 Skill 生成模板与版权合规边界

`tools/neu-thesis-toolkit/skill_scaffold.py` 会在用户本地的 `local-skills/<skill-name>/`（已加入 `.gitignore`，不会污染公开仓库）生成专属领域风格 Skill 骨架，随后由 Agent 结合精读结果补全。

---

## 一、生成目录结构

```text
local-skills/neu-style-<slug>/
├── SKILL.md                             # 专属风格入口：课题画像、调用时机与通用 Skill 协同方式
└── references/
    ├── exemplar-profile.md              # 由 screening_report.json 自动汇总的量化基线与反面教材红线
    ├── domain-style-guide.md            # 本学科章名公式、论证结构、高频术语表与学科专属去 AI 味对照
    └── figure-table-blueprint.md        # 本学科高频插图类型（架构/机理/数据/系统）、配色与主实验表模板
```

---

## 二、内容填充原则（严格保护原作者版权）

在填写 `domain-style-guide.md` 与 `figure-table-blueprint.md` 时，**必须遵守“提炼模式、绝不抄袭原文”的原则**：

1. **允许且鼓励沉淀的内容**：
   - 量化统计分布（如“本方向 8 篇高分专硕论文平均 92 页、6–7 章、参考文献 58–76 篇、双语图题表题 100% 完整”）；
   - 抽象化的章名公式（如 `第X章 基于<核心机制>的<对象><任务>方法研究`）；
   - 论证与实验组织骨架（如“主对照表 + 消融表 + 参数敏感性折线 + 案例可视化”）；
   - 本学科常见标准专业术语与中英文缩略语规范；
   - 视觉排版规律（配色角色、坐标轴去脊线、表头指标带单位与箭头）；
   - 反面教材中暴露的高频格式事故清单。
2. **严禁写入专属 Skill 的内容**：
   - 严禁大段摘抄任何参考范文的中文或英文原句；
   - 严禁复制参考范文的特定实验数据、专有公式推导或原图；
   - 若打算与他人共享该领域模板，须先移除所有可识别具体原作者姓名与导师姓名的条目。

---

## 三、如何与本仓库通用 Skills 联动使用

将 `local-skills/neu-style-<slug>/` 复制到你的论文目录 `.agents/skills/`（或 `~/.claude/skills/` / `~/.codex/skills/`）后，在润色或写作时只需对 AI 说：

> “请同时遵循 `neu-thesis-polish`、`neu-thesis-format-check` 和我的专属风格技能 `neu-style-<slug>`，对第 3 章 3.2 节进行逻辑重构与保真去 AI 味润色，先输出 Before/After 审阅报告和 Author Check 清单。”
