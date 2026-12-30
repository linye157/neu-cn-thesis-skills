"""东北大学硕博学位论文离线体检。"""
import argparse
from collections import Counter
from pathlib import Path
import re
import sys

from docx_checks import check_docx
from figure_checks import check_directory
from pdf_checks import check_pdf, inspect_pages, render_pages
from style_checks import check_style
from toolkit_common import RULES, cell, check_outputs, degree, reports, run_cli


def execute(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", nargs="?", type=Path, help="待检查的 DOCX")
    parser.add_argument("--docx", type=Path)
    parser.add_argument("--degree", type=degree, default="prof-master", metavar="DEGREE")
    parser.add_argument("--header-style", choices=["2026", "template"], default="2026")
    parser.add_argument("--ref-style", choices=["gb7714", "neu-sample"], default="gb7714")
    parser.add_argument("--blind-review", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--strict-ai", action="store_true")
    parser.add_argument("--style", action="store_true", help="启用可选学术文风与去技术报告化只读检查")
    parser.add_argument("--style-strict", action="store_true", help="启用严格学术文风门禁（命中风格告警即返回 1）")
    parser.add_argument("--style-whitelist", action="append", default=[],
                        help="补充本学科模型/指标白名单（可重复传参或逗号分隔，如 ResNet-50,MyModelV2）")
    parser.add_argument("--figures-dir", type=Path)
    pdf = parser.add_mutually_exclusive_group()
    pdf.add_argument("--pdf", type=Path)
    pdf.add_argument("--render-pdf", action="store_true")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--md-out", type=Path)
    args = parser.parse_args(argv)
    if bool(args.document) == bool(args.docx):
        parser.error("请指定一个 DOCX 文件")
    path = args.document or args.docx
    inputs = [path, args.pdf]
    if args.figures_dir:
        inputs.extend(p for p in args.figures_dir.rglob("*") if p.is_file() and
                      p.suffix.lower() in (".svg", ".png"))
    check_outputs([args.json_out, args.md_out], inputs)
    items = []
    widths = check_docx(path, items, args.degree, args.header_style, args.ref_style, args.blind_review)
    style_stats = None
    if args.style or args.style_strict:
        whitelist = [tok.strip() for raw in args.style_whitelist
                     for tok in re.split(r"[,，;；\s]+", raw) if tok.strip()]
        style_stats = check_style(path, items, strict=args.style_strict, degree=args.degree,
                                  extra_whitelist=whitelist)
    if args.figures_dir:
        check_directory(items, args.figures_dir, widths)
    if args.pdf:
        check_pdf(items, args.pdf)
    if args.render_pdf:
        inspect_pages(items, render_pages(path, items=items))
    counts = Counter(x["severity"] for x in items)
    failed = bool(
        counts["ERROR"]
        or (args.strict and counts["WARN"])
        or (args.style_strict and any(x["severity"] == "WARN" and x["code"].startswith("STYLE_") for x in items))
        or (args.strict_ai and any(x["code"] == "AI_STYLE" for x in items))
    )
    summary = {level: counts[level] for level in ("ERROR", "WARN", "INFO")}
    data = dict(version=RULES["version"], degree=args.degree, header_style=args.header_style,
                ref_style=args.ref_style, summary=summary, issues=items, failed=failed)
    if style_stats is not None:
        data["style"] = style_stats
    md = ["# 论文体检", "", " / ".join(f"{k} {v}" for k, v in summary.items()), "",
          "|级别|规则|位置|说明|", "|---|---|---|---|"]
    for row in items:
        md.append("|" + "|".join(cell(row[k]) for k in ("severity", "code", "location", "message")) + "|")
    report = "\n".join(md)
    reports(args.json_out, args.md_out, data, report)
    print(md[2] if args.json_out or args.md_out else report)
    return int(failed)


def main(argv=None):
    return run_cli(execute, argv)


if __name__ == "__main__":
    sys.exit(main())
