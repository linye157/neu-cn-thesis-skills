"""按可复核的排版和结构指标离线筛选本地 PDF。"""
import argparse
from collections import Counter
from pathlib import Path
import re
import shutil
import subprocess
import sys

from pdf_checks import command, extract_pages, key
from toolkit_common import cell, check_outputs, reports, run_cli, write_text

TIERS = ("A_精选标杆候选", "B_专项参考", "C_反面教材与淘汰")
CHAPTER = re.compile(r"^第\s*([一二三四五六七八九十\d]+)\s*章\s*(.{1,60})$")
CAP = re.compile(r"^(图|表|Fig\.?|Table)\s*(\d+|[A-Z])[.．-](\d+)(?!\d)", re.I)
ERROR = re.compile(r"错误[!！](?:未定义书签|未找到引用源|找不到引用源)|"
                   r"error!(?:bookmarknotdefined|referencesourcenotfound)", re.I)


def detect_degree(cover):
    if "博士" in cover:
        return "博士"
    if "专业学位" in cover or "专业硕士" in cover:
        return "专硕"
    if "学术学位" in cover or "学科门类" in cover or "学术硕士" in cover:
        return "学硕"
    return "硕士" if "硕士" in cover else "未知"


def pair_counts(chinese, english):
    count = sum(chinese.values())
    paired = sum((chinese & english).values())
    return count, sum(english.values()), paired / count if count else None


def metrics(pages):
    lines = [s.strip() for page in pages for s in page.splitlines() if s.strip()]
    text = "\n".join(lines)
    compact = key(text)
    cover = key("\n".join(pages[:4]))
    abstract = re.search(r"(?:^|\n)摘\s*要\s*[:：]?(.*?)(?:关\s*键\s*词|(?:\n|^)abstract\b|\n目\s*录)",
                         text, re.S | re.I)
    kw = next((line for line in lines if re.match(r"^key\s*words?\s*[:：]", line, re.I)), "")
    counts = {k: Counter() for k in ("图", "表", "fig", "table")}
    chapters, headers = {}, Counter()
    references = []
    in_refs = False
    for line in lines:
        title = CHAPTER.match(line)
        if title:
            cleaned = re.sub(r"(?:[.．·…⋯]{2,}|\s{2,})\s*\d+\s*$", "", title[2]).strip()
            if cleaned and not cleaned.endswith(("。", "；", "！")):
                chapters.setdefault(title[1], cleaned)
        m = CAP.match(line) if not re.search(r"[.．·…⋯]{2,}\s*\d+$", line) else None
        if m and not re.match(r"(?:中|为|所示|可知|是)", line[m.end():]):
            counts[m[1].lower().strip(".")][(m[2], m[3])] += 1
        if key(line) == "参考文献":
            in_refs = True
        if in_refs and re.match(r"^(?:致谢|附录|个人简历)", key(line)):
            in_refs = False
        ref = re.match(r"^\[\s*(\d+)\s*\]", line)
        if ref and in_refs:
            references.append(int(ref[1]))
    for page in pages[len(pages)//4: max(len(pages)//4+1, len(pages)*4//5)]:
        first = next((line.strip() for line in page.splitlines() if line.strip()), "")
        if re.search(r"东北大学[硕博]士学位论文", key(first)):
            headers["校名与章题"] += 1
        elif CHAPTER.match(first):
            headers["仅章号章题"] += 1
    fig, fig_en, fr = pair_counts(counts["图"], counts["fig"])
    tab, tab_en, tr = pair_counts(counts["表"], counts["table"])
    return dict(pages=len(pages), degree=detect_degree(cover), bookmark_error=bool(ERROR.search(compact)),
                abstract_chars=len(re.findall(r"[\u4e00-\u9fff]", abstract[1])) if abstract else 0,
                keywords_ok=bool(re.fullmatch(r"Key words:\s*[^;；，,]+(?:;[^;；，,]+)+", kw)),
                keyword_mixed=bool(kw and re.search("[，,；：]", kw)),
                chapters=list(chapters.values()), chapter_count=len(chapters),
                figures=fig, figures_en=fig_en, figure_pair_rate=fr,
                tables=tab, tables_en=tab_en, table_pair_rate=tr,
                equations=len(re.findall(r"[(（]\s*(?:\d+|[A-Z])[.-]\d+\s*[)）]\s*$", text, re.M)),
                max_reference=max(references, default=0), ablation="消融" in compact,
                system=any(re.search(r"系统.*(?:设计|实现|开发)|工程实现", t) for t in chapters.values()),
                header_style=headers.most_common(1)[0][0] if headers else "未识别")


def score(row, degree="auto"):
    doctor = degree == "doctor" or degree == "auto" and row["degree"] == "博士"
    losses, flags = [], []

    def deduct(n, why, hard=False):
        losses.append({"points": n, "reason": why})
        if hard:
            flags.append(why)

    low, high = (110, 240) if doctor else (65, 130)
    if row["bookmark_error"]:
        deduct(15, "目录断链或域错误", True)
    pages = row["pages"]
    if not low <= pages <= high:
        deduct(10, "页数偏离经验范围", pages < (65 if doctor else 40))
    for kind, field, weight in (("图", "figure", 13), ("表", "table", 12)):
        rate = row[field+"_pair_rate"]
        if rate is None:
            deduct(5, "未识别中文" + kind + "题")
        elif rate < .85:
            deduct(weight if rate < .7 else 5, "双语" + kind + "题配对不足", rate < .7)
    lower, upper, minimum, maximum = (1000, 2500, 600, 3500) if doctor else (600, 1100, 300, 1400)
    count = row["abstract_chars"]
    if not lower <= count <= upper:
        deduct(10, "摘要缺失或篇幅偏离经验范围", not minimum <= count <= maximum)
    if not row["keywords_ok"]:
        deduct(5, "英文关键词格式异常", row["keyword_mixed"])
    if not 5 <= row["chapter_count"] <= 8:
        deduct(12, "章结构需复核", row["chapter_count"] < 2)
    if not row["ablation"]:
        deduct(4, "未识别消融实验")
    if not row["system"] and row["degree"] == "专硕":
        deduct(4, "未识别系统实现章")
    if row["max_reference"] < (100 if doctor else 45):
        deduct(12, "文献序号不足或缺失", not row["max_reference"])
    if not row["equations"]:
        deduct(3, "未识别编号公式")
    points = max(0, 100-sum(x["points"] for x in losses))
    tier = TIERS[2] if flags or points < 60 else TIERS[0] if points >= 80 else TIERS[1]
    row.update(score=points, tier=tier, deductions=losses, red_flags=flags)
    return row


def screen(path, degree):
    try:
        pages = extract_pages(path)
    except ValueError:
        pages = []
    row = metrics(pages)
    if shutil.which("pdfinfo"):
        try:
            info = command(["pdfinfo", str(path.resolve())])
            m = re.search(r"^Pages:\s*(\d+)", info, re.M)
            if m:
                row["pages"] = int(m[1])
        except (OSError, subprocess.SubprocessError):
            pass
    row.update(file=path.name, size_bytes=path.stat().st_size)
    score(row, degree)
    if not pages:
        row["red_flags"].append("无可提取文本，需目视复核")
    return row


def markdown(rows):
    lines = ["# 候选论文体检", "", "分数仅供人工初筛，视觉质量与研究价值需另行复核。", ""]
    for tier in TIERS:
        lines += ["## " + tier, "", "|文件|分数|页数|学位|章数|图/表|文献最大序号|红线|扣分|",
                  "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            if r["tier"] != tier:
                continue
            why = "、".join(f"{d['reason']} (-{d['points']})" for d in r["deductions"])
            lines.append("|" + "|".join(map(cell, (r["file"], r["score"], r["pages"], r["degree"],
                         r["chapter_count"], f"{r['figures']}/{r['tables']}", r["max_reference"],
                         "、".join(r["red_flags"]), why))) + "|")
        lines.append("")
    return "\n".join(lines)


def execute(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf-dir", type=Path, required=True)
    p.add_argument("--degree", choices=["auto", "master", "doctor"], default="auto")
    p.add_argument("--json-out", type=Path, default=Path("screening_report.json"))
    p.add_argument("--md-out", type=Path, default=Path("screening_report.md"))
    p.add_argument("--copy-to", type=Path)
    args = p.parse_args(argv)
    sources = sorted(x for x in args.pdf_dir.iterdir() if x.is_file() and x.suffix.lower() == ".pdf")
    if not sources:
        raise ValueError("目录中未找到 PDF")
    outputs = [args.json_out, args.md_out]
    if args.copy_to:
        outputs.append(args.copy_to / "INDEX.md")
    check_outputs(outputs, sources)
    rows = [screen(path, args.degree) for path in sources]
    rows.sort(key=lambda row: (row["tier"], -row["score"]))
    md = markdown(rows)
    if args.copy_to:
        for tier in TIERS:
            folder = args.copy_to / tier
            if folder.is_symlink() or not folder.resolve().is_relative_to(args.copy_to.resolve()):
                raise ValueError("分层文件夹不能链接到外部")
            folder.mkdir(parents=True, exist_ok=True)
        for row in rows:
            target = args.copy_to / row["tier"] / row["file"]
            if target.exists() or target.is_symlink():
                raise ValueError(f"目标文件已存在 {target.name}")
        for row in rows:
            src = args.pdf_dir / row["file"]
            target = args.copy_to / row["tier"] / src.name
            with src.open("rb") as origin, target.open("xb") as dest:
                shutil.copyfileobj(origin, dest)
        write_text(outputs[-1], md)
    reports(args.json_out, args.md_out, {"results": rows}, md)
    print(f"已筛选 {len(rows)} 篇")
    return 0


def main(argv=None):
    return run_cli(execute, argv)


if __name__ == "__main__":
    sys.exit(main())
