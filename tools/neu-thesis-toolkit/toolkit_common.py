"""Shared CLI, reporting and input protection utilities (Python 3.10+)."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

RULES_FILE = Path(__file__).with_name("rules_neu_2026.json")
RULES = json.loads(RULES_FILE.read_text(encoding="utf-8"))
DEGREES = {**{key: key for key in RULES["degrees"]}, **RULES["aliases"]}


def degree(value):
    if value not in DEGREES:
        raise argparse.ArgumentTypeError("学位可选 " + ", ".join(DEGREES))
    return DEGREES[value]


def issue(items, severity, code, location, message):
    items.append(dict(severity=severity, code=code, location=location, message=message))


def check_outputs(paths, inputs=()):
    """Preflight the whole set before touching a report or starting a download."""
    reserved = [RULES_FILE, *(Path(p) for p in inputs if p)]
    for path in paths:
        if not path:
            continue
        path = Path(path)
        if (path.is_symlink() or path.suffix.lower() in
                {".docx", ".pdf", ".png", ".svg", ".jpeg", ".jpg", ".gif", ".tiff", ".webp"}):
            raise ValueError(f"拒绝覆盖原件或链接 {path.name}")
        if path.exists() and not path.is_file():
            raise ValueError(f"输出路径不可用 {path.name}")
        if any(path.resolve() == other.resolve() or
               (path.exists() and other.exists() and path.samefile(other)) for other in reserved):
            raise ValueError(f"输入或输出文件冲突 {path.name}")
        reserved.append(path)


def write_text(path, content):
    """Replace a report atomically without truncating any hard-linked file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
    try:
        name.write_text(content.rstrip() + "\n", encoding="utf-8")
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def reports(json_out, md_out, data, md):
    if json_out:
        write_text(json_out, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))
    if md_out:
        write_text(md_out, md)


def cell(value):
    return str(value).replace("|", r"\|").replace("\n", " ").replace("\r", " ")


def run_cli(function, argv):
    try:
        return function(argv)
    except (OSError, ValueError, BadZipFile, ET.ParseError, subprocess.SubprocessError,
            RuntimeError, OverflowError) as exc:
        print("处理失败", exc, file=sys.stderr)
        return 2
