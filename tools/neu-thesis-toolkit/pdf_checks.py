"""Layout heuristics using Poppler, with optional temporary LibreOffice rendering."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from zipfile import BadZipFile, ZipFile

from toolkit_common import issue

FOOT = re.compile(r"^\s*[-－—–]?\s*([IVXLCDMivxlcdmⅠ-Ⅻⅰ-ⅻ]+|\d+)\s*[-－—–]?\s*$")
TITLE = re.compile(r"^(?:第\s*[一二三四五六七八九十\d]+\s*章|\d+(?:\.\d+){0,3}\s+)\s*(.+)$")
TOC_ENTRY = re.compile(r"^(.+?)(?:[.．·…⋯]{2,}|\s{2,})\s*(\d+)$")
TOC_CH_LINE = re.compile(r"^(第\s*(?:[一二三四五六七八九十]+|\d+)\s*章\s*\S.+?)\s+(\d+)$")
TOC_WRAP_LEAD = re.compile(r"^(?:第\s*(?:[一二三四五六七八九十]+|\d+)\s*章\s*\S|\d+(?:\.\d+){1,3}\s+\S)")
LEADER = re.compile(r"[.．·…⋯]{2,}")
UNITS = re.compile(r"^(?:[kMGmunμ]?Pa|[kMGmunμ]?Hz|[cmμk]?m|kg|[mμ]?s|[kM]?W|K|℃|%|°C|倍|次|个)(?:\b|[，。；、/])", re.I)


def command(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=True, timeout=180).stdout.decode("utf-8", "replace")


def extract_pages(path):
    if not path.is_file():
        raise ValueError("PDF 文件不存在")
    text = command(["pdftotext", "-layout", "-enc", "UTF-8", str(path.resolve()), "-"])
    if not text.strip():
        raise ValueError("PDF 无可提取文本，需人工检查扫描件")
    pages = text.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def _docx_has_omml(docx):
    try:
        with ZipFile(docx) as z:
            if "word/document.xml" in z.namelist():
                raw = z.read("word/document.xml")
                return b":oMath" in raw or b"<oMath" in raw
    except (OSError, BadZipFile):
        pass
    return False


def render_pages(docx, items=None):
    has_omml = _docx_has_omml(docx)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        source = root / "input.docx"
        shutil.copyfile(docx, source)
        program = shutil.which("soffice") or shutil.which("libreoffice")
        used_wsl = False
        if program:
            prefix = [program]
            dest, path = str(root), str(source)
            profile = (root / "profile").as_uri()
        elif sys.platform == "win32":
            dest = command(["wsl", "-e", "wslpath", "-a", str(root)]).strip()
            prefix = ["wsl", "-e", "soffice"]
            path = dest + "/input.docx"
            profile = "file://" + dest + "/profile"
            used_wsl = True
        else:
            raise ValueError("未找到 LibreOffice，请安装 soffice 或指定 --pdf")
        command(prefix + ["-env:UserInstallation=" + profile, "--headless", "--convert-to",
                          "pdf", "--outdir", dest, path])
        if items is not None and (used_wsl or has_omml):
            detail = (
                "已通过 WSL LibreOffice 临时渲染 PDF；若环境缺失 libreoffice-math，OMML 公式可能渲染为空白且不报错，"
                "正式送审 PDF 务必用原生 Word/WPS 导出并目视抽检公式页"
                if used_wsl else
                "DOCX 含 OMML 公式且由 LibreOffice 临时渲染；正式送审 PDF 请用原生 Word/WPS 导出并目视核对全部公式可见性"
            )
            issue(items, "INFO", "PDF_FORMULA_CHECK", "PDF 渲染", detail)
        return extract_pages(root / "input.pdf")


def roman(value):
    values = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)
    numbers = [values[c] for c in unicodedata.normalize("NFKC", value).upper()]
    return sum(-n if n < following else n for n, following in zip(numbers, numbers[1:]+[0]))


def printed_page(lines):
    if lines:
        m = FOOT.fullmatch(lines[-1])
        if m:
            return ("body", int(m[1])) if m[1].isdigit() else ("front", roman(m[1]))
    return None, None


def is_heading(line):
    m = TITLE.match(line)
    return bool(m and len(line) <= 70 and not LEADER.search(line) and
                not re.search(r"[。！？；，：.!?;:,]$", line) and not UNITS.match(m[1])
                and not re.match(r"[\d.+%-]", m[1]))


def key(line):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", line)).lower()


def _parse_toc_lines(lines, toc):
    """解析目录页条目，支持过长折行条目与无引导点全宽章行。"""
    pending = ""
    for line in lines:
        if key(line) == "目录":
            pending = ""
            continue
        m = TOC_ENTRY.match(line) or TOC_CH_LINE.match(line)
        if m:
            left = LEADER.sub("", m[1]).strip()
            title = f"{pending}{left}" if pending else left
            pending = ""
            if is_heading(title) or key(title) in {"参考文献", "致谢", "结论"}:
                toc[key(title)] = int(m[2])
        elif TOC_WRAP_LEAD.match(line) and not LEADER.search(line) and not re.search(r"[。！？；]$", line):
            pending = line
        else:
            pending = ""


def inspect_pages(items, pages, image_pages=None):
    toc, headings = {}, {}
    last = {"front": 0, "body": 0}
    previous = None
    abstract = None
    abstract_counts = {"zh": 0, "en": 0}
    in_toc = False
    for i, page in enumerate(pages, 1):
        lines = [unicodedata.normalize("NFKC", s.strip()) for s in page.splitlines() if s.strip()]
        zone, num = printed_page(lines)
        where = f"PDF 第 {i} 页"
        if not zone:
            if previous:
                issue(items, "WARN", "PDF_NUM", where, "未识别印刷页码")
            continue
        lines.pop()
        if num != last[zone]+1 or (zone == "front" and previous == "body"):
            issue(items, "ERROR", "PDF_NUM", where, "页码起点、顺序或连续性异常")
        last[zone] = num
        previous = zone
        if zone == "front":
            labels = {key(s) for s in lines[:4]}
            if "目录" in labels:
                abstract = None
            elif "摘要" in labels:
                abstract = "zh"
            elif "abstract" in labels:
                abstract = "en"
            if abstract:
                abstract_counts[abstract] += 1
            has_toc_cue = "目录" in labels or bool(LEADER.search(page))
            if has_toc_cue or (in_toc and any(TOC_ENTRY.match(s) or TOC_CH_LINE.match(s) for s in lines)):
                in_toc = True
                _parse_toc_lines(lines, toc)
            else:
                in_toc = False
            continue
        in_toc = False
        for line in lines:
            if is_heading(line) or key(line) in {"参考文献", "致谢", "结论"}:
                headings.setdefault(key(line), num)
        if lines and is_heading(lines[-1]):
            issue(items, "WARN", "PDF_BREAK", where, "疑似孤题，核对下页正文")
        for j, line in enumerate(lines):
            cap = re.match(r"^(图|表|续表|Fig\.|Table)\s*(?:[A-Z]|\d+)\.\d+", line)
            if not cap:
                continue
            if cap[1] in {"图", "Fig."}:
                risk = (cap[1] == "图" and j <= 1 and
                        (image_pages is None or i not in image_pages)) or j == len(lines)-1 and cap[1] == "图"
            else:
                risk = j == len(lines)-1 or (cap[1] == "Table" and j == 0)
            if risk:
                issue(items, "WARN", "PDF_BREAK", where, "图表或双语题注可能跨页分离")
    for zone in last:
        if not last[zone]:
            issue(items, "WARN", "PDF_NUM", "PDF", "未识别" + ("前置罗马" if zone == "front" else "正文阿拉伯") + "页码")
    for title, expected in toc.items():
        actual = headings.get(title)
        if actual != expected:
            issue(items, "WARN", "PDF_TOC", f"目录标注 {expected}", f"正文页码 {actual or '未匹配'}")
    for lang, count in abstract_counts.items():
        if count:
            issue(items, "INFO", "PDF_ABSTRACT", lang, f"推测摘要占 {count} 页，请核对分页")


def check_pdf(items, path):
    pages = extract_pages(path)
    images = None
    if shutil.which("pdfimages"):
        try:
            raw = command(["pdfimages", "-list", str(path.resolve())])
            images = {int(x) for x in re.findall(r"^\s*(\d+)\s+\d+\s+image", raw, re.M)}
        except (OSError, subprocess.SubprocessError):
            pass
    inspect_pages(items, pages, images)
