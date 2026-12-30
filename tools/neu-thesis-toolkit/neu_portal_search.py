"""在已获授权的校园网或 OpenVPN 中检索，默认只保存候选元数据。"""
import argparse
import hashlib
from html import unescape
from html.parser import HTMLParser
import http.cookiejar
import json
import math
from pathlib import Path
import re
import sys
import time
from urllib import request
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit

from toolkit_common import cell, check_outputs, reports, run_cli

BASE = "http://210.30.206.190/"
LABELS = {"院系": "college", "学院": "college", "院系名称": "college", "培养单位": "college",
          "专业": "major", "专业名称": "major", "学科专业": "major", "学科名称": "discipline",
          "学生类型": "student_type", "学位类型": "student_type", "学位级别": "degree_label",
          "导师": "advisor", "指导教师": "advisor", "导师姓名": "advisor", "第一导师": "advisor",
          "第一导师姓名": "advisor", "第二导师": "advisor", "第二导师姓名": "advisor",
          "学位授予日期": "date", "答辩日期": "defense_date", "关键词": "keywords",
          "中文关键词": "keywords", "中文摘要": "abstract", "摘要": "abstract",
          "题名": "title", "中文题名": "title", "论文题目": "title",
          "作者": None, "作者姓名": None, "姓名": None, "学号": None, "论文语种": None,
          "外文题名": None, "英文题名": None, "英文关键词": None, "英文摘要": None, "全文": None}
FIELDS = re.compile(r"(?:^|\n)\s*(" + "|".join(sorted(LABELS, key=len, reverse=True))
                    + r")\s*(?:[：:]|\n)", re.M)
OPEN = re.compile(r"""(?:(?:https?:)?//[^/'"<>\s]+)?(?:[\w./-]*/)?openfile(?:\.action)?\?[^'"<>\s]*?lwsing=[^'"<>\s)]+""", re.I)
CHALLENGE = re.compile(r"请先登录|访问被拒绝|请输入验证码|请完成验证|<input[^>]+type\s*=\s*['\"]?password", re.I)


def ids(action):
    match = re.search(r"""[\w.]+\s*\(\s*(['"])([^'"]+)\1\s*,\s*(['"])([^'"]+)\3""", action)
    if match:
        return match.group(2), match.group(4)
    match = re.search(r"""[\w.]+\s*\(\s*([\w.%+=/:-]+)\s*,\s*([\w.%+=/:-]+)\s*\)""", action)
    if match:
        return match.groups()
    query = parse_qs(urlsplit(action).query)
    if query.get("id1") and query.get("id2"):
        return query["id1"][0], query["id2"][0]


def classify(text):
    if "博士" in text:
        return "doctor"
    if "硕士" in text:
        return "master"
    return ""


def year(text):
    match = re.search(r"(?<!\d)((?:19|20)\d\d)", text)
    return int(match[1]) if match else 0


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.token = ""
        self.parts, self.records, self.row, self.anchor = [], [], [], []
        self.current = self.pdf = None
        self.skip = False
        self.feed(html)
        self.close()
        self.end_row()
        self.text = "".join(self.parts)

    def end_row(self):
        if self.row:
            raw = " ".join(self.row)
            for record in reversed(self.records):
                if "year" in record:
                    break
                record.update(year=year(raw), degree=classify(raw))
        self.row = []

    def handle_starttag(self, tag, attrs):
        d = {k: v or "" for k, v in attrs}
        if tag in ("script", "style"):
            self.skip = True
        if tag == "input" and "csrf_token" in (d.get("name"), d.get("id")):
            self.token = d.get("value", "")
        if tag in ("tr", "li"):
            self.end_row()
        if tag in ("td", "th", "tr", "p", "br", "div", "dt", "dd"):
            self.parts.append("\n")
        for attr in ("href", "onclick", "src"):
            action = d.get(attr, "")
            found = OPEN.search(action)
            if found:
                self.pdf = found[0]
            if tag == "a" and ids(action):
                self.current = ids(action)
                self.anchor = []

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        self.parts.append(data.strip())
        self.row.append(data.strip())
        if self.current:
            self.anchor.append(data.strip())

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False
        if tag == "a" and self.current:
            self.records.append(dict(id1=self.current[0], id2=self.current[1], title="".join(self.anchor)))
            self.current = None
        if tag in ("tr", "li"):
            self.end_row()


def details(html, redact=True):
    page = Page(html)
    # Some templates insert whitespace or explicit spans inside labels.
    page.text = re.sub(r"(?m)^[ \t]*([^\n：:]{1,18})[：:]", lambda m:
                       re.sub(r"\s+", "", m[1]) + "：" if re.sub(r"\s+", "", m[1]) in LABELS
                       else m[0], page.text)
    markers = list(FIELDS.finditer(page.text))
    result = {}
    for i, m in enumerate(markers):
        field = LABELS[m[1]]
        if field is None or (redact and field == "advisor"):
            continue
        end = markers[i+1].start() if i+1 < len(markers) else len(page.text)
        value = page.text[m.end():end].strip("：: \n")
        result[field] = " ".join(value.split()) if field == "abstract" else value.split("\n")[0]
    found = OPEN.search(unescape(html))
    return result, page.pdf or (found[0] if found else None)


class Redirect(request.HTTPRedirectHandler):
    def __init__(self, client):
        self.client = client

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.client.validate(newurl)
        self.client.pause()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Portal:
    def __init__(self, base, delay, proxy):
        self.base = base.rstrip("/") + "/"
        self.validate(self.base)
        self.delay, self.called = delay, False
        self.opener = request.build_opener(request.ProxyHandler(None if proxy else {}),
                                           request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                                           Redirect(self))

    def validate(self, url):
        u, base = urlsplit(url), urlsplit(self.base)
        if (not u.hostname or u.username or u.scheme not in ("http", "https")
                or (u.scheme, u.netloc) != (base.scheme, base.netloc)):
            raise ValueError("拒绝跨站请求或不安全的地址")

    def pause(self):
        if self.called:
            time.sleep(self.delay)
        self.called = True

    def get(self, route="", data=None, pdf=False):
        url = urljoin(self.base, route)
        self.validate(url)
        self.pause()
        req = request.Request(url, data=urlencode(data).encode() if data is not None else None)
        with self.opener.open(req, timeout=30) as response:
            blob = response.read()
            if pdf:
                if (not blob.startswith(b"%PDF") or b"<html" in blob[:1024].lower()
                        or "text/html" in response.headers.get("Content-Type", "").lower()):
                    raise ValueError("全文响应不是 PDF，可能需要登录或授权，已停止")
                return blob
            try:
                html = blob.decode("utf-8")
            except UnicodeDecodeError:
                html = blob.decode("gb18030", "replace")
            if CHALLENGE.search(html):
                raise ValueError("遇到登录、验证或访问限制，已停止，请按校方要求手动操作")
            return html

    def home(self):
        token = Page(self.get()).token
        if not token:
            raise ValueError("首页缺少 csrf_token，请检查校园网、OpenVPN、代理或页面变化")
        return token

    def search(self, keyword, award, pages):
        token = self.home()
        if award:
            keyword = "校优秀" + ("硕士" if award == "master" else "博士") + "学位论文"
            self.get("simpsearch.action?" + urlencode({"keyword": quote(keyword), "sfield": "awardname"}))
        else:
            self.get("simpsearch.action", {"csrf_token": token, "keyword": keyword})
        for i in range(pages):
            route = "resultlist.jsp" if not i else f"pagedown.action?pagenum=20&pager.offset={20*i}"
            records = Page(self.get(route)).records
            if not records:
                break
            yield from records


def save_pdf(folder, entry, data):
    digest = hashlib.sha256(json.dumps([entry["id1"], entry["id2"]]).encode()).hexdigest()[:16]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("candidate-" + digest + ".pdf")
    with target.open("xb") as stream:
        stream.write(data)
    return target.name


def load_records(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("candidates")
    if not isinstance(data, list):
        raise ValueError("候选清单应为数组或含 candidates 数组的对象")
    for row in data:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k]
                                                for k in ("id1", "id2")):
            raise ValueError("候选缺少 id1 或 id2")
        if any(not isinstance(row.get(k, ""), str) for k in ("title", "degree", "college")) or (
                "year" in row and not isinstance(row["year"], (int, str))):
            raise ValueError("候选字段类型无效")
        yield {k: row[k] for k in ("id1", "id2", "title", "year", "degree", "college")
               if k in row}


def execute(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url", default=BASE)
    p.add_argument("--query", action="append", default=[])
    p.add_argument("--award", choices=["master", "doctor"])
    p.add_argument("--pages", type=int, default=2)
    p.add_argument("--degree", choices=["master", "doctor", "all"], default="all")
    p.add_argument("--min-year", type=int, default=0)
    p.add_argument("--college")
    p.add_argument("--fetch-details", action="store_true")
    p.add_argument("--max-details", type=int, default=30)
    p.add_argument("--redact-personal", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--delay", type=float, default=1.2)
    p.add_argument("--use-system-proxy", action="store_true")
    p.add_argument("--check-connectivity", action="store_true")
    p.add_argument("--download-dir", type=Path)
    p.add_argument("--max-download", type=int, default=12)
    p.add_argument("--from-json", type=Path)
    p.add_argument("--json-out", type=Path)
    p.add_argument("--md-out", type=Path)
    a = p.parse_args(argv)
    if not math.isfinite(a.delay) or a.delay < 0.5:
        p.error("--delay 至少 0.5 秒")
    if min(a.pages, a.max_details, a.max_download) < 1 or a.max_download > 30:
        p.error("数量须为正数，下载上限为 30")
    portal = Portal(a.base_url, a.delay, a.use_system_proxy)
    if a.check_connectivity:
        portal.home()
        print("已连接校库首页并识别检索表单，全文权限需另行确认")
        return 0
    if not (a.query or a.award or a.from_json):
        p.error("请提供 --query、--award 或 --from-json")
    if a.from_json and (a.query or a.award):
        p.error("已有清单与新检索请分别执行")
    base = a.from_json.with_name("downloaded") if a.from_json else Path("candidates")
    jout, mout = a.json_out or base.with_suffix(".json"), a.md_out or base.with_suffix(".md")
    check_outputs([jout, mout], [a.from_json])
    if a.from_json:
        rows = list(load_records(a.from_json))
        portal.home()
    else:
        rows = []
        for word in a.query:
            rows.extend(portal.search(word, None, a.pages))
        if a.award:
            rows.extend(portal.search("", a.award, a.pages))
    candidates, visited = [], set()
    fetched = downloaded = 0
    for row in rows:
        pair = row["id1"], row["id2"]
        if pair in visited:
            continue
        visited.add(pair)
        link = None
        if ((a.fetch_details or a.college or a.download_dir or
             (a.degree != "all" and not row.get("degree")) or (a.min_year and not row.get("year")))
                and fetched < a.max_details):
            html = portal.get("docinfo.action", dict(zip(("id1", "id2"), pair)))
            data, link = details(html, a.redact_personal)
            fetched += 1
            row.update(data)
            row["year"] = year(row.get("date", "") or row.get("defense_date", "")) or row.get("year", 0)
            row["degree"] = classify(row.get("student_type", "") + row.get("degree_label", "")) or row.get("degree", "")
            row["has_pdf"] = bool(link)
        if (a.degree != "all" and row.get("degree") != a.degree or
                int(row.get("year") or 0) < a.min_year or
                a.college and a.college not in row.get("college", "")):
            continue
        if a.download_dir and link and downloaded < a.max_download:
            row["file"] = save_pdf(a.download_dir, row, portal.get(link, pdf=True))
            downloaded += 1
        candidates.append(row)
    md = ["# 候选论文", "", "|题名|学位|年份|院系|专业|全文|", "|---|---|---|---|---|---|"]
    for row in candidates:
        md.append("|" + "|".join(cell(row.get(k, "")) for k in
                                 ("title", "degree", "year", "college", "major", "file")) + "|")
    reports(jout, mout, {"candidates": candidates}, "\n".join(md))
    print(f"候选 {len(candidates)}，读取详情 {fetched}，下载 {downloaded}")
    return 0


def main(argv=None):
    result = run_cli(execute, argv)
    if result == 2:
        print("请检查校园网或 OpenVPN 路由、系统代理、检索页面及文件权限。", file=sys.stderr)
    return result


if __name__ == "__main__":
    sys.exit(main())
