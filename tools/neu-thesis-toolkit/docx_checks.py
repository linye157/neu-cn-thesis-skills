"""WordprocessingML inspection. Locations use document order, never paragraph excerpts."""
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from figure_checks import drawings
from toolkit_common import RULES, issue

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
PLACEHOLDER = re.compile(r"错误\s*[!！]|【|(?<![A-Za-z])(?:TODO|TBD)(?![A-Za-z])|待填写|\[@|\$\$|\ufffd", re.I)
CODE = re.compile(r"[A-Za-z]:[\\/]|(?:^|[\s（])(?:\.\.?/|/[\w.-]+/)|"
                  r"\b[\w.-]+\.(?:py|ipynb|cpp|java|js|ts|sh|sql|exe|json|yaml|csv)(?![A-Za-z])|"
                  r"(?<![A-Za-z0-9_])[a-zA-Z]\w*?_[a-zA-Z0-9_]+", re.ASCII)
AI = re.compile(r"随着.{1,40}的飞速发展|值得注意的是|总而言之|综上所述[，,]?毫无疑问|"
                r"具有重要的理论意义和广阔的应用前景|不难看出|赋能|全方位打造")
TONE = re.compile(r"首次提出|填补.{0,12}空白|毋庸置疑|不言而喻|世界领先|绝对优于")
PERSONAL = re.compile(r"(?:^|[\s，；])(?:论文作者|作者(?:姓名)?|研究生姓名|学生姓名|姓名|指导教师|导师|学号|"
                      r"申请人|Supervisor|Author|Candidate)(?:\s*[:：]\s*|\s+)([^：:\s].*)", re.I)
CITE = re.compile(r"\[(\s*\d{1,6}(?:\s*[,，、–—~-]\s*\d{1,6})*\s*)\]")
CAPTION = re.compile(r"^(续表|图|表|Fig\.?|Table)\s*([A-Z]|\d+)\s*([.．-])\s*(\d+)", re.I)
CHAPTER = re.compile(r"^第\s*(\d+|[一二三四五六七八九十百]+)\s*章")
SUB = re.compile(r"^(\d+(?:\.\d+){1,3})([.．]?)(?![\d.])(?=\s|[\u4e00-\u9fff]|$)")
FRONT = {"摘要": 0, "中文摘要": 0, "abstract": 1, "英文摘要": 1, "目录": 2}
END = re.compile(r"^(参考文献|致谢|附录|个人简历|攻读.+期间|作者简介)")
OPTIONAL = re.compile(r"^(插图和附表清单|主要符号表|缩略词表|术语表|插图清单|附表清单)")


def compact(s):
    return re.sub(r"\s+", "", s).lower()


def val(node, key="val", default=None):
    return node.get(W+key, default) if node is not None else default


def content(node):
    return "".join(n.text or "" if n.tag in (W+"t", M+"t") else
                   " " if n.tag in (W+"tab", W+"br") else "" for n in node.iter())


def read_xml(archive, name):
    if name not in archive.namelist():
        raise ValueError(f"缺失文档部件 {name}")
    return ET.fromstring(archive.read(name))


class Styles:
    def __init__(self, archive):
        self.root = (read_xml(archive, "word/styles.xml") if "word/styles.xml" in archive.namelist()
                     else ET.Element("styles"))
        self.styles = {val(n, "styleId"): n for n in self.root.findall(W+"style")}
        self.default = next((key for key, n in self.styles.items()
                             if val(n, "type") == "paragraph" and val(n, "default") in {"1", "true"}),
                            "Normal")

    def chain(self, key):
        seen = set()
        while key in self.styles and key not in seen:
            seen.add(key)
            yield self.styles[key]
            key = val(self.styles[key].find(W+"basedOn"))

    def get(self, p, field, attr="val", run=None):
        kind = "rPr" if run is not None else "pPr"
        sources = []
        if run is not None:
            sources.append(run)
            sources.extend(self.chain(val(run.find(W+"rPr/"+W+"rStyle"))))
        else:
            sources.append(p)
        sources.extend(self.chain(val(p.find(W+"pPr/"+W+"pStyle"), default=self.default)))
        default = self.root.find(W+"docDefaults/"+W+kind+"Default")
        if default is not None:
            sources.append(default)
        for source in sources:
            value = val(source.find(W+kind+"/"+W+field), attr)
            if value is not None:
                return value
        return None


def runs(p):
    return [r for r in p.iter(W+"r") if content(r).strip()]


def check_format(items, styles, p, where, kind, pt, font=None, align=None, body=False):
    problems = set()
    if align:
        jc = styles.get(p, "jc") or "left"
        if jc != align and not (align == "left" and jc == "start"):
            problems.add("居中" if align == "center" else "居左")
    for run in runs(p):
        size = styles.get(p, "sz", run=run)
        if not size or float(size) != 2*pt:
            problems.add(f"{pt} pt")
        t = content(run)
        if font and re.search(r"[\u4e00-\u9fff]", t):
            east = styles.get(p, "rFonts", "eastAsia", run)
            if not east or not east.startswith(font):
                problems.add(font)
        if body and re.search("[A-Za-z0-9]", t):
            latin = styles.get(p, "rFonts", "ascii", run) or styles.get(p, "rFonts", "hAnsi", run)
            if latin != "Times New Roman":
                problems.add("Times New Roman")
    if body:
        chars = styles.get(p, "ind", "firstLineChars")
        indent_ok = chars == "200" if chars is not None else styles.get(p, "ind", "firstLine") == "480"
        if not indent_ok:
            problems.add("首行缩进 2 字符")
        line = styles.get(p, "spacing", "line")
        rule = styles.get(p, "spacing", "lineRule") or "auto"
        if (line, rule) not in {(str(RULES["body_spacing_twips"]), "exact"), ("360", "auto")}:
            problems.add("固定 22 pt 或 1.5 倍行距")
    if problems:
        issue(items, "WARN", kind, where, "请核对 " + "、".join(sorted(problems)))


def writing(items, text, where, body, blind):
    if PLACEHOLDER.search(text):
        issue(items, "ERROR", "PLACEHOLDER", where, "存在占位符、域错误或损坏字符")
    if blind:
        m = PERSONAL.search(text)
        if (m and not re.fullmatch(r"(?:匿名|隐去|[×xX＊*—_]+|略|已删除|anonymous|redacted)[。.]?",
                                   m[1].strip(), re.I)
                or re.search(r"[\w.+-]+@[\w.-]+\.\w+", text)):
            issue(items, "ERROR", "BLIND", where, "可能含个人标识，请人工脱敏")
        if re.fullmatch(r"致谢|个人简历|作者简介|攻读.+期间.*", compact(text)):
            issue(items, "WARN", "BLIND_END", where, "盲审前核对身份相关后置部分")
    if not body:
        return
    if any(not re.fullmatch(r"[A-Za-z]_(?:\d+|[A-Za-z]|max|min|avg|in|out|ref|rms|std)", m[0])
           for m in CODE.finditer(text)):
        issue(items, "WARN", "CODE", where, "检查路径、文件名或代码变量")
    if TONE.search(text):
        issue(items, "WARN", "TONE", where, "核对绝对化论断的证据与范围")
    if "我们" in text:
        issue(items, "WARN", "FIRST_PERSON", where, "建议采用“本文”")
    if AI.search(text):
        issue(items, "INFO", "AI_STYLE", where, "检查空泛套话，可改为具体证据或条件")


def check_structure(items, texts, spec):
    labels = [compact(t) for t in texts]
    positions = {}
    for i, label in enumerate(labels):
        if label in FRONT:
            positions.setdefault(FRONT[label], i)
        if CHAPTER.match(label) or re.match(r"^1\s+\S", texts[i]):
            positions.setdefault(3, i)
        if label == "参考文献":
            positions.setdefault(4, i)
        if label == "致谢":
            positions.setdefault(5, i)
    previous = -1
    for j, title in enumerate(["摘要", "Abstract", "目录", "正文", "参考文献", "致谢"]):
        if j not in positions:
            issue(items, "ERROR", "STRUCTURE", title, "未识别必备部分")
        elif positions[j] < previous:
            issue(items, "ERROR", "STRUCTURE", title, "请核对章节顺序")
        else:
            previous = positions[j]
    cover = "\n".join(texts[:positions.get(0, positions.get(3, 45))])
    normalized = compact(cover)
    if "声明" not in normalized:
        issue(items, "WARN", "DECLARATION", "前置部分", "未识别独创性声明")
    if "授权" not in normalized:
        issue(items, "WARN", "AUTHORIZATION", "前置部分", "未识别版权授权书")
    required = spec["level"] + "学位论文"
    if required not in normalized:
        issue(items, "ERROR", "COVER", "封面", "缺少 " + required)
    for field in ["申请学位级别", "学科专业名称", "指导教师", spec["field"]]:
        if field not in normalized or re.search(re.escape(field) + r"\s*[:：]\s*(?:\n|$)", cover):
            issue(items, "ERROR", "DEGREE" if field == spec["field"] else "TITLE_CN", "中文扉页", "缺少 " + field)
    if not re.search(r"\bA\s+(Thesis|Dissertation)\s+in\b", cover, re.I) or not re.search(
            r"\bSupervisor\s*[:：]", cover, re.I):
        issue(items, "WARN", "TITLE_EN", "英文扉页", "核对英文题名页类型与 Supervisor:")
    for j, lang, pattern, unit in [(0, "zh", r"[\u4e00-\u9fff]", "字"),
                                   (1, "en", r"[A-Za-z]+(?:[-'][A-Za-z]+)*", "词")]:
        if j not in positions:
            continue
        parts = []
        found = False
        for t in texts[positions[j]+1:]:
            if compact(t) in FRONT or CHAPTER.match(t) or OPTIONAL.match(compact(t)):
                break
            if re.match(r"^(?:关\s*键\s*词|key\s*words?)", t, re.I):
                found = True
                valid = (re.fullmatch(r"关键词：[^;；，,]+(?:；[^;；，,]+)+(?<!。)", t) if j == 0 else
                         re.fullmatch(r"Key words:\s*[^;；，,]+(?:;\s*[^;；，,]+)+;?(?<![.。])", t))
                if not valid:
                    issue(items, "WARN", "KEY_CN" if j == 0 else "KEY_EN", lang, "检查关键词前缀、冒号和分号")
                break
            parts.append(t)
        if not found:
            issue(items, "WARN", "KEY_CN" if j == 0 else "KEY_EN", lang, "未识别关键词")
        length = len(re.findall(pattern, " ".join(parts)))
        low, high = spec[lang]
        if not low <= length <= high:
            issue(items, "INFO", "ABSTRACT", lang, f"约 {length} {unit}，经验范围 {low}–{high} {unit}")
    return positions


def check_table(items, styles, table, where):
    rows = table.findall(W+"tr")
    borders = table.find(W+"tblPr/"+W+"tblBorders")
    outer = RULES["table_outer_sz"]
    low, high = RULES["table_header_sz"]
    issues = set()

    def width(node):
        return int(val(node, "sz", 0)) if val(node) not in (None, "nil", "none") else 0

    def edge(group, name):
        return width(group.find(W+name)) if group is not None else 0

    if any(edge(borders, side) for side in ("left", "right", "insideV", "start", "end")):
        issues.add("竖线")
    if edge(borders, "insideH"):
        issues.add("多余内部横线")
    for i, row in enumerate(rows):
        for tc in row.findall(W+"tc"):
            group = tc.find(W+"tcPr/"+W+"tcBorders")
            if any(edge(group, side) for side in ("left", "right", "insideV", "start", "end")):
                issues.add("竖线")
            for side, index in [("top", 0), ("bottom", len(rows)-1)]:
                w = edge(group, side)
                if i == index:
                    if (w or edge(borders, side)) != outer:
                        issues.add("顶底线应为 1.5 pt")
                elif i == (0 if side == "bottom" else 1):
                    if w and not low <= w <= high:
                        issues.add("栏目线应为 0.5–1.0 pt")
                elif w:
                    issues.add("多余内部横线")
    if rows:
        header = rows[0].findall(W+"tc")
        second = rows[1].findall(W+"tc") if len(rows) > 1 else []
        for k, tc in enumerate(header):
            w = edge(tc.find(W+"tcPr/"+W+"tcBorders"), "bottom")
            if k < len(second):
                w = w or edge(second[k].find(W+"tcPr/"+W+"tcBorders"), "top")
            if not low <= w <= high:
                issues.add("栏目线应为 0.5–1.0 pt")
    if issues:
        issue(items, "WARN", "TABLE_LINE", where, "、".join(sorted(issues)))
    if any(float(styles.get(p, "sz", run=r) or 999) > RULES["small_pt"]*2
           for p in table.iter(W+"p") for r in runs(p)):
        issue(items, "WARN", "TABLE_FONT", where, "表内字号应不超过 10.5 pt")


def check_sections(items, archive, root, styles, targets, mode, start, blind):
    sections = list(root.iter(W+"sectPr"))
    if not sections:
        issue(items, "WARN", "PAGE_NUMBER", "文档", "未识别分节页码设置")
    previous, formats = {}, set()
    seen_body = False
    seen_front = False
    elements = list(root.iter())
    offsets = {elem: index for index, elem in enumerate(elements) if elem.tag == W+"sectPr"}
    body_at = elements.index(start) if start is not None else len(elements)
    active_title = ""
    start_index = 0
    for i, section in enumerate(sections, 1):
        where = f"节 {i}"
        section_end = offsets[section]
        body = section_end >= body_at
        for node in elements[max(start_index, body_at):section_end]:
            if node.tag == W+"p":
                line = content(node).strip()
                if CHAPTER.match(line) or END.match(compact(line)):
                    active_title = compact(line)
                    break
        start_index = section_end+1
        num = section.find(W+"pgNumType")
        size = section.find(W+"pgSz")
        if size is not None and any(abs(int(val(size, k, 0))*25.4/1440-target) > 1
                                    for k, target in (("w", 210), ("h", 297))):
            issue(items, "WARN", "PAGE_SIZE", where, "请核对 A4 纵向纸张")
        margin = section.find(W+"pgMar")
        cover = not body and num is None
        if margin is not None and any(
                abs(int(val(margin, k, 0))*25.4/1440 -
                    (30 if cover and k in ("left", "right") else 25)) > 1
                for k in ("left", "right", "top", "bottom")):
            issue(items, "WARN", "PAGE_MARGIN", where, "正文四边 25 mm，封面与扉页左右 30 mm")
        fmt = val(num, "fmt", "decimal")
        for kind in ("header", "footer"):
            for ref in section.findall(W+kind+"Reference"):
                key = (kind, val(ref, "type", "default"))
                previous[key] = targets.get(ref.get(R+"id"))
        if not body and num is None and not any(k[0] == "footer" for k in previous):
            continue  # unnumbered cover
        if body:
            if fmt != "decimal" or (not seen_body and val(num, "start") != "1") or (
                    seen_body and val(num, "start") is not None):
                issue(items, "WARN", "PAGE_NUMBER", where, "正文阿拉伯页码应从 1 连续起编")
            seen_body = True
        else:
            if fmt not in {"lowerRoman", "upperRoman"} or (
                    val(num, "start") is not None and (seen_front or val(num, "start") != "1")):
                issue(items, "WARN", "PAGE_NUMBER", where, "前置部分应使用连续罗马页码")
            seen_front = True
        for kind in ("header", "footer"):
            parts = [path for (key, variant), path in previous.items()
                     if key == kind and (variant != "first" or section.find(W+"titlePg") is not None)]
            if not parts and (body or kind == "footer"):
                issue(items, "ERROR" if kind == "header" else "WARN", kind.upper(), where,
                      "未识别页眉" if kind == "header" else "未识别页脚")
            for path in parts:
                if not path:
                    raise ValueError("页眉页脚关系无效")
                part = read_xml(archive, path)
                text = content(part).strip()
                writing(items, text, where, False, blind)
                fields = " ".join(n.text or "" for n in part.iter(W+"instrText"))
                fields += " " + " ".join(val(n, "instr", "") for n in part.iter(W+"fldSimple"))
                paras = [p for p in part.iter(W+"p") if content(p).strip() or
                         p.find(".//"+W+"instrText") is not None]
                if kind == "header":
                    prefix = re.search(r"东北大学[硕博]士学位论文", compact(text))
                    if mode == "2026" and prefix:
                        issue(items, "ERROR", "HEADER", where, "2026 页眉不使用校名前缀")
                    title = re.sub(r"^东北大学[硕博]士学位论文", "", compact(text))
                    if (body and CHAPTER.match(title) and CHAPTER.match(active_title)
                            and title != active_title and "STYLEREF" not in fields.upper()):
                        issue(items, "WARN", "HEADER_TITLE", where, "固定页眉与本节章题不一致")
                    if body and not (CHAPTER.match(title)
                                     or re.search(r"STYLEREF", fields, re.I)
                                     or END.match(compact(text)) or re.match(r"^\d+\s+\S", text)
                                     or "结论" in text):
                        issue(items, "ERROR", "HEADER", where, "未识别章号章题或标题域")
                    for p in paras:
                        check_format(items, styles, p, where, "HEADER", RULES["small_pt"], "楷体",
                                     None if mode == "template" and prefix else "center")
                else:
                    match = re.fullmatch(r"([－—–-])(\d+|[ivxlcdmIVXLCDMⅠ-Ⅻⅰ-ⅻ]*)\1", compact(text))
                    if not match or (not match[2] and not re.search(r"\bPAGE\b", fields, re.I)):
                        issue(items, "WARN", "FOOTER", where, "页码两侧应有成对横线")
                    else:
                        formats.add(match[1])
                    for p in paras:
                        check_format(items, styles, p, where, "FOOTER", 12, align="center")
    if not seen_front and start is not None:
        issue(items, "WARN", "PAGE_NUMBER", "前置部分", "缺少独立的罗马页码分节")
    if len(formats) > 1:
        issue(items, "WARN", "FOOTER_STYLE", "文档", "页码横线风格不统一")


def citations(items, p, styles, where, seen):
    pieces = []
    raised = []
    for run in p.iter(W+"r"):
        t = content(run)
        pieces.append(t)
        raised.extend([styles.get(p, "vertAlign", run=run) == "superscript"]*len(t))
    for m in CITE.finditer("".join(pieces)):
        if not all(raised[m.start():m.end()]):
            issue(items, "ERROR", "SUPERSCRIPT", where, "引文编号及方括号须整体上标")
        for group in re.split("[,，、]", m[1]):
            nums = [int(n) for n in re.findall(r"\d+", group)]
            if nums[-1] < nums[0] or nums[-1]-nums[0] > 10000:
                issue(items, "ERROR", "CITE_ORDER", where, "引文范围异常")
                continue
            for n in range(nums[0], nums[-1]+1):
                if n not in seen:
                    if n != len(seen)+1:
                        issue(items, "WARN", "CITE_ORDER", where, f"首次引用 [{n}] 未按顺序")
                    seen.add(n)


def reference(items, t, where, refs, style):
    m = re.match(r"^\[(\d+)\]\s*(.*)", t)
    if not m:
        issue(items, "WARN", "REF_NUMBER", where, "未识别文献编号")
        return
    n = int(m[1])
    if n != len(refs)+1 or n in refs:
        issue(items, "ERROR", "REF_NUMBER", where, "文献编号应从 1 连续递增")
    refs.add(n)
    entry = m[2]
    if style == "gb7714":
        wrong = (re.search(r"[，。：；（）]|[,;:](?!\s|\d|//)", entry)
                 or not entry.endswith("."))
    else:
        # 2026 官方样张中文参考文献句末为半角 '.'（亦兼容 '。'），出版项使用全角逗号/冒号/括号
        wrong = ((re.search(r"[\u4e00-\u9fff]", entry) and
                  (not entry.endswith((".", "。")) or re.search(r"[,;()]|:(?!//)", entry)))
                 or (not re.search(r"[\u4e00-\u9fff]", entry)
                     and (not entry.endswith(".") or re.search(r"[，。：；（）]", entry))))
    if wrong:
        issue(items, "WARN", "REF_STYLE", where, "请核对文献标点 " + style)


def heading(t):
    chapter = CHAPTER.match(t)
    if chapter:
        number = chapter[1]
        if not number.isdigit():
            digits = "零一二三四五六七八九"
            if "百" in number:
                return None
            left, sep, right = number.partition("十")
            number = ((digits.find(left) if left else 1)*10 + digits.find(right)
                      if sep else digits.find(left))
        return [int(number)], bool(re.match(r"[.．]", t[chapter.end():]))
    sub = SUB.match(t)
    if sub:
        return list(map(int, sub[1].split("."))), bool(sub[2])
    first = re.match(r"^(\d+)([.．]?)\s+\S", t)
    return ([int(first[1])], bool(first[2])) if first else None


def check_captions(items, blocks, texts, caps, start):
    matched = set()
    nonempty = [i for i, block in enumerate(blocks) if texts[i] or block.tag == W+"tbl"
                or block.find(".//"+W+"drawing") is not None]
    for j, i in enumerate(nonempty):
        block = blocks[i]
        kind = "表" if block.tag == W+"tbl" else "图" if block.find(
            ".//"+W+"drawing") is not None else ""
        if i < start or not kind or i in caps:
            continue
        neighbors = nonempty[max(0, j-2):j] if kind == "表" else nonempty[j+1:j+3]
        pair = [caps.get(k) for k in neighbors]
        if (len(pair) == 2 and all(pair) and pair[0][0] == kind and
                pair[0][1] == "zh" and pair[1][1] == "en" and pair[0][2:] == pair[1][2:]):
            matched.update(neighbors)
        else:
            issue(items, "WARN", "CAPTION_PAIR", f"段 {i+1}", "图下或表上应有同号中英文题注")
    for i in caps.keys() - matched:
        issue(items, "WARN", "CAPTION_POSITION", f"段 {i+1}", "请核对题注与对象的位置及配对")


def check_docx(path, items, degree, header_style="2026", ref_style="gb7714", blind=False):
    with ZipFile(path) as archive:
        root = read_xml(archive, "word/document.xml")
        body = root.find(W+"body")
        if body is None:
            raise ValueError("文档缺少正文")
        styles = Styles(archive)
        targets = {}
        rels = "word/_rels/document.xml.rels"
        if rels in archive.namelist():
            for link in read_xml(archive, rels):
                if link.get("TargetMode") != "External":
                    targets[link.get("Id")] = posixpath.normpath(
                        posixpath.join("word", link.get("Target", ""))).lstrip("/")
        widths = drawings(items, archive, body, targets)
        blocks = []

        def collect(node):
            for child in node:
                if child.tag in (W+"p", W+"tbl"):
                    blocks.append(child)
                elif child.tag in (W+"sdt", W+"sdtContent", W+"customXml"):
                    collect(child)

        collect(body)
        texts = [content(n).strip() for n in blocks]
        # Cached TOC headings inside content controls are not body headings.
        structural = ["" if (re.match(r"^(?:toc|目录)\d*", val(n.find(W+"pPr/"+W+"pStyle"), default=""), re.I)
                             and compact(t) != "目录") or re.search(r"[.…·．]{2,}\s*\d+$", t)
                      or (n.find(".//"+W+"tab") is not None and re.search(r"\s\d+$", t))
                      else t for n, t in zip(blocks, texts)]
        positions = check_structure(items, structural, RULES["degrees"][degree])
        start = positions.get(3, len(blocks))
        check_sections(items, archive, root, styles, targets, header_style,
                       blocks[start] if start < len(blocks) else None, blind)
        refs, seen, caps = set(), set(), {}
        counters = {}
        path_nums = []
        chapter = ""
        state = "front"
        parentheses = set()
        for i, (block, t) in enumerate(zip(blocks, texts)):
            where = f"段 {i+1}"
            label = compact(t)
            if i == start:
                state = "body"
            if not structural[i] and t and i < start:
                writing(items, t, where, False, blind)
                continue
            if label == "参考文献":
                state = "refs"
            elif re.fullmatch(r"致谢|个人简历|作者简介|攻读.+期间.*", label):
                state = "end"
            elif re.match(r"^附录(?:[A-Z]|$)", re.sub(r"\s", "", t)):
                state = "appendix"
                chapter = (label[2:3] or "a").upper()
            main = state in ("body", "appendix")
            # A chapter excerpt can still be checked for wording without a complete front matter.
            excerpt = not positions and state == "front"
            writing(items, t, where, main or excerpt, blind)
            if block.tag == W+"tbl":
                if main:
                    check_table(items, styles, block, where)
                    for p in block.iter(W+"p"):
                        citations(items, p, styles, where, seen)
                continue
            if state == "refs" and label and label != "参考文献":
                reference(items, t, where, refs, ref_style)
            if not main:
                continue
            citations(items, block, styles, where, seen)
            if label.startswith("附录"):
                continue
            h = heading(t)
            if h and state == "body":
                seq, dot = h
                level = len(seq)
                next_num = path_nums[level-1]+1 if len(path_nums) >= level else 1
                if seq[:-1] != path_nums[:level-1] or seq[-1] != next_num or dot:
                    issue(items, "WARN", "HEADING_NUMBER", where, "标题编号应连续，末级无点")
                path_nums = seq
                chapter = str(seq[0])
                check_format(items, styles, block, where, "HEADING", RULES["heading_pt"][level-1],
                             "黑体", "center" if level == 1 else "left")
                continue
            cap = CAPTION.match(t)
            if (cap
                    and not re.search(r"[。！？；]", t)
                    and not re.match(
                        r"\s*(?:所示|可知|展示|给出|说明|显示|汇总|对比|列出|表明|可见|呈现|揭示|验证|"
                        r"中|为|是|的|所列|在|以|与|对|按|从|将|"
                        r"(?:shows?|presents?|summarizes?|compares?|lists?|illustrates?|"
                        r"demonstrates?|reports?|gives?|depicts?|displays?)\b)",
                        t[cap.end():], re.I)):
                prefix, ch, sep, index = cap.groups()
                ch = ch.upper()
                kind = "表" if prefix in ("表", "续表") or prefix.lower() == "table" else "图"
                lang = "zh" if prefix in ("表", "续表", "图") else "en"
                caps[i] = (kind, lang, ch, int(index))
                if sep != "." or (lang == "en" and not re.match(r"^(Fig\.|Table)\s+", t)):
                    issue(items, "WARN", "CAPTION_FORMAT", where, "检查题注前缀与编号标点")
                check_format(items, styles, block, where, "CAPTION_FORMAT", RULES["small_pt"], align="center")
                if lang == "zh":
                    key = (ch, kind)
                    previous = counters.get(key, 0)
                    if ch != chapter or int(index) != previous + (prefix != "续表"):
                        issue(items, "WARN", "CAPTION_NUMBER", where, "题注应按章连续编号")
                    counters[key] = int(index)
                continue
            math = block.find(".//"+M+"oMathPara") is not None
            plain = "".join(n.text or "" for n in block.iter(W+"t")).strip()
            if math or (block.find(".//"+M+"oMath") is not None and
                        (not plain or re.fullmatch(r"式?\s*[(（].*?[)）]", plain))):
                m = re.search(r"([(（])\s*(\d+|[A-Z])\.(\d+)\s*([)）])\s*$", t)
                key = (chapter, "式")
                counters[key] = counters.get(key, 0)+1
                if not m or m[2] != chapter or int(m[3]) != counters[key]:
                    issue(items, "WARN", "EQUATION_NUMBER", where, "独立公式须按章连续编号")
                if m:
                    pair = m[1]+m[4]
                    parentheses.add(pair)
                    if pair not in {"()", "（）"} or len(parentheses) > 1:
                        issue(items, "WARN", "EQUATION_BRACKET", where, "公式括号须成对且统一")
                continue
            if t and re.search(r"[\u4e00-\u9fff]", t):
                check_format(items, styles, block, where, "BODY_FONT", RULES["body_pt"], "宋体", body=True)
        for n in sorted(seen - refs):
            issue(items, "ERROR", "REF_MISSING", "参考文献", f"缺失文献 [{n}]")
        for n in sorted(refs - seen):
            issue(items, "WARN", "REF_UNUSED", "参考文献", f"文献 [{n}] 未见正文引用")
        if not refs:
            issue(items, "WARN", "REF_NUMBER", "参考文献", "未识别编号文献")
        check_captions(items, blocks, texts, caps, start)
        return widths
