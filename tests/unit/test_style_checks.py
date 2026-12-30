"""Offline regression tests for optional academic style & anti-technical-report checks."""
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "neu-thesis-toolkit"))
import docx_checks as doc
import neu_thesis_check as cli
import style_checks as sc
from toolkit_common import RULES

NS = f'xmlns:w="{doc.W[1:-1]}" xmlns:r="{doc.R[1:-1]}" xmlns:m="{doc.M[1:-1]}"'


def _run(text, size=24, font="宋体", sup=False):
    raised = '<w:vertAlign w:val="superscript"/>' if sup else ""
    return (f'<w:r><w:rPr><w:rFonts w:eastAsia="{font}" w:ascii="Times New Roman"/>'
            f'<w:sz w:val="{size}"/>{raised}</w:rPr><w:t>{escape(text)}</w:t></w:r>')


def _p(text="", size=24, font="宋体", jc="left", extra="", props=""):
    return (f'<w:p><w:pPr><w:jc w:val="{jc}"/><w:ind w:firstLineChars="200"/>'
            f'<w:spacing w:line="440" w:lineRule="exact"/>{props}</w:pPr>'
            + _run(text, size, font) + extra + "</w:p>")


def _tbl(rows):
    edge = '<w:top w:val="single" w:sz="12"/><w:bottom w:val="single" w:sz="12"/>'
    line = '<w:bottom w:val="single" w:sz="6"/>'
    xml_rows = []
    for idx, cols in enumerate(rows):
        cells = []
        for col in cols:
            border = f'<w:tcPr><w:tcBorders>{line}</w:tcBorders></w:tcPr>' if idx == 0 else ""
            cells.append(f'<w:tc>{border}{_p(col, 21)}</w:tc>')
        xml_rows.append("<w:tr>" + "".join(cells) + "</w:tr>")
    return f'<w:tbl><w:tblPr><w:tblBorders>{edge}</w:tblBorders></w:tblPr>{"".join(xml_rows)}</w:tbl>'


def _sec(zone, number):
    return (f'<w:sectPr><w:headerReference r:id="h{zone}"/><w:footerReference r:id="f{zone}"/>'
            f'<w:pgNumType w:fmt="{number}" w:start="1"/></w:sectPr>')


def build_thesis(tmp_path, degree="prof-master", zh_abs=None, en_abs=None, ch1_research=None,
                 ch2_body=None, ch2_summary=None, final_body=None, omit_final=False):
    path = tmp_path / "thesis.docx"
    spec = RULES["degrees"][degree]
    zh_abs = zh_abs if zh_abs is not None else [
        "针对复杂工业过程多工况建模困难的问题，本文围绕特征表示与受约束寻优开展系统研究。" + "方法思路清晰阐述。" * 60
    ]
    en_abs = en_abs if en_abs is not None else [
        "This thesis investigates representation learning and constrained optimization for complex processes. " * 25
    ]
    ch1_research = ch1_research if ch1_research is not None else [
        "针对多工况特征混淆问题，本文设计局部与全局协同建模方法，并在统一框架下验证其适用边界。"
    ]
    ch2_body = ch2_body if ch2_body is not None else [
        _p("2.1 问题定义与方法设计", 32, "黑体"),
        _p("本节从观测约束出发建立预测框架，详细说明模块结构与优化目标。"),
        _p("2.2 实验设计与结果分析", 32, "黑体"),
        _p("2.2.1 主对照结果", 28, "黑体"),
        _p("表 2.1 显示所提方法整体优于对比基线，误差降幅主要来自时序对齐约束。"),
    ]
    ch2_summary = ch2_summary if ch2_summary is not None else [
        _p("2.3 本章小结", 32, "黑体"),
        _p("本章明确了多工况预测中的特征混淆成因，所获认识为下一章决策推理提供了基础。"),
    ]
    final_blocks = []
    if not omit_final:
        final_blocks.append(_p("第3章 总结与展望", 44, "黑体", "center"))
        for item in (final_body if final_body is not None else [
            "本文围绕多工况建模与受约束优化两类核心问题展开研究，形成了面向工程决策的分析框架。",
            "后续工作将补充跨批次实测数据，在在线试运行条件下检验边界预警策略的有效性。",
        ]):
            final_blocks.append(_p(item) if isinstance(item, str) else item)

    blocks = [
        _p(spec["level"] + "学位论文"), _p("申请学位级别 " + spec["level"]),
        _p("学科专业名称 示例专业"), _p(spec["field"] + " 示例类别"), _p("指导教师：匿名"),
        _p("A Dissertation in Example Studies"), _p("Supervisor: Anonymous"),
        _p("独创性声明"), _p("版权授权书"),
        _p("摘 要"), *[_p(x) for x in zh_abs], _p("关键词：示例；方法"),
        _p("Abstract"), *[_p(x) for x in en_abs], _p("Key words: example; method"),
        _p("目 录"), _p("第1章 绪论……1", props='<w:pStyle w:val="TOC1"/>'),
        _p(props=_sec("F", "upperRoman")),
        _p("第1章 绪论", 44, "黑体", "center"),
        _p("1.1 研究背景", 32, "黑体"),
        _p("本文研究背景聚焦具体工程约束与方法瓶颈。", extra=_run("[1]", sup=True)),
        _p("1.2 本文主要研究内容", 32, "黑体"),
        *[_p(x) for x in ch1_research],
        _p("第2章 核心方法研究", 44, "黑体", "center"),
        *ch2_body,
        *ch2_summary,
        *final_blocks,
        _p("参考文献"),
        _p("[1] 示例. 方法[J]. 示例期刊, 2026."),
        _p("致谢"),
        _sec("B", "decimal"),
    ]
    xml = f'<w:document {NS}><w:body>{"".join(blocks)}</w:body></w:document>'
    parts = {
        "hF": _p("摘要", 21, "楷体", "center"),
        "fF": _p("－I－", jc="center"),
        "hB": _p("第1章 绪论", 21, "楷体", "center"),
        "fB": _p("－1－", jc="center"),
    }
    with ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)
        rels = ""
        for name, value in parts.items():
            kind = "hdr" if name.startswith("h") else "ftr"
            z.writestr(f"word/{name}.xml", f'<w:{kind} {NS}>{value}</w:{kind}>')
            rels += f'<Relationship Id="{name}" Target="{name}.xml"/>'
        z.writestr("word/_rels/document.xml.rels", f"<Relationships>{rels}</Relationships>")
    return path


def test_analyze_numbers_dual_metrics_and_whitelist():
    text = "（1）第3章图2.1与表2.2表明，ResNet-50在F1与R²上优于基准，MyModelV2净改善（20）例，p=1.91×10⁻⁶，占比16/60，精度13.36 MPa。"
    m = sc.analyze_numbers(text, extra_whitelist=["MyModelV2"])
    # 净计应保留 20, 1.91×10^-6, 16, 60, 13.36（共 5 项），绝不剥离 p 值或（20）例，同时剔除结构号与白名单模型
    assert m["net_count"] == 5
    assert "20" in m["net_tokens"] and "13.36" in m["net_tokens"]
    assert any("10-6" in t or "10^-6" in t or "1.91" in t for t in m["net_tokens"])
    assert "MyModelV2" in m["removed"] and "ResNet-50" in m["removed"]
    assert sc.PVAL_CI_RE.search(sc.normalize_text(text))
    # 多项式/阶数 p = 3 不应误判为 p 值检验串
    assert not sc.PVAL_CI_RE.search("自回归模型阶数 p = 3")
    for s in ("p ≤ 0.05", "p = .032", "p < .05", "p＝0.6636", "95% CI"):
        assert sc.PVAL_CI_RE.search(sc.normalize_text(s)), s


def test_clean_thesis_passes_style_strict(tmp_path):
    path = build_thesis(tmp_path)
    out = tmp_path / "audit.json"
    rc = cli.main([str(path), "--style-strict", "--json-out", str(out)])
    data = json.loads(out.read_text(encoding="utf-8"))
    style_issues = [x for x in data["issues"] if x["code"].startswith("STYLE_")]
    assert rc == 0 and not style_issues
    assert data["style"]["zh_abstract"]["net_count"] == 0
    assert data["style"]["final_chapter"]["net_count"] == 0
    assert any("2.2.1" in s for s in data["style"]["result_sections"])


def test_abstract_overload_and_doctor_threshold(tmp_path):
    bad_zh = ["本方法在 510 份样本上使误差由 18.4 降至 13.2，由 24.1 降至 16.5（p = 0.0156），通过 86 项单元测试。"]
    bad_en = ["Results improved from 16 to 68 and from 52 to 62 with p = .032 and 45 unit tests passed."]
    path = build_thesis(tmp_path, zh_abs=bad_zh, en_abs=bad_en)
    items = []
    sc.check_style(path, items, strict=True, degree="prof-master")
    abs_hits = [x for x in items if x["code"] == "STYLE_ABSTRACT"]
    assert len(abs_hits) == 2 and all(x["severity"] == "WARN" for x in abs_hits)

    # 博士摘要允许 <= 6 净数且密度 <= 0.35（模拟 1800 字长摘要含 5 个数字）
    doc_zh = ["面向多物理场耦合建模的复杂问题，" + "本文系统阐述模型架构与机理边界条件。" * 100
              + "框架覆盖 4 类边界、3 种工况、2 级尺度、5 组参数与 6 项约束。"]
    doc_en = ["This doctoral dissertation presents 4 boundaries, 3 regimes, 2 scales, 5 modules, and 6 constraints. " + "analysis " * 450]
    dpath = build_thesis(tmp_path, degree="acad-doctor", zh_abs=doc_zh, en_abs=doc_en)
    ditems = []
    sc.check_style(dpath, ditems, strict=True, degree="acad-doctor")
    assert not any(x["code"] == "STYLE_ABSTRACT" for x in ditems)


def test_conclusion_empty_summary_and_chinese_numerals(tmp_path):
    # 1) 终章含中文数词复述成绩 + 缺正文空小结 -> 命中 STYLE_CONCLUSION 与 STYLE_UNPARSED
    path = build_thesis(
        tmp_path,
        ch2_summary=[_p("2.3 本章小结", 32, "黑体")],
        final_body=["实验表明准确率达到百分之九十二，误报由六十例降至零例。"],
    )
    items = []
    sc.check_style(path, items, strict=True)
    codes = {x["code"] for x in items}
    assert {"STYLE_CONCLUSION", "STYLE_UNPARSED"} <= codes

    # 2) 缺失终章在严格模式下必须报 STYLE_UNPARSED（退出码 1）
    path2 = build_thesis(tmp_path, omit_final=True)
    assert cli.main([str(path2), "--style-strict"]) == 1


def test_defensive_parens_and_explain_streak(tmp_path):
    ch2_body = [
        _p("2.1 方法与分析", 32, "黑体"),
        _p("所提方法降低了测试误差。（注：该结论仅限留出验证集，未作多重校正。）"),
        _p("对比结果显示均值改善（该结果仅限离线划分协议，不代表线上表现）。"),
        _p("本文采用均方根误差（单位 MPa）衡量偏差。"),
        _p("需要说明的是，本文仅考察离线样本。"),
        _p("值得注意的是，不同批次存在分布差异。"),
        _p("必须指出的是，模型超参保持一致。"),
    ]
    path = build_thesis(tmp_path, ch2_body=ch2_body)
    items = []
    sc.check_style(path, items, strict=True)
    def_hits = [x for x in items if x["code"] == "STYLE_DEFENSIVE"]
    assert len(def_hits) == 3  # 句号后注 + 括号免责协议 + 连续3段说明开头（单位括号不误报）


def test_table_readout_level3_inheritance_and_caption_guard(tmp_path):
    ch2_body = [
        _p("2.1 实验设计与结果分析", 32, "黑体"),
        _p("2.1.1 参数设置与主表", 28, "黑体"),
        _p("表 2.1 主实验指标对比", 21, jc="center"),
        _p("Table 2.1 Comparison of multiple representative baseline models across unified evaluation protocols and datasets", 21, jc="center"),
        _tbl([
            ["模型", "MAE", "RMSE", "MAPE"],
            ["Baseline", "18.42", "24.15", "11.36%"],
        ]),
        # 结果子节（继承 2.1 结果父分区）逐格顺读相邻表格 3 个小数
        _p("Table 2.1 shows that 指标依次为 18.42、24.15 和 11.36%，各列均高于改进模型。"),
        # 训练超参句含 6 个数字与“分别”但不应误报逐格报数
        _p("实验设置中学习率、批量大小、权重衰减、迭代轮数、随机种子与早停阈值分别设为 0.001、32、0.0001、100、42 和 10。"),
    ]
    path = build_thesis(tmp_path, ch2_body=ch2_body)
    items = []
    sc.check_style(path, items, strict=True)
    readout = [x for x in items if x["code"] == "STYLE_TABLE_READOUT"]
    assert len(readout) == 1 and readout[0]["severity"] == "WARN"


def test_repeat_across_zones_and_baseline_list_and_cli_whitelist(tmp_path):
    ch1_res = ["本文拟对比随机搜索、贝叶斯优化、NSGA-II 与 XGBoost 四类方法以验证策略优劣。"]
    ch2_body = [
        _p("2.1 实验结果分析", 32, "黑体"),
        _p("在测试集上误差分别为 13.36、14.73 与 2.16%。"),
    ]
    ch2_sum = [
        _p("2.2 本章小结", 32, "黑体"),
        _p("本章结果达到 13.36、14.73 与 2.16%，为后续章节奠定基础。"),
    ]
    zh_abs = ["针对多工况建模问题，提出 CustomNet9 框架开展研究。" + "阐述研究内容与思路。" * 60]
    path = build_thesis(tmp_path, zh_abs=zh_abs, ch1_research=ch1_res, ch2_body=ch2_body, ch2_summary=ch2_sum)
    items = []
    sc.check_style(path, items, strict=True)
    rep = [x for x in items if x["code"] == "STYLE_REPEAT_OR_LIST"]
    assert len(rep) == 2

    # 未加白名单时 CustomNet9 计 1（<=3 不触发摘要告警）；模拟 4 个自定义型号验证 --style-whitelist
    zh_abs4 = ["本文提出 CustomNet9、GeoFlow7、MetaFuse4 与 ScaleAttn8 四类协同机制。" + "阐述方法思路。" * 60]
    path4 = build_thesis(tmp_path, zh_abs=zh_abs4)
    assert cli.main([str(path4), "--style-strict"]) == 1
    assert cli.main([str(path4), "--style-strict", "--style-whitelist", "CustomNet9,GeoFlow7,MetaFuse4,ScaleAttn8"]) == 0
