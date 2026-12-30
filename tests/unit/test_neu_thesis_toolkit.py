"""Offline Word, graphics and pagination regression tests."""
import json
import os
from pathlib import Path
import struct
import sys
from xml.sax.saxutils import escape
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "neu-thesis-toolkit"))
import docx_checks as doc
import figure_checks as fig
import neu_thesis_check as cli
import pdf_checks as pdf
from toolkit_common import RULES, check_outputs

NS = f'xmlns:w="{doc.W[1:-1]}" xmlns:r="{doc.R[1:-1]}" xmlns:m="{doc.M[1:-1]}"'


def run(text, size=24, font="宋体", sup=False):
    raised = '<w:vertAlign w:val="superscript"/>' if sup else ""
    return (f'<w:r><w:rPr><w:rFonts w:eastAsia="{font}" w:ascii="Times New Roman"/>'
            f'<w:sz w:val="{size}"/>{raised}</w:rPr><w:t>{escape(text)}</w:t></w:r>')


def p(text="", size=24, font="宋体", jc="left", extra="", props=""):
    return (f'<w:p><w:pPr><w:jc w:val="{jc}"/><w:ind w:firstLineChars="200"/>'
            f'<w:spacing w:line="440" w:lineRule="exact"/>{props}</w:pPr>'
            + run(text, size, font) + extra + "</w:p>")


def section(zone, number, extra=""):
    return (f'<w:sectPr><w:headerReference r:id="h{zone}"/><w:footerReference r:id="f{zone}"/>'
            f'<w:pgNumType w:fmt="{number}" w:start="1"/>{extra}</w:sectPr>')


def document(tmp_path, degree="prof-master", extra="", replace=(), header="第1章 绪论",
             footer="－1－", media=None, layout="", styles="", prefix="", front=""):
    path = tmp_path / "sample.docx"
    spec = RULES["degrees"][degree]
    blocks = [
        p(spec["level"]+"学位论文"), p("申请学位级别 "+spec["level"]),
        p("学科专业名称 示例专业"), p(spec["field"]+" 示例类别"), p("指导教师：匿名"),
        p("A Dissertation in Example Studies"), p("Supervisor: Anonymous"),
        p("独创性声明"), p("版权授权书"), p("摘 要"), p("示例"*500),
        p("关键词：示例；方法"), p("Abstract"), p("example "*400),
        p("Key words: example; method"), p("目 录"), p("第1章 绪论……1"),
        p("插图和附表清单"), p("主要符号表"), p("缩略词表"), p("术语表"), front,
        p(props=section("F", "upperRoman")), p("第1章 绪论", 44, "黑体", "center"),
        p("1.1 研究目标", 32, "黑体"), p("1.1.1 研究方法", 28, "黑体"),
        p("1.1.1.1 示例", 24, "黑体"), prefix,
        p("本文讨论方法", extra=run("[1]", sup=True)), extra, p("参考文献"),
        p("[1] 示例. 方法[J]. 示例期刊, 2026."), p("致谢"), p("个人简历"),
        section("B", "decimal", layout)]
    xml = f'<w:document {NS}><w:body>{"".join(blocks)}</w:body></w:document>'
    for old, new in replace:
        xml = xml.replace(old, new)
    parts = {"hF": p("摘要", 21, "楷体", "center"), "fF": p("－I－", jc="center"),
             "hB": p(header, 21, "楷体", "center"), "fB": p(footer, jc="center")}
    with ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)
        rels = ""
        for name, value in parts.items():
            kind = "hdr" if name.startswith("h") else "ftr"
            z.writestr(f"word/{name}.xml", f'<w:{kind} {NS}>{value}</w:{kind}>')
            rels += f'<Relationship Id="{name}" Target="{name}.xml"/>'
        for name, data in (media or {}).items():
            z.writestr(f"word/media/{name}", data)
            rels += f'<Relationship Id="{name}" Target="media/{name}"/>'
        z.writestr("word/_rels/document.xml.rels", f"<Relationships>{rels}</Relationships>")
        if styles:
            z.writestr("word/styles.xml", f'<w:styles {NS}>{styles}</w:styles>')
    return path


def inspect(path, **kwargs):
    issues = []
    doc.check_docx(path, issues, **{"degree": "prof-master", **kwargs})
    return {x["code"] for x in issues}


@pytest.mark.parametrize("degree,alias", [
    ("prof-master", "professional"), ("acad-master", "academic"),
    ("acad-doctor", "doctor"), ("prof-doctor", "prof-doctor")])
def test_clean_degrees(tmp_path, degree, alias):
    path = document(tmp_path, degree)
    before = path.read_bytes()
    out = tmp_path / "audit.json"
    md = tmp_path / "audit.md"
    assert cli.main([str(path), "--degree", alias, "--strict", "--json-out", str(out),
                     "--md-out", str(md)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert not data["issues"] and data["degree"] == degree
    assert "ERROR 0" in md.read_text(encoding="utf-8")
    assert before == path.read_bytes()


def test_degree_fields_and_structure(tmp_path):
    path = document(tmp_path, replace=[("A Dissertation in", "Example"), ("申请学位级别", ""),
                                       ("版权授权书", ""), ("独创性声明", ""), ("致谢", "")])
    assert {"COVER", "DEGREE", "TITLE_CN", "TITLE_EN", "STRUCTURE", "AUTHORIZATION",
            "DECLARATION"} <= inspect(path, degree="acad-doctor")
    path = document(tmp_path, replace=[("A Dissertation in", "A Thesis in"),
                                       ("摘 要", "目录"), ("目 录", "摘 要")])
    assert "STRUCTURE" in inspect(path) and "TITLE_EN" not in inspect(path)


def test_abstract_degree_limits(tmp_path):
    path = document(tmp_path, replace=[("示例"*500, "示例"*300), ("example "*400, "example "*250)])
    assert "ABSTRACT" not in inspect(path)
    assert "ABSTRACT" in inspect(path, degree="prof-doctor")
    path = document(tmp_path, replace=[("关键词：示例；", "关键词:示例;"), ("Key words:", "Keywords:")])
    assert {"KEY_CN", "KEY_EN"} <= inspect(path)


@pytest.mark.parametrize("token", ["错误!", "错误！", "【", "TODO", "TBD", "待填写", "[@", "$$", "\ufffd"])
def test_placeholder(token):
    issues = []
    doc.writing(issues, token, "段", False, False)
    assert issues[0]["code"] == "PLACEHOLDER" and issues[0]["severity"] == "ERROR"


@pytest.mark.parametrize("value", ["首次提出", "填补空白", "毋庸置疑", "不言而喻"])
def test_tone(value):
    items = []
    doc.writing(items, value, "段", True, False)
    assert items[0]["code"] == "TONE"


@pytest.mark.parametrize("value", ["随着技术的飞速发展", "值得注意的是", "总而言之", "综上所述，毫无疑问",
                                   "具有重要的理论意义和广阔的应用前景", "不难看出", "赋能", "全方位打造"])
def test_ai(value):
    issues = []
    doc.writing(issues, value, "段", True, False)
    assert [(x["severity"], x["code"]) for x in issues] == [("INFO", "AI_STYLE")]


@pytest.mark.parametrize("value", ["运行 sample.py", "读取 ./sample/data", "sample_value", "x_train"])
def test_code(value):
    items = []
    doc.writing(items, value, "段", True, False)
    assert items[0]["code"] == "CODE"
    doc.writing(items, "变量 T_1 与 L_max 以及 x_i", "段", True, False)
    assert len(items) == 1


def test_strict_and_blind(tmp_path):
    path = document(tmp_path, extra=p("值得注意的是"))
    assert cli.main(["--docx", str(path), "--strict"]) == 0
    assert cli.main([str(path), "--strict-ai"]) == 1
    path = document(tmp_path, extra=p("我们讨论方法。"))
    assert cli.main([str(path)]) == 0
    assert cli.main([str(path), "--strict"]) == 1
    assert "FIRST_PERSON" in inspect(path)
    path = document(tmp_path, front=p("学号：000000"))
    assert {"BLIND", "BLIND_END"} <= inspect(path, blind=True)
    assert "BLIND" not in inspect(path)
    assert cli.main([str(path), "--blind-review"]) == 1


def test_headers_and_page_setup(tmp_path):
    path = document(tmp_path, header="东北大学硕士学位论文 第1章 绪论")
    assert "HEADER" in inspect(path)
    assert "HEADER" not in inspect(path, header_style="template")
    path = document(tmp_path, footer="-1-", layout='<w:pgSz w:w="9000"/><w:pgMar w:left="50"/>',
                    replace=[('w:start="1"', 'w:start="3"'), ("upperRoman", "decimal")])
    assert {"PAGE_SIZE", "PAGE_MARGIN", "FOOTER_STYLE", "PAGE_NUMBER"} <= inspect(path)
    assert "FOOTER" in inspect(document(tmp_path, footer="－1"))


def test_headings_body_and_styles(tmp_path):
    path = document(tmp_path, extra=p("1.3. 标题", 16, "宋体", "center") + p("示例 ABC", 18),
                    replace=[('w:firstLineChars="200"', 'w:firstLineChars="0"'),
                             ('w:line="440"', 'w:line="400"')])
    assert {"HEADING", "HEADING_NUMBER", "BODY_FONT"} <= inspect(path)
    styles = ('<w:style w:styleId="Normal"><w:basedOn w:val="base"/></w:style>'
              '<w:style w:styleId="base"><w:rPr><w:sz w:val="24"/><w:rFonts w:eastAsia="宋体"/>'
              '</w:rPr><w:pPr><w:ind w:firstLine="480"/><w:spacing w:lineRule="auto" w:line="360"/>'
              '</w:pPr></w:style>')
    assert not inspect(document(tmp_path, extra='<w:p><w:r><w:t>示例</w:t></w:r></w:p>', styles=styles))


def table(bad=False):
    edge = '<w:top w:val="single" w:sz="12"/><w:bottom w:val="single" w:sz="12"/>'
    line = '<w:bottom w:val="single" w:sz="6"/>'
    if bad:
        edge = '<w:insideH w:val="single" w:sz="6"/><w:left w:val="single" w:sz="8"/>'
        line = ""
    return ('<w:tbl><w:tblPr><w:tblBorders>'+edge+'</w:tblBorders></w:tblPr><w:tr><w:tc>'
            '<w:tcPr><w:tcBorders>'+line+'</w:tcBorders></w:tcPr>'+p("栏目", 21)+'</w:tc></w:tr>'
            '<w:tr><w:tc>'+p("示例", 21, extra=run("[1]", 24 if bad else 21, sup=not bad))+
            '</w:tc></w:tr></w:tbl>')


def drawing(name, width=100):
    return p(extra=f'<w:drawing><w:extent cx="{36000*width}"/><w:blip r:embed="{name}"/></w:drawing>')


def caption(text):
    return p(text, 21, jc="center")


def equation(number):
    return p(extra="<m:oMathPara><m:oMath><m:r><m:t>x</m:t></m:r></m:oMath></m:oMathPara>"+run(number))


def test_caption_table_equation_appendix(tmp_path):
    extra = (caption("表1.1 示例")+caption("Table 1.1 Example")+table()+
             caption("续表 1.1")+caption("Table 1.1 (continued)")+table()+equation("(1.1)")+
             p("附录 A")+drawing("x")+caption("图A.1 示例")+caption("Fig. A.1 Example")+
             caption("表A.1 示例")+caption("Table A.1 Example")+table()+equation("式(A.1)"))
    assert not inspect(document(tmp_path, extra=extra))
    bad = (p("表1-3 示例")+table(True)+equation("(1.2)")+equation("（1.2）"))
    assert {"TABLE_LINE", "TABLE_FONT", "SUPERSCRIPT", "CAPTION_PAIR", "CAPTION_FORMAT",
            "CAPTION_POSITION", "CAPTION_NUMBER", "EQUATION_NUMBER", "EQUATION_BRACKET"} <= inspect(
                document(tmp_path, extra=bad))


def test_refs(tmp_path):
    before = p(extra=run("[")+run("3-4", sup=True)+run("]"))
    path = document(tmp_path, prefix=before, replace=[("[1] 示例.", "[2] 示例。")])
    assert {"REF_NUMBER", "REF_STYLE", "REF_MISSING", "REF_UNUSED", "SUPERSCRIPT", "CITE_ORDER"} <= inspect(path)
    path = document(tmp_path, replace=[("示例. 方法[J]. 示例期刊, 2026.", "示例。方法[J]。示例期刊，2026。")])
    assert "REF_STYLE" in inspect(path)
    assert "REF_STYLE" not in inspect(path, ref_style="neu-sample")


def png(width):
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", width, 100)


@pytest.mark.parametrize("unit", ["96px", "1in", "25.4mm", "2.54cm", "72pt", "6pc", "101.6q"])
def test_svg_transform(unit):
    svg = (f'<svg width="{unit}" viewBox="0 0 192 96"><g transform="scale(2)">'
           '<text font-size="8pt" transform="matrix(1 0 0 1 30 50)">x'
           '<tspan style="font-size: 50%">y</tspan></text></g></svg>')
    sizes, width = fig.svg_fonts(svg)
    assert width == pytest.approx(25.4)
    assert sizes == pytest.approx([8, 4])
    assert fig.svg_fonts(svg, 50.8)[0] == pytest.approx([16, 8])


@pytest.mark.parametrize("px,code", [(149, "PNG_LOW"), (150, "PNG_DPI"), (199, "PNG_DPI"), (200, None)])
def test_dpi(px, code):
    items = []
    fig.check_image(items, "sample.png", png(px), 25.4)
    assert ([x["code"] for x in items] or [None]) == [code]


def test_images(tmp_path):
    svg = b'<svg width="100mm"><text font-size="10pt">x</text></svg>'
    path = document(tmp_path, extra=drawing("a.svg", 161)+drawing("b.png"),
                    media={"a.svg": svg, "b.png": png(100)})
    assert {"FIG_WIDTH", "PNG_LOW", "SVG_SIZE"} <= inspect(path)
    (tmp_path / "sample.svg").write_text("<svg><path/></svg>")
    (tmp_path / "a.svg").write_bytes(svg)
    items = []
    fig.check_directory(items, tmp_path, {"a.svg": {161}})
    assert {x["code"] for x in items} == {"SVG_OUTLINE", "SVG_SIZE"}
    with pytest.raises(ValueError):
        fig.check_image([], "a.png", b"bad")
    with pytest.raises(ValueError):
        fig.svg_fonts("<svg width='0'/>")


@pytest.mark.parametrize("line", ["1.47 MPa。", "1.47 MPa", "1.2 示例。", "1.2 示例……3", "2 示例，"])
def test_exclude_false_headings(line):
    assert not pdf.is_heading(line)


def test_pdf_layout():
    items = []
    pdf.inspect_pages(items, ["封面", "摘要\n示例\n－Ⅰ－", "目录\n第1章 绪论……1\n－II－",
                              "第1章 绪论\n1.1 示例  23\n1.47 MPa。\n－1－", "1.1 示例\n正文\n－2－"])
    assert [x["code"] for x in items] == ["PDF_ABSTRACT"]
    items = []
    pdf.inspect_pages(items, ["目录\n第1章 绪论......3\n-I-", "第1章 绪论\n1.1 示例\n-1-",
                              "图1.1 示例\n表1.1 示例\n-3-", "缺失页码"])
    assert {"PDF_NUM", "PDF_TOC", "PDF_BREAK"} <= {x["code"] for x in items}
    assert sum(x["code"] == "PDF_BREAK" for x in items) == 3
    items = []
    pdf.inspect_pages(items, ["说明\n1.2 示例  99\n-I-", "第1章 绪论\n正文\n-1-"])
    assert not items


def test_pdf_mock(tmp_path, monkeypatch):
    path = document(tmp_path)
    source = tmp_path/"sample.pdf"
    source.write_bytes(b"%PDF")
    monkeypatch.setattr(pdf.shutil, "which", lambda x: x)
    calls = []

    def command(args):
        calls.append(args)
        if "--convert-to" in args:
            Path(args[-1]).with_suffix(".pdf").write_bytes(b"%PDF")
        return "目录\n-I-\f第1章 绪论\n正文\n-1-\f"
    monkeypatch.setattr(pdf, "command", command)
    assert cli.main([str(path), "--pdf", str(source)]) == 0
    assert cli.main([str(path), "--render-pdf"]) == 0
    assert any("--headless" in c for c in calls)
    assert not Path(next(c for c in calls if "--headless" in c)[-1]).exists()
    monkeypatch.setattr(pdf.shutil, "which", lambda x: None)
    monkeypatch.setattr(pdf.sys, "platform", "win32")
    monkeypatch.setattr(pdf, "command", lambda args: calls.append(args) or "folder")
    monkeypatch.setattr(pdf, "extract_pages", lambda path: ["x"])
    assert pdf.render_pages(path) == ["x"]
    assert calls[-1][:3] == ["wsl", "-e", "soffice"]


def test_errors_safe(tmp_path):
    path = document(tmp_path)
    before = path.read_bytes()
    assert cli.main([str(path), "--json-out", str(path)]) == 2
    assert cli.main([str(path), "--figures-dir", str(tmp_path/"missing")]) == 2
    report = tmp_path/"x.md"
    assert cli.main([str(path), "--md-out", str(report), "--json-out", str(report)]) == 2
    assert not report.exists()
    os.link(path, report)
    with pytest.raises(ValueError):
        check_outputs([report], [path])
    assert before == path.read_bytes()
    with pytest.raises(SystemExit) as exc:
        cli.main([str(path), "--degree", "unknown"])
    assert exc.value.code == 2
    invalid = tmp_path / "invalid.docx"
    invalid.write_bytes(b"bad")
    assert cli.main([str(invalid)]) == 2
    with ZipFile(invalid, "w") as z:
        z.writestr("word/document.xml", "<")
    assert cli.main([str(invalid)]) == 2


@pytest.mark.parametrize("field", ["指导教师：", "作者：匿名", "学号：XXXX", "Supervisor: Anonymous", "作者简介"])
def test_anonymous_fields(field):
    items = []
    doc.writing(items, field, "示例", False, True)
    assert not any(row["code"] == "BLIND" for row in items)


def test_header_comparison_and_legacy_doctor(tmp_path):
    path = document(tmp_path, header="第2章 示例")
    assert "HEADER_TITLE" in inspect(path)
    path = document(tmp_path, degree="acad-doctor", header="东北大学博士学位论文 第1章 绪论")
    assert "HEADER" in inspect(path, degree="acad-doctor")
    assert not inspect(path, degree="acad-doctor", header_style="template")


def test_initial_roman_number(tmp_path):
    path = document(tmp_path, replace=[('w:fmt="upperRoman" w:start="1"', 'w:fmt="upperRoman" w:start="2"')])
    assert "PAGE_NUMBER" in inspect(path)


def test_empty_degree_and_cached_toc(tmp_path):
    path = document(tmp_path, replace=[("专业学位类别 示例类别", "专业学位类别：")],
                    front=p("第3章 其他章节", props='<w:pStyle w:val="TOC1"/>'))
    assert inspect(path) == {"DEGREE"}


def test_damaged_media(tmp_path):
    path = document(tmp_path, extra=drawing("a.svg"), media={"a.svg": b"<svg"})
    assert cli.main([str(path)]) == 2
    with pytest.raises(ValueError):
        fig.svg_fonts('<svg viewBox="0 0 0 1"/>')
    with pytest.raises(ValueError):
        fig.transform("scale()")


def test_parser_mutual_exclusion(tmp_path):
    with pytest.raises(SystemExit) as exc:
        cli.main(["sample.docx", "--pdf", "sample.pdf", "--render-pdf"])
    assert exc.value.code == 2


def test_no_local_renderer(monkeypatch, tmp_path):
    path = document(tmp_path)
    monkeypatch.setattr(pdf.sys, "platform", "linux")
    monkeypatch.setattr(pdf.shutil, "which", lambda _: None)
    assert cli.main([str(path), "--render-pdf"]) == 2


def test_no_text_pdf(monkeypatch, tmp_path):
    path = document(tmp_path)
    source = tmp_path / "empty.pdf"
    source.write_bytes(b"%PDF")
    monkeypatch.setattr(pdf, "command", lambda _: "\f")
    assert cli.main([str(path), "--pdf", str(source)]) == 2


def test_neu_sample_period_ending_and_figure_caption_width_matching(tmp_path):
    # 2026 官方样张中文参考文献句末为半角 '.'，出版项用全角冒号和逗号
    path = document(
        tmp_path,
        replace=[("[1] 示例. 方法[J]. 示例期刊, 2026.", "[1] 张某. 示例书名[M]. 沈阳：示例出版社，2026，1-10.")],
        extra=drawing("image1.png", 150) + caption("图1.1 示例框图") + caption("Fig. 1.1 Example diagram"),
        media={"image1.png": png(1200)},
    )
    assert "REF_STYLE" not in inspect(path, ref_style="neu-sample")
    # 外部可编辑 SVG 以“图1.1 ...”命名，应按 Word 中 image1.png 的 150 mm 宽度缩放校验字号
    fig_dir = tmp_path / "editable_figs"
    fig_dir.mkdir()
    # viewBox 宽 150px，font-size 12px 在 150mm 排版宽下为 12 * (150*72/25.4) / 150 = 34.0 pt (>10.5 pt)
    (fig_dir / "图1.1 示例框图.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 60"><text font-size="12">示例</text></svg>',
        encoding="utf-8",
    )
    out = tmp_path / "audit.json"
    assert cli.main([str(path), "--ref-style", "neu-sample", "--figures-dir", str(fig_dir),
                     "--json-out", str(out), "--strict"]) == 1
    data = json.loads(out.read_text(encoding="utf-8"))
    assert any(x["code"] == "SVG_SIZE" and "图1.1" in x["location"] for x in data["issues"])


def test_prose_caption_guard_wrapped_toc_and_omml_render_warning(tmp_path, monkeypatch):
    # 1) 英文/中文散文句（如 Fig. 1.1 shows ... / 表1.1 汇总...。）不应误判为题注
    prose = (p("Fig. 1.1 shows the overall pipeline clearly.")
             + p("Table 1.1 summarizes the evaluation protocol.")
             + p("表1.1 汇总了各基线模型的对比结果。"))
    path = document(tmp_path, extra=prose + equation("(1.1)"))
    codes = inspect(path)
    assert not ({"CAPTION_FORMAT", "CAPTION_PAIR", "CAPTION_NUMBER"} & codes)

    # 2) PDF 目录支持折行条目与无引导点全宽章行
    items = []
    pdf.inspect_pages(items, [
        "目录\n第1章 绪论 1\n1.1 面向复杂工况的\n多目标预测方法……2\n－I－",
        "第1章 绪论\n正文\n－1－",
        "1.1 面向复杂工况的多目标预测方法\n正文\n－2－",
    ])
    assert not any(x["code"] == "PDF_TOC" for x in items)

    # 3) --render-pdf 渲染含 OMML 公式的 DOCX 时提示 PDF_FORMULA_CHECK
    monkeypatch.setattr(pdf.shutil, "which", lambda x: x)
    def fake_cmd(args):
        if "--convert-to" in args:
            Path(args[-1]).with_suffix(".pdf").write_bytes(b"%PDF")
        return "目录\n－I－\f第1章 绪论\n正文\n－1－\f"
    monkeypatch.setattr(pdf, "command", fake_cmd)
    out = tmp_path / "render_audit.json"
    assert cli.main([str(path), "--render-pdf", "--json-out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert any(x["code"] == "PDF_FORMULA_CHECK" and x["severity"] == "INFO" for x in data["issues"])
