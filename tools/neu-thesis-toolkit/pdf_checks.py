"""Layout heuristics using Poppler, with optional temporary LibreOffice rendering."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

from toolkit_common import issue

FOOT = re.compile(r"^\s*[-－—–]?\s*([IVXLCDMivxlcdmⅠ-Ⅻⅰ-ⅻ]+|\d+)\s*[-－—–]?\s*$")
TITLE = re.compile(r"^(?:第\s*[一二三四五六七八九十\d]+\s*章|\d+(?:\.\d+){0,3}\s+)\s*(.+)$")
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


def render_pages(docx):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        source = root / "input.docx"
        shutil.copyfile(docx, source)
        program = shutil.which("soffice") or shutil.which("libreoffice")
        if program:
            prefix = [program]
            dest, path = str(root), str(source)
            profile = (root / "profile").as_uri()
        elif sys.platform == "win32":
            dest = command(["wsl", "-e", "wslpath", "-a", str(root)]).strip()
            prefix = ["wsl", "-e", "soffice"]
            path = dest + "/input.docx"
            profile = "file://" + dest + "/profile"
        else:
            raise ValueError("未找到 LibreOffice，请安装 soffice 或指定 --pdf")
        command(prefix + ["-env:UserInstallation=" + profile, "--headless", "--convert-to",
                          "pdf", "--outdir", dest, path])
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
    return re.sub(r"\s+", "", line).lower()


def inspect_pages(items, pages, image_pages=None):
    toc, headings = {}, {}
    last = {"front": 0, "body": 0}
    previous = None
    abstract = None
    abstract_counts = {"zh": 0, "en": 0}
    for i, page in enumerate(pages, 1):
        lines = [s.strip() for s in page.splitlines() if s.strip()]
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
            if "目录" in labels or LEADER.search(page):
                for line in lines:
                    m = re.match(r"^(.+?)(?:\s+|[.．·…⋯]{2,})\s*(\d+)$", line)
                    if m:
                        title = LEADER.sub("", m[1]).strip()
                        if is_heading(title) or key(title) in {"参考文献", "致谢", "结论"}:
                            toc[key(title)] = int(m[2])
            continue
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
