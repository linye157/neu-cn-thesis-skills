"""No campus requests, PDF binaries, private data or external applications required."""
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, quote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "neu-thesis-toolkit"))
import exemplar_screener as screen
import neu_portal_search as portal
import pdf_checks as pdf
import skill_scaffold as scaffold

HOME = '<input value="example" type="hidden" name="csrf_token">'
LIST = """<tr><td><a href="javascript:docinfo('a','b')">某研究方法</a></td>
<td>2026 年</td><td>硕士</td></tr>"""
DETAIL = """<table><tr><td>院系：</td><td>示例学院</td></tr>
<tr><td>专业</td><td>示例专业</td></tr><tr><td>学科名称：</td><td>示例学科</td></tr>
<tr><td>学生类型：</td><td>专业硕士</td></tr><tr><td>导师：</td><td>示例导师</td></tr>
<tr><td>学位授予日期：</td><td>2026-06</td></tr>
<tr><td>关键词：</td><td>示例；方法</td></tr><tr><td>摘要：</td><td>方法概述</td></tr>
<tr><td>全文：</td><td><a href="openfile?id=1&amp;lwsing=temporary">全文</a></td></tr></table>"""


@pytest.fixture
def network(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    calls, replies, pauses, handlers = [], [], [], []

    class Client:
        def open(self, req, timeout):
            calls.append(req)
            raw = replies.pop(0)
            if isinstance(raw, Exception):
                raise raw
            body = BytesIO(raw if isinstance(raw, bytes) else raw.encode())
            body.headers = {}
            return body

    def opener(*args):
        handlers.extend(args)
        return Client()

    monkeypatch.setattr(portal.request, "build_opener", opener)
    monkeypatch.setattr(portal.time, "sleep", pauses.append)
    return replies, calls, pauses, handlers


def test_portal(network):
    replies, calls, pauses, handlers = network
    replies.extend([HOME, "", LIST, LIST, HOME, "", LIST, "", DETAIL])
    assert portal.main(["--query", "方法", "--query", "示例", "--fetch-details",
                        "--min-year", "2025", "--degree", "master", "--college", "示例"]) == 0
    assert handlers[0].proxies == {}
    assert len(calls) == 9 and pauses == [1.2]*8
    assert calls[1].full_url.endswith("simpsearch.action")
    assert parse_qs(calls[1].data.decode()) == {"csrf_token": ["example"], "keyword": ["方法"]}
    assert calls[2].full_url.endswith("resultlist.jsp")
    assert calls[3].full_url.endswith("pagedown.action?pagenum=20&pager.offset=20")
    assert calls[-1].full_url.endswith("docinfo.action")
    assert parse_qs(calls[-1].data.decode()) == {"id1": ["a"], "id2": ["b"]}
    raw = Path("candidates.json").read_text(encoding="utf-8")
    assert "示例导师" not in raw and "lwsing" not in raw
    row, = json.loads(raw)["candidates"]
    assert (row["discipline"], row["college"], row["major"], row["keywords"], row["abstract"],
            row["year"], row["has_pdf"]) == ("示例学科", "示例学院", "示例专业", "示例；方法", "方法概述", 2026, True)
    assert Path("candidates.md").is_file() and not list(Path.cwd().glob("*.pdf"))
    assert portal.details(DETAIL, False)[0]["advisor"] == "示例导师"


@pytest.mark.parametrize("award,level", [("doctor", "博士"), ("master", "硕士")])
def test_award(network, award, level):
    replies, calls, pauses, _ = network
    replies.extend([HOME, "", LIST])
    assert portal.main(["--award", award, "--pages", "1", "--delay", ".5"]) == 0
    assert "sfield=awardname" in calls[1].full_url
    assert quote(quote("校优秀"+level+"学位论文")) in calls[1].full_url
    assert pauses == [.5, .5]


@pytest.mark.parametrize("args", [["--delay", "0.49"], ["--delay", "nan"], ["--max-download", "31"],
                                  ["--max-download", "0"], ["--pages", "-1"]])
def test_invalid_limits(args, network):
    with pytest.raises(SystemExit) as err:
        portal.main(["--query", "示例", *args])
    assert err.value.code == 2 and not network[1]


@pytest.mark.parametrize("args", [["--degree", "doctor"], ["--min-year", "2027"], ["--college", "其他"]])
def test_filters(args, network):
    network[0].extend([HOME, "", LIST, DETAIL])
    assert portal.main(["--query", "示例", "--pages", "1", *args]) == 0
    assert json.loads(Path("candidates.json").read_text(encoding="utf-8"))["candidates"] == []


def test_connectivity_and_restrictions(network, monkeypatch):
    replies, calls, _, handlers = network
    monkeypatch.setattr(portal.request, "getproxies", lambda: {"http": "example.invalid"})
    replies.extend([HOME, "请先登录", "请输入验证码", "无表单", OSError("无法连接")])
    assert portal.main(["--check-connectivity", "--use-system-proxy"]) == 0
    assert handlers[0].proxies == {"http": "example.invalid"}
    for _ in range(4):
        assert portal.main(["--check-connectivity"]) == 2
    assert len(calls) == 5
    client = portal.Portal(portal.BASE, 1, False)
    with pytest.raises(ValueError):
        client.get("https://example.invalid/openfile?lwsing=invalid")
    with pytest.raises(ValueError):
        portal.Redirect(client).redirect_request(None, None, 302, "", {}, "https://example.invalid/")


def test_limited_download(network):
    replies, calls, _, _ = network
    replies.extend([HOME, "", LIST + LIST.replace("'a'", "'c'"), DETAIL, b"%PDF-1.7", DETAIL])
    assert portal.main(["--query", "示例", "--pages", "1", "--download-dir", "pdf",
                        "--max-download", "1"]) == 0
    files = list(Path("pdf").glob("*.pdf"))
    assert len(files) == 1 and files[0].read_bytes() == b"%PDF-1.7"
    assert sum("openfile" in r.full_url for r in calls) == 1
    assert "lwsing" not in Path("candidates.json").read_text(encoding="utf-8")
    replies.extend([HOME, DETAIL, b"%PDF-new"])
    assert portal.main(["--from-json", "candidates.json", "--download-dir", "pdf"]) == 2
    assert files[0].read_bytes() == b"%PDF-1.7"


@pytest.mark.parametrize("raw", [b"login", b"<html>denied</html>", b"%PDF<html>error</html>"])
def test_fake_download(network, raw):
    network[0].extend([HOME, "", LIST, DETAIL, raw])
    assert portal.main(["--query", "示例", "--pages", "1", "--download-dir", "pdf"]) == 2
    assert not list(Path("pdf").glob("*.pdf"))


def test_json_conflict(network):
    path = Path("input.json")
    path.write_text("[]")
    assert portal.main(["--from-json", str(path), "--json-out", str(path)]) == 2
    assert path.read_text() == "[]" and not network[1]


def pages(doctor=False):
    cover = "博士学位论文" if doctor else "专业学位硕士学位论文"
    return [cover, "摘要\n"+"示例"*(600 if doctor else 350)+"\n关键词：方法；示例",
            "Abstract\nKey words: example; method", "目录\n第1章 绪论……1\n第2章 理论基础……4\n"
            "第3章 研究方法……10\n第4章 系统设计与实现……18\n第5章 结论……38",
            "消融实验\n图1.1 示例\nFig. 1.1 Example\n表2.1 示例\nTable 2.1 Example\nx = y (1.1)",
            *(["第3章 研究方法\n正文"]*(120 if doctor else 70)), "参考文献\n[120] 示例."]


@pytest.mark.parametrize("doctor", [True, False])
def test_metrics(doctor):
    row = screen.score(screen.metrics(pages(doctor)))
    assert row["score"] == 100 and row["tier"] == screen.TIERS[0]
    assert row["degree"] == ("博士" if doctor else "专硕")
    assert row["chapter_count"] == 5 and row["system"] and row["ablation"]
    assert row["figures"] == row["figures_en"] == row["equations"] == row["tables"] == 1
    assert row["table_pair_rate"] == row["figure_pair_rate"] == 1
    assert row["max_reference"] == 120 and row["header_style"] == "仅章号章题"
    assert row["abstract_chars"] == (1200 if doctor else 700)


@pytest.mark.parametrize("change", ["错误!未定义书签", "Error! Bookmark not defined",
                                    "Error! Reference source not found"])
def test_bookmarks(change):
    row = screen.score(screen.metrics(pages()+[change]))
    assert row["tier"] == screen.TIERS[2] and row["bookmark_error"]
    assert row["score"] == 85 and row["red_flags"]


@pytest.mark.parametrize("bad", [{"abstract_chars": 0}, {"abstract_chars": 1401}, {"pages": 39},
                                 {"max_reference": 0}, {"figure_pair_rate": .69}, {"table_pair_rate": 0},
                                 {"chapter_count": 1}, {"keywords_ok": False, "keyword_mixed": True}])
def test_red_lines(bad):
    row = screen.score({**screen.metrics(pages()), **bad})
    assert row["tier"] == screen.TIERS[2] and row["red_flags"] and row["deductions"]


def test_middle_and_pair_ids():
    data = pages()
    data[4] = data[4].replace("Fig. 1.1", "Fig. 1.2")
    assert screen.metrics(data)["figure_pair_rate"] == 0
    row = screen.score({**screen.metrics(data), "figure_pair_rate": .7, "max_reference": 10, "pages": 50})
    assert row["tier"] == screen.TIERS[1] and not row["red_flags"]
    assert screen.detect_degree("硕士学位论文学科门类") == "学硕"


def args(out):
    return ["--skill-name", "neu-example", "--topic", "某研究方法", "--discipline", "示例学院",
            "--keywords", "方法", "示例", "--degree", "professional", "--out-dir", str(out)]


def test_pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = Path("input")
    source.mkdir()
    for name in ("one.pdf", "two.pdf", "three.pdf"):
        (source/name).write_bytes(b"%PDF")
    monkeypatch.setattr(screen.shutil, "which", lambda name: name)

    def extract(cmd):
        assert cmd[0] == "pdftotext"
        if "three.pdf" in cmd[-2]:
            return ""
        return "\f".join(pages()+["错误!未定义书签" if "two.pdf" in cmd[-2] else ""]) + "\f"

    monkeypatch.setattr(pdf, "command", extract)
    monkeypatch.setattr(screen, "command", lambda cmd: "Pages: 80")
    assert screen.main(["--pdf-dir", "input", "--copy-to", "curated"]) == 0
    assert Path("curated/INDEX.md").is_file()
    assert all((Path("curated")/tier).is_dir() for tier in screen.TIERS)
    assert (Path("curated")/screen.TIERS[0]/"one.pdf").read_bytes() == b"%PDF"
    report = Path("screening_report.json")
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["results"][0]["pages"] == 80 and data["results"][0]["size_bytes"] == 4
    assert len(list(source.glob("*.pdf"))) == 3
    assert len(list(Path("curated").rglob("*.pdf"))) == 3
    assert "无可提取文本" in Path("screening_report.md").read_text(encoding="utf-8")
    assert screen.main(["--pdf-dir", "input", "--copy-to", "curated"]) == 2
    data["results"][0]["chapters"].append("示例长段"*100)
    report.write_text(json.dumps(data))
    assert scaffold.main(args("out")+["--screening-json", str(report)]) == 0
    root = Path("out/neu-example")
    skill = (root/"SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: neu-example\n") and "prof-master" in skill
    assert "neu-thesis-polish" in skill and "neu-thesis-format-check" in skill
    assert len(list(root.rglob("*.md"))) == 4
    profile = (root/"references/exemplar-profile.md").read_text(encoding="utf-8")
    assert all(s in profile for s in ("80–80", "5–5", "系统设计与实现", "目录断链", "仅章号章题"))
    assert "示例长段" not in profile


@pytest.mark.parametrize("slug", ["../x", "bad/path", "Bad", "a--b", "a.b", "con", "a"*65])
def test_slug(tmp_path, slug):
    argv = args(tmp_path)
    argv[1] = slug
    with pytest.raises(SystemExit) as exc:
        scaffold.main(argv)
    assert exc.value.code == 2 and not list(tmp_path.iterdir())


def test_force_and_invalid(tmp_path):
    assert scaffold.main(args(tmp_path)) == 0
    root = tmp_path/"neu-example"
    keep = root/"notes.md"
    keep.write_text("keep")
    skill = root/"SKILL.md"
    skill.write_text("manual")
    assert scaffold.main(args(tmp_path)) == 2
    assert skill.read_text() == "manual"
    assert scaffold.main(args(tmp_path)+["--force"]) == 0
    assert keep.read_text() == "keep" and skill.read_text(encoding="utf-8").startswith("---")
    invalid = tmp_path/"invalid.json"
    invalid.write_text("{}")
    assert scaffold.main(args(tmp_path)+["--force", "--screening-json", str(invalid)]) == 2
    assert screen.main(["--pdf-dir", str(tmp_path)]) == 2


def test_missing_pdftotext(tmp_path, monkeypatch):
    source = tmp_path/"doc.pdf"
    source.write_bytes(b"%PDF")

    def unavailable(*args, **kwargs):
        raise FileNotFoundError("pdftotext")
    monkeypatch.setattr(pdf.subprocess, "run", unavailable)
    assert screen.main(["--pdf-dir", str(tmp_path)]) == 2
    assert source.read_bytes() == b"%PDF"


def test_absolute_pdf_links_and_js(network):
    other = "https://example.invalid/download/openfile?lwsing=temporary"
    html = f"<script>window.open('{other}')</script>"
    _, link = portal.details(html)
    assert link == other
    with pytest.raises(ValueError):
        portal.Portal(portal.BASE, .5, False).get(link, pdf=True)
    assert not network[1]


def test_details_cap_and_encoding(network):
    replies, calls, _, _ = network
    replies.extend([HOME, "", LIST + LIST.replace("'a'", "'c'"), DETAIL.encode("gb18030")])
    assert portal.main(["--query", "示例", "--fetch-details", "--max-details", "1", "--pages", "1",
                        "--no-redact-personal"]) == 0
    assert sum("docinfo.action" in req.full_url for req in calls) == 1
    first, second = json.loads(Path("candidates.json").read_text(encoding="utf-8"))["candidates"]
    assert first["advisor"] == "示例导师" and "advisor" not in second


@pytest.mark.parametrize("bad", [{}, [{"id1": "1"}], [{"id1": "1", "id2": "2", "year": []}]])
def test_invalid_candidates(network, bad):
    Path("input.json").write_text(json.dumps(bad))
    assert portal.main(["--from-json", "input.json"]) == 2
    assert not network[1]


def test_copy_conflict_before_writing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = Path("input")
    source.mkdir()
    for name in ("a.pdf", "b.pdf"):
        (source / name).write_bytes(b"%PDF")
    monkeypatch.setattr(screen, "extract_pages", lambda _: pages())
    monkeypatch.setattr(screen.shutil, "which", lambda _: None)
    dest = Path("out") / screen.TIERS[0]
    dest.mkdir(parents=True)
    (dest/"b.pdf").write_bytes(b"original")
    assert screen.main(["--pdf-dir", "input", "--copy-to", "out"]) == 2
    assert (dest/"b.pdf").read_bytes() == b"original"
    assert not (dest/"a.pdf").exists()


def test_real_neu_portal_encoded_id2_and_advisor_redaction():
    # 真实东北大学学位论文系统 id2 含双层 URL 编码的 Base64 字符（如 %253D / + / /）
    html = """<tr><td>1</td><td><a onclick="docinfo('b4432905d28ee6faa81bf033d804508d','aLU1pI1N3iw%253D')">
    示例学位论文题名</a></td><td>某作者</td><td>应用型硕士</td><td>2026-06-20</td></tr>"""
    page = portal.Page(html)
    assert len(page.records) == 1
    assert page.records[0]["id1"] == "b4432905d28ee6faa81bf033d804508d"
    assert page.records[0]["id2"] == "aLU1pI1N3iw%253D"
    assert page.records[0]["year"] == 2026 and page.records[0]["degree"] == "master"

    detail_html = """<div>院系：示例学院</div><div>专业：示例专业</div>
    <div>第一导师姓名：王某某</div><div>第二导师姓名：李某某</div>
    <div>外文题名：Example Thesis Title</div><div>中文摘要：测试摘要内容。</div>"""
    redacted, _ = portal.details(detail_html, redact=True)
    assert redacted["college"] == "示例学院" and redacted["major"] == "示例专业"
    assert "advisor" not in redacted and "王某某" not in json.dumps(redacted, ensure_ascii=False)
    assert "李某某" not in json.dumps(redacted, ensure_ascii=False)


def test_scaffold_accepts_comma_separated_keywords(tmp_path):
    argv = ["--skill-name", "neu-demo", "--topic", "示例方向", "--degree", "prof-master",
            "--discipline", "示例学院", "--keywords", "词一,词二，词三", "--out-dir", str(tmp_path)]
    assert scaffold.main(argv) == 0
    skill_text = (tmp_path / "neu-demo" / "SKILL.md").read_text(encoding="utf-8")
    assert "词一、词二、词三" in skill_text


def test_screener_narrative_density_extraction_quality_and_general_profile(tmp_path):
    # 1) 完整摘要 + 完整零数字终章 -> ok，且一般学科 profile=general 不因缺消融/公式扣分
    clean_pages = [
        "学术学位硕士学位论文",
        "摘要\n" + "本文研究制度演进与治理机制设计，系统分析组织协同逻辑。" * 30 + "\n关键词：治理；机制",
        "Abstract\nKey words: governance; mechanism",
        "目录\n第1章 绪论……1\n第2章 理论基础……5\n第3章 案例分析……15\n第4章 机制设计……35\n第5章 总结与展望……55",
        "图1.1 示例\nFig. 1.1 Example\n表2.1 示例\nTable 2.1 Example",
        *(["第3章 案例分析\n正文内容"] * 70),
        "第5章 总结与展望\n" + "本文总结了多主体协同治理的主要认识，并指出后续跨区域实证检验方向。" * 6,
        "参考文献\n[60] 示例.",
    ]
    row_eng = screen.score(screen.metrics(clean_pages), profile="engineering")
    row_gen = screen.score(screen.metrics(clean_pages), profile="general")
    assert row_eng["score"] == 93 and row_gen["score"] == 100
    assert row_gen["abstract_extract_status"] == "ok" and row_gen["abstract_num_net"] == 0
    assert row_gen["conclusion_extract_status"] == "ok" and row_gen["conclusion_num_net"] == 0
    assert not row_gen["extraction_warnings"]

    # 2) 终章缺失或混入科学计数表格时标出异常，且 skill_scaffold 不将空抽样本计作 0
    polluted_pages = list(clean_pages)
    polluted_pages[-2] = "第5章 总结与展望\n" + "结果见下表 1.2e-05 2.3e-04 4.5e-03。" * 8
    row_bad = screen.score(screen.metrics(polluted_pages), profile="general")
    assert row_bad["conclusion_extract_status"] == "suspect_polluted"
    assert row_bad["extraction_warnings"]

    report = tmp_path / "screening.json"
    report.write_text(json.dumps({"results": [row_gen, row_bad]}, ensure_ascii=False), encoding="utf-8")
    assert scaffold.main(["--skill-name", "neu-gov", "--topic", "治理机制", "--degree", "acad-master",
                          "--discipline", "示例学院", "--keywords", "治理", "--screening-json", str(report),
                          "--out-dir", str(tmp_path)]) == 0
    prof = (tmp_path / "neu-gov" / "references" / "exemplar-profile.md").read_text(encoding="utf-8")
    guide = (tmp_path / "neu-gov" / "references" / "domain-style-guide.md").read_text(encoding="utf-8")
    assert "有效样本 1/2" in prof and "抽取不完整已剔除统计" in prof
    assert "一页研究对应表" in guide and "三栏口径区分" in guide
