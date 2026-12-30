"""Read-only print-size estimates for inline/anchored Word drawings and SVG/PNG."""
import math
from pathlib import Path
import posixpath
import re
import struct
from xml.etree import ElementTree as ET

from toolkit_common import RULES, issue

NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
UNITS = {"": 1, "px": 1, "pt": 96/72, "mm": 96/25.4, "cm": 96/2.54,
         "in": 96, "pc": 16, "q": 96/101.6}
IDENTITY = (1, 0, 0, 1)


def pixels(value, parent=16):
    match = re.fullmatch(rf"\s*({NUM})\s*([a-z%]*)\s*", str(value).lower())
    if not match:
        raise ValueError("无法解析 SVG 长度")
    number, unit = match.groups()
    factor = {**UNITS, "em": parent, "rem": 16, "%": parent/100}.get(unit)
    if factor is None or not math.isfinite(float(number)):
        raise ValueError("不支持的 SVG 单位或数值")
    return float(number) * factor


def multiply(left, right):
    a, b, c, d = left
    e, f, g, h = right
    return a*e+c*f, b*e+d*f, a*g+c*h, b*g+d*h


def transform(value):
    result = IDENTITY
    for op, args in re.findall(r"(\w+)\s*\(([^)]*)\)", value):
        nums = [float(v) for v in re.findall(NUM, args)]
        if op == "matrix" and len(nums) == 6:
            part = nums[:4]
        elif op == "scale" and len(nums) in (1, 2):
            part = (nums[0], 0, 0, nums[-1])
        elif op == "rotate" and nums:
            angle = math.radians(nums[0])
            part = math.cos(angle), math.sin(angle), -math.sin(angle), math.cos(angle)
        elif op == "translate":
            continue
        else:
            raise ValueError("无法解析 SVG 变换")
        result = multiply(result, part)
    return result


def svg_fonts(data, width_mm=None):
    """Return printed point sizes for actual text fragments and physical width."""
    root = ET.fromstring(data)
    if root.tag.split("}")[-1] != "svg":
        raise ValueError("无效 SVG")
    view = [float(x) for x in re.findall(NUM, root.get("viewBox", ""))]
    if view and (len(view) != 4 or min(view[2:]) <= 0):
        raise ValueError("无效 viewBox")
    width = root.get("width")
    viewport = pixels(width) if width and "%" not in width else (view[2] if view else 300)
    if viewport <= 0:
        raise ValueError("无效 SVG 宽度")
    width_mm = width_mm if width_mm is not None else viewport * 25.4/96
    sx = sy = 1
    if view:
        sx = viewport / view[2]
        height = root.get("height")
        sy = pixels(height)/view[3] if height and "%" not in height else sx
        aspect = root.get("preserveAspectRatio", "")
        if "none" not in aspect:
            sx = sy = (max if "slice" in aspect else min)(sx, sy)
    sizes = []

    def visit(node, font, matrix, in_text=False):
        tag = node.tag.split("}")[-1]
        if tag in {"defs", "symbol", "clipPath", "mask", "metadata", "title", "desc"}:
            return
        style = dict(re.findall(r"([\w-]+)\s*:\s*([^;]+)", node.get("style", "")))
        if style.get("display", node.get("display", "")).strip() == "none":
            return
        raw = style.get("font-size", node.get("font-size"))
        if raw and raw.strip() != "inherit":
            font = pixels(raw, font)
        matrix = multiply(matrix, transform(node.get("transform", "")))
        in_text = in_text or tag == "text"
        if in_text and any((s or "").strip() for s in [node.text, *(c.tail for c in node)]):
            sizes.append(font * math.hypot(*matrix[2:]) * width_mm * 72 / (25.4 * viewport))
        for child in node:
            visit(child, font, matrix, in_text)

    visit(root, 16, (sx, 0, 0, sy))
    return sizes, width_mm


def check_width(items, where, width):
    limit = RULES["max_width_mm"]
    if width <= 0 or not math.isfinite(width):
        raise ValueError("图片宽度须为正数")
    if width > limit + 1e-6:
        issue(items, "ERROR", "FIG_WIDTH", where, f"排版宽 {width:.2f} mm，超过 {limit} mm")


def check_image(items, name, data, width=None, where=None):
    where = where or Path(name).name
    ext = Path(name).suffix.lower()
    if ext == ".svg":
        sizes, actual = svg_fonts(data, width)
        if width is None:
            check_width(items, where, actual)
        low, high = RULES["svg_font_pt"]
        if not sizes:
            issue(items, "INFO", "SVG_OUTLINE", where, "无可见 text，可能已转轮廓，需人工核对")
        elif min(sizes) < low-1e-6 or max(sizes) > high+1e-6:
            issue(items, "WARN", "SVG_SIZE", where,
                  f"印刷字号 {min(sizes):.2f}–{max(sizes):.2f} pt，建议 {low}–{high} pt")
    elif ext == ".png":
        if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
            raise ValueError("无效 PNG 图头")
        px = struct.unpack_from(">I", data, 16)[0]
        dpi = px * 25.4 / (width or RULES["max_width_mm"])
        low, high = RULES["png_dpi"]
        if dpi < high - 1e-6:
            critical = dpi < low - 1e-6
            issue(items, "ERROR" if critical else "WARN", "PNG_LOW" if critical else "PNG_DPI", where,
                  f"有效分辨率 {dpi:.1f} DPI（按 {width or RULES['max_width_mm']:.1f} mm）")


def drawings(items, archive, root, targets):
    widths = {}
    w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs = list(root.iter(w_ns + "p"))
    for p_idx, p_node in enumerate(paragraphs):
        p_drawings = list(p_node.findall(".//{*}drawing"))
        if not p_drawings:
            continue
        fig_key = None
        for nxt in paragraphs[p_idx + 1:p_idx + 4]:
            txt = "".join(t.text or "" for t in nxt.iter(w_ns + "t")).strip()
            if not txt:
                continue
            m = re.match(r"^图\s*(\d+|[A-Z])\s*[.．-]\s*(\d+)(?!\d)", txt, re.I)
            if m:
                fig_key = f"图{m.group(1).upper()}.{m.group(2)}"
            break
        for drawing in p_drawings:
            extent = drawing.find(".//{*}extent")
            if extent is None:
                continue
            width = int(extent.get("cx", 0)) / 36000
            where = f"{fig_key} (段 {p_idx + 1})" if fig_key else f"段 {p_idx + 1} 图片"
            check_width(items, where, width)
            for node in drawing.iter():
                if node.tag.split("}")[-1] not in {"blip", "svgBlip"}:
                    continue
                rid = next((v for k, v in node.attrib.items() if k.endswith("}embed")), "")
                target = targets.get(rid)
                if target:
                    name = posixpath.basename(target)
                    widths.setdefault(name.casefold(), set()).add(width)
                    if fig_key:
                        widths.setdefault(fig_key.casefold(), set()).add(width)
                    if target not in archive.namelist():
                        raise ValueError(f"缺失图片 {name}")
                    check_image(items, name, archive.read(target), width, where + " " + name)
    return widths


def check_directory(items, folder, widths):
    if not folder.is_dir():
        raise ValueError("图片目录不存在")
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".svg", ".png"}:
            matched = widths.get(path.name.casefold())
            if not matched:
                m = re.match(r"^图\s*(\d+|[A-Z])[.-](\d+)(?!\d)", path.stem, re.I)
                if m:
                    matched = widths.get(f"图{m.group(1).upper()}.{m.group(2)}".casefold())
            for width in sorted(matched or [None]):
                check_image(items, path.name, path.read_bytes(), width)
