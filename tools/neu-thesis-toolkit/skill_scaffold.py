"""生成仅供本地使用的个人领域风格 Skill。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import sys

from exemplar_screener import TIERS
from toolkit_common import check_outputs, degree, run_cli, write_text

GUIDE = """# 学科写作指南

仅从已授权实页对读的标杆中归纳规律，标明有效样本数和适用边界。每项用自己的话填写，严禁摘抄原论文正文。

## 一、三栏口径区分（禁止混用）
|口径层级|依据来源|示例条文|
|---|---|---|
|学校 2026 硬规定|东北大学研究生院 2026 版官方格式文件|版芯 160×247 mm、双语五号题注、图内字号 <=10.5 pt|
|标杆实测观察|本方向 A 级标杆实页抽查（标明有效样本数）|待填写（如摘要与终章数字密度中位数、常见章数）|
|个人编辑门槛|作者自定润色与去报告化标准|待填写（如摘要/终章净数字上限、英文摘要逐项回译）|

## 二、一页研究对应表（动笔或重写前先填）
|核心研究内容|1.3 提出什么困难与设计思路|核心章证据落点|终章总结（获得什么认识）|终章展望（缺失条件 + 可检验办法）|
|---|---|---|---|---|
|研究内容 1|待填写|第 3 章|待填写|待填写|
|研究内容 2|待填写|第 4 章|待填写|待填写|
|研究内容 3（如有）|待填写|第 5 章|待填写|待填写|
|系统/工程验证（如有，单独收束）|待填写|系统章|待填写|待填写|

## 三、叙事区与实验区分离规则
- **叙事区（摘要、1.3 研究内容、章首引言、本章小结、总结与展望）**：重研究问题、设计选择与凝练认识；不堆砌实验分母、多组升降数字、p 值、置信区间或单测通过数，也不在小结/终章重复抄写实验成绩单。
- **实验区（方法、实验设置、结果分析、章末局限讨论）**：图表分析遵循“总判断 → 关键分层或反例 → 有依据的解释”，禁止按表格行逐格顺读全部小数；外推局限集中至章末独立讨论段，避免句号后附加“（注：……）”补丁括号。
- **英文摘要回译核对**：与中文逐项对齐主体、动作、对象、证据强度与否定范围。

## 四、章名公式与论证结构
- 方法章的研究对象、限定条件、方法与目标如何排列？
- 前一章遗留的未解问题如何自然引出下一章？
- 实验章与系统章各自回答哪些问题？

## 五、术语表
|中文术语|英文全称|缩写|符号与单位|禁用混称|
|---|---|---|---|---|
|待补充|||||

## 六、本学科去报告化与空泛表述改写
|常见病灶|问题所在|本学科改写模板|
|---|---|---|
|效果显著|缺统计检验或对照条件|在指定协议下与基线比较，有检验支撑时才写“统计显著”|
|句号后补丁括号|把协议说明当免责补丁贴在结论后|改变结论含义的短限定融入正文，外推限制集中入章末讨论|

严禁补造数据或无独立消融时将推测写成确定因果。保留不能由现有证据回答的问题。
"""

BLUEPRINT = """# 学科图表设计

## 核心插图
结合标杆 PDF 实页抽查，为研究路线图、方法结构图、实验对比图、误差/案例图与系统图分别填写用途、阅读顺序、输入输出、
图例、低饱和配色、灰度辨识、坐标单位、误差线含义与双语图题。记录 Word 实际排版宽度与按宽度折算后的最小/最大字号（<=10.5 pt）。

## 实验主表
填写样本范围、基线、分组、指标方向及单位、统计口径、有效位数与缺失值标识。
采用规范三线表（顶底线 1.5 pt、栏目线 0.5–0.75 pt、无竖线），说明最优值标记、显著性检验与表注。列出每张表对应的论点与证据来源，润色前后须逐格核对零差异。
"""


def patterns(titles):
    labels = Counter()
    for title in titles:
        for term, label in [("绪论|引言", "绪论"), ("基础|理论", "理论基础"),
                            ("系统.*实现", "系统设计与实现"), ("实验|验证", "实验与验证"),
                            ("方法|模型", "研究对象与方法"), ("结论|总结", "结论与展望")]:
            if re.search(term, title):
                labels[label] += 1
                break
        else:
            labels["其他"] += 1
    return "、".join(f"{k}（{v}）" for k, v in labels.most_common()) or "待精读"


def _density_line(rows, status_key, net_key, density_key, label):
    valid = [r for r in rows if r.get(status_key) == "ok" and isinstance(r.get(net_key), int)]
    invalid = len(rows) - len(valid)
    if not valid:
        return f"- {label}：暂无可验证样本（须实页打开标杆 PDF 人工核查，严禁将空抽样本计作 0）"
    nets = [r[net_key] for r in valid]
    dens = [float(r.get(density_key, 0.0)) for r in valid]
    note = f"；另有 {invalid} 篇抽取不完整已剔除统计，须实页复核" if invalid else ""
    return (f"- {label}（有效样本 {len(valid)}/{len(rows)}）：净数字 {min(nets)}–{max(nets)}（中位数 {median(nets):g}），"
            f"每百字符 {min(dens):.2f}–{max(dens):.2f}（中位数 {median(dens):.2f}）{note}")


def profile(path):
    rows = []
    if path:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("results") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not all(isinstance(r, dict) and
                                                 r.get("tier") in TIERS for r in rows):
            raise ValueError("筛选报告缺少有效的 results 或 tier")
    selected = [r for r in rows if r["tier"] == TIERS[0]]
    result = ["# 标杆量化分布", "",
              f"入选 {len(selected)} 篇 A 级标杆。仅归纳客观分布，叙事写法与视觉质量须实页对读 PDF 复核。", ""]
    for key, name in [("pages", "页数"), ("chapter_count", "章数"), ("figures", "图数"),
                      ("tables", "表数"), ("max_reference", "参考文献最大序号")]:
        values = [r[key] for r in selected if isinstance(r.get(key), int)]
        result.append(f"- {name} " + (f"{min(values)}–{max(values)}" if values else "待统计"))
    result += ["", "## 叙事区数字密度基线（仅统计抽取状态为 ok 的 A 级标杆）", ""]
    if selected:
        result.append(_density_line(selected, "abstract_extract_status", "abstract_num_net",
                                    "abstract_num_per_100", "中文摘要"))
        result.append(_density_line(selected, "conclusion_extract_status", "conclusion_num_net",
                                    "conclusion_num_per_100", "终章总结与展望"))
    else:
        result.append("- 待补充（请先筛选标杆并实页核对摘要与终章）")
    titles = [t for r in selected if isinstance(r.get("chapters"), list)
              for t in r["chapters"] if isinstance(t, str)]
    result += ["", "## 典型章标题模式", "", patterns(titles), "", "## 页眉样式", ""]
    headers = Counter(r.get("header_style") for r in selected if r.get("header_style")
                      in ("仅章号章题", "校名与章题", "未识别"))
    result.append("、".join(f"{k}（{v}）" for k, v in headers.items()) or "待抽查")
    result += ["", "## 反面教材红线", ""]
    flags = {s for r in rows if r["tier"] == TIERS[2] and isinstance(r.get("red_flags"), list)
             for s in r["red_flags"] if isinstance(s, str) and len(s) <= 40 and "\n" not in s}
    result.extend("- " + s for s in sorted(flags or {"未提取到红线，仍需人工检查"}))
    return "\n".join(result)


def execute(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--skill-name", required=True)
    p.add_argument("--topic", required=True)
    p.add_argument("--degree", required=True, type=degree)
    p.add_argument("--discipline", required=True)
    p.add_argument("--keywords", required=True, nargs="+")
    p.add_argument("--screening-json", type=Path)
    p.add_argument("--out-dir", type=Path, default=Path("local-skills"))
    p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    slug = a.skill_name
    if (len(slug) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
            or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", slug)):
        p.error("名称须为小写字母或数字组成的短横线分词，最多 64 个字符")
    root = a.out_dir / slug
    refs = root / "references"
    if root.exists() and not a.force:
        raise ValueError("同名目录已存在，确认覆盖四个模板后使用 --force")
    for folder in (root, refs):
        if folder.is_symlink() or not folder.resolve().is_relative_to(a.out_dir.resolve()):
            raise ValueError("拒绝写入链接目录")
    keywords = [kw.strip() for item in a.keywords for kw in re.split(r"[,，、;；]+", item) if kw.strip()]
    if not keywords:
        p.error("请提供至少一个有效关键词")
    skill = f"""---
name: {slug}
description: "在本地起草或精修本方向学位论文、核对叙事区与实验区分工及图表规范时使用，结合个人领域规律与东北大学 2026 通用要求。"
---

# 个人学科写作风格

- 研究方向：{a.topic}
- 学位类型：{a.degree}
- 所在学科：{a.discipline}
- 核心关键词：{'、'.join(keywords)}

## 使用流程
1. 查看[标杆分布](references/exemplar-profile.md)，核对有效样本数、叙事区数字密度与反面教材红线；仅实页精读已获授权的本地标杆 PDF，禁止凭残缺摘录下结论。
2. 涉及正文起草或重构时，必读[写作指南](references/domain-style-guide.md)与[图表规范](references/figure-table-blueprint.md)，先填写一页研究对应表，严格区分“学校硬规定 / 标杆实测观察 / 个人编辑门槛”，严禁摘抄原论文正文。
3. 与 `neu-thesis-polish` 协同：落实叙事区（摘要/研究内容/小结/终章）与实验区分流，不堆砌成绩单、不打句号后补丁括号、不逐格顺读表格，同时锁定正文主表与冻结实验事实零篡改。
4. 调用 `neu-thesis-format-check` 及 `neu_thesis_check.py --style-strict --strict` 执行格式与文风双检，并通过原生 Word/WPS 导出 PDF 核验公式与目录；执笔者不单独终审自己重写的摘要与终章。冲突时以学校当年正式规定为准。
"""
    files = {root/"SKILL.md": skill, refs/"exemplar-profile.md": profile(a.screening_json),
             refs/"domain-style-guide.md": GUIDE, refs/"figure-table-blueprint.md": BLUEPRINT}
    check_outputs(files, [a.screening_json])
    root.mkdir(parents=True, exist_ok=a.force)
    for path, text in files.items():
        write_text(path, text)
    print(f"已生成 {slug}，请将个人材料留在本地")
    return 0


def main(argv=None):
    return run_cli(execute, argv)


if __name__ == "__main__":
    sys.exit(main())
