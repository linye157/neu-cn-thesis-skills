"""生成仅供本地使用的个人领域风格 Skill。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

from exemplar_screener import TIERS
from toolkit_common import check_outputs, degree, run_cli, write_text

GUIDE = """# 学科写作指南

仅从已授权阅读的标杆中归纳规律，标明样本数量和适用边界。每项用自己的话填写。

## 章名公式
- 方法章的研究对象、限定条件、方法与目标如何排列？
- 实验章和系统章各回答哪些问题？怎样承接上一章？

## 论证结构
- 章首问题 → 假设与条件 → 方法 → 对照证据 → 局限 → 章末衔接
- 指标定义、比较基准、统计不确定性、失效案例和适用范围

## 术语表
|中文术语|英文全称|缩写|符号与单位|禁用混称|
|---|---|---|---|---|
|待补充|||||

## 去除空泛表述
|常见空话|缺少的证据|本学科改写模板|
|---|---|---|
|效果显著|基准、条件、量值与误差|在指定条件下，与基准比较，报告指标变化及不确定性。|

严禁补造数据。保留不能由现有证据回答的问题。
"""

BLUEPRINT = """# 学科图表设计

## 核心插图
为研究流程、方法结构、结果对比和误差分析各填写用途、阅读顺序、输入输出、
图例、配色、灰度辨识、坐标单位、误差线含义与双语图题。记录实际排版宽度与最小字号。

## 实验主表
填写样本范围、基线、分组、指标方向及单位、统计口径、有效位数与缺失值标识。
采用三线表，说明最优值标记、显著性检验和脚注。列出每张表对应的论点与证据来源。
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


def profile(path):
    rows = []
    if path:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("results") if isinstance(data, dict) else data
        if not isinstance(rows, list) or not all(isinstance(r, dict) and
                                                 r.get("tier") in TIERS for r in rows):
            raise ValueError("筛选报告缺少有效的 results 或 tier")
    selected = [r for r in rows if r["tier"] == TIERS[0]]
    result = ["# 标杆量化分布", "", f"入选 {len(selected)} 篇。仅归纳结构，样本规律须经目视复核。", ""]
    for key, name in [("pages", "页数"), ("chapter_count", "章数"), ("figures", "图数"),
                      ("tables", "表数"), ("max_reference", "参考文献最大序号")]:
        values = [r[key] for r in selected if isinstance(r.get(key), int)]
        result.append(f"- {name} " + (f"{min(values)}–{max(values)}" if values else "待统计"))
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
description: "在本地精修本方向学位论文、规划章节及图表时使用，结合个人领域规范与东北大学通用要求。"
---

# 个人学科写作风格

- 研究方向 {a.topic}
- 学位 {a.degree}
- 学科 {a.discipline}
- 关键词 {'、'.join(keywords)}

1. 查看[标杆分布](references/exemplar-profile.md)，核对样本范围和红线。仅精读获授权的本地标杆。
2. 结合[写作指南](references/domain-style-guide.md)和[图表规范](references/figure-table-blueprint.md)归纳本学科习惯。禁止摘抄正文。
3. 与 neu-thesis-polish 协作，按证据链精修段落，保持术语一致，不补造结果。
4. 调用 neu-thesis-format-check 核对学位类型、双语题注、参考文献和盲审要求。冲突时以本届正式规定为准。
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
