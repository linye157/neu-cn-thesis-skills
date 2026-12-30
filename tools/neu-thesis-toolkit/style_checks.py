"""可选学术文风与去技术报告化检查（Python 3.10+ 纯标准库只读模块）。

严格遵循「先分区解析、后双口径计数、再判别告警」流程：
- 仅在启用 --style 或 --style-strict 时运行，不改变默认格式检查行为；
- 二级节确立父分区，三级及以下子节未显式切区时继承父分区，防止实验结果子节漏扫；
- 题注排除结合语法与排版，严防将“表 4.3 显示……”或“Table 4.3 shows ...”误判为题注；
- 归一化 Unicode 上下标数字，结构条号仅在段首或句末标点后剥离；
- 严格模式下，必要叙事分区缺失、为空或空小结均输出 WARN，绝不静默放行。
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from docx_checks import CAPTION, CHAPTER, M, SUB, W, Styles, compact, content, read_xml
from toolkit_common import RULES, issue

# 0) Unicode 上下标数字归一化表（防止 1.91×10⁻⁶、R² 等被拆散）
SUP_SUB_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻₀₁₂₃₄₅₆₇₈₉₊₋", "0123456789+-0123456789+-")

# 1) 粗计正则：衡量读者直观看见的数字标记数量
RAW_NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?%?")

# 2) 结构指代剥离（保留记录；条号仅剥离段首或句末标点后的结构位置，避免误删“净改善（20）例”）
STRUCT_REF_RE = re.compile(
    r"第\s*(?:\d+|[一二三四五六七八九十百]+)\s*章"
    r"|第?\s*\d+(?:\.\d+){1,3}\s*节"
    r"|(?:图|表|续表|式|公式|Fig\.?|Table|Eq\.?)\s*[（(]?\s*(?:[A-Z]|\d+)\.\d+\s*[）)]?"
    r"|(?:Chapter|Section)\s+\d+(?:\.\d+)*"
    r"|\[\s*\d+(?:\s*[-–—,，、]\s*\d+)*\s*\]",
    re.I,
)
LIST_MARKER_RE = re.compile(r"(?:^|(?<=[。！？；：\n]))\s*[（(]\s*\d+\s*[）)]")

# 3) 通用学术指标与常见公开模型标识白名单（严禁笼统剥离“字母+数字”，以免漏扫 p=0.015、13.36 MPa）
MODEL_WHITELIST_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:"
    r"F_?\{?1\}?|R\^?2|L_?1|L_?2|T\^?2|Top-[15]|mAP50(?:-95)?"
    r"|ETTh\d|ETTm\d|ImageNet-?1[Kk]|CIFAR-?(?:10|100)"
    r"|ResNet-?\d+|VGG-?\d+|DenseNet-?\d+|MobileNetV\d+|EfficientNet-?[Bb]\d+"
    r"|YOLOv\d+(?:-[a-z]+)?|U-?Net\+{0,2}|Swin-?[TSBL]|ViT-?[BLH]/\d+"
    r"|NSGA-(?:II|III|2|3)|BERT-(?:base|large)|RoBERTa|T5-(?:small|base|large)"
    r"|GPT-[\d.]+(?:-[A-Za-z0-9]+)*|gpt-[\d.]+(?:-[A-Za-z0-9]+)*"
    r"|Qwen[\d.]+(?:-[\d.]+[Bb])?|Llama-?\d+(?:\.\d)?|DeepSeek-?[RV]\d(?:\.\d)?"
    r"|v\d+(?:\.\d+)+|Conv[123]D|[1234]D|B/S|C/S"
    r")(?![A-Za-z0-9_])"
)

# 4) 净计最长匹配：科学计数法计 1 项，千分位/小数/百分数计 1 项，分数/区间自然拆为 2 项
NET_NUM_RE = re.compile(
    r"[+−-]?\d+(?:\.\d+)?\s*[×xX*]\s*10\^?\{?[+−-]?\d+\}?"
    r"|[+−-]?\d+(?:\.\d+)?[eE][+−-]?\d+"
    r"|[+−-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?%?"
    r"|[+−-]?\d+(?:\.\d+)?%?"
)

# 5) 显著性检验 / 置信区间 / 数值升降串 / 中文数词复述 / 测试计数
PVAL_CI_RE = re.compile(
    r"(?<![A-Za-z])p\s*(?:<=|>=|[=＝<＜>＞≤≥])\s*"
    r"(?:0?\.\d+|1(?:\.0+)?|[1-9](?:\.\d+)?\s*(?:[×xX*]\s*10\^?\{?[-−]\d+\}?|[eE][-−]\d+))"
    r"|95%\s*(?:区块|分层)?(?:配对)?(?:重抽样)?(?:置信|描述性)?区间"
    r"|95%\s*CI\b|confidence\s+interval"
    r"|(?:置信|描述性)区间\s*\["
    r"|McNemar|Wilcoxon|置信区间",
    re.I,
)
ZH_TREND_RE = re.compile(
    r"(?:由|从)\s*\d+(?:\.\d+)?%?(?:/\d+)?\s*(?:升至|降至|提至|增至|压低至|减至|跃升至|降为|增为)"
)
EN_TREND_RE = re.compile(
    r"\bfrom\s+\d+(?:\.\d+)?%?(?:/\d+)?\s+to\s+\d+(?:\.\d+)?%?(?:/\d+)?",
    re.I,
)
ZH_RESULT_NUM_RE = re.compile(
    r"百分之[一二三四五六七八九十百零点]{1,6}"
    r"|零点[一二三四五六七八九零]{2,5}"
    r"|[一二三四五六七八九十百千]+(?:点[一二三四五六七八九零]+)?(?:个百分点|兆帕|项通过|项测试)"
    r"|(?:由|从)[一二三四五六七八九十百千万零点]{2,8}[次例组项个窗条份].{0,4}"
    r"(?:减少到|降至|降为|升至|提至|增加到|压低至)[一二三四五六七八九十百千万零点]{1,8}[次例组项个窗条份]"
)
TEST_COUNT_RE = re.compile(
    r"(?:单元|功能|集成|前端|后端)?测试.{0,6}\d+\s*项"
    r"|\d+\s*项(?:单元|功能|集成|前端|后端)?测试"
    r"|\b\d+\s+(?:unit\s+|automated\s+|integration\s+)?tests?\s+passed\b",
    re.I,
)

# 6) 防御性补丁括号、连续说明式开头、逐格报数与无数字基线清单
POST_NOTE_RE = re.compile(r"[。！？]\s*[（(]\s*注\s*[:：]?")
PAREN_RE = re.compile(r"[（(]([^（）()]{6,220})[）)]")
RESTRICT_CUE_RE = re.compile(r"未作|仅限|并非|不得|未涉及|不代表|未校正|不作为|不构成|不可外推|尚未验证|未覆盖|仅用于")
PROTOCOL_CUE_RE = re.compile(r"协议|分母|校正|划分|盲测|留出|重抽样|统计显著|对照|验证|采样|切分|复核规则|离线")
EXPLAIN_OPEN_RE = re.compile(r"^(?:需要说明|值得注意的是|需要强调|必须指出|需说明|应当指出|需要指出|此外[，,]?需要)")

ENUM_CUE_RE = re.compile(r"依次为|分别为|分别达到|对应为|依次|分别")
SETUP_CUE_RE = re.compile(
    r"学习率|批量大小|批量\s*\d+|权重衰减|优化器|随机种子|种子\s*\d+|梯度裁剪|早停|最大叶节点|迭代\s*\d+\s*轮|训练\s*\d+\s*轮"
)
BASELINE_NAMES_RE = re.compile(
    r"随机搜索|网格搜索|邻域搜索|贝叶斯优化|遗传算法|粒子群|NSGA-II|PPO|近端策略优化|"
    r"XGBoost|LightGBM|CatBoost|ExtraTrees|岭回归|随机森林|支持向量机|\bSVM\b|多层感知机|\bMLP\b|"
    r"BiLSTM|CNN-BiLSTM|\bLSTM\b|\bGRU\b|\bTCN\b|Transformer|ResNet|U-?Net|PatchTST|iTransformer",
    re.I,
)
COMPARE_CUE_RE = re.compile(r"比较|对照|对比")

LEVEL2_RESULT_RE = re.compile(r"实验|结果|验证|检验|对比|对照|消融|测试|实例|应用|迁移|性能分析|效果分析")
LEVEL2_METHOD_END_RE = re.compile(r"(?:方法|基础|设计|架构|框架|需求|实现|理论|模型|策略|现状|意义|结构)$")
LEVEL3_RESULT_RE = re.compile(r"实验|结果|验证|检验|对比|对照|消融|测试|实例|应用效果|影响|适用条件|鲁棒性|敏感性")
FINAL_CH_RE = re.compile(
    r"^第\s*(?:\d+|[一二三四五六七八九十百]+)\s*章\s*(?:总结与展望|总结和展望|结论与展望|结论和展望|结论)\s*$"
)
SUMMARY_SEC_RE = re.compile(r"本章小结|小结$")
RESEARCH_SEC_RE = re.compile(r"(?:主要)?研究内容|主要工作")
TOC_LEADER_RE = re.compile(r"[.．·…⋯]{2,}\s*(?:\d+|[IVXLCDM]+)\s*$", re.I)
CAPTION_PROSE_LEAD_RE = re.compile(
    r"^(?:图|表|续表|Fig\.?|Table)\s*(?:[A-Z]|\d+)\s*[.．-]\s*\d+\s*"
    r"(?:显示|给出|汇总|对比|列出|表明|可见|展示|呈现|所示|可知|说明|中|为|是|的|所列|在|以|与|对|按|从|将|揭示|验证"
    r"|shows?|presents?|summarizes?|compares?|lists?|illustrates?|demonstrates?|reports?|gives?|depicts?|displays?)",
    re.I,
)
GENERIC_NUMS = {"0", "1", "2", "3", "4", "5", "0.0", "0.4", "0.5", "1.0", "5%", "10%", "20%", "50%", "95%", "100%"}


@dataclass
class _Para:
    n: int
    text: str
    jc: str
    toc: bool
    math: bool


def normalize_text(text: str) -> str:
    return text.translate(SUP_SUB_MAP)


def _extra_whitelist_re(tokens) -> re.Pattern | None:
    cleaned = [t.strip() for t in tokens if t and t.strip()]
    if not cleaned:
        return None
    escaped = "|".join(re.escape(t) for t in sorted(set(cleaned), key=len, reverse=True))
    return re.compile(rf"(?<![A-Za-z0-9_])(?:{escaped})(?![A-Za-z0-9_])")


def strip_non_data(text: str, extra_whitelist=()) -> tuple[str, list[str]]:
    """剥离结构指代、结构位置条号与模型白名单，返回清洗文本与被剔除项。"""
    removed: list[str] = []

    def _keep(m: re.Match) -> str:
        removed.append(m.group(0).strip())
        return " "

    s = normalize_text(text)
    s = STRUCT_REF_RE.sub(_keep, s)
    s = LIST_MARKER_RE.sub(_keep, s)
    s = MODEL_WHITELIST_RE.sub(_keep, s)
    extra_re = _extra_whitelist_re(extra_whitelist)
    if extra_re is not None:
        s = extra_re.sub(_keep, s)
    return s, removed


def analyze_numbers(text: str, is_english: bool = False, extra_whitelist=()) -> dict:
    """对段落或分区同时计算粗计与净计数字指标。"""
    norm = normalize_text(text)
    raw_tokens = RAW_NUM_RE.findall(norm)
    cleaned, removed = strip_non_data(norm, extra_whitelist=extra_whitelist)
    net_tokens = NET_NUM_RE.findall(cleaned)
    nonspace = len(re.sub(r"\s+", "", cleaned))
    words = len(re.findall(r"[A-Za-z]+(?:[-'][A-Za-z]+)*", cleaned)) if is_english else 0
    density = round(len(net_tokens) / max(nonspace, 1) * 100, 2) if not is_english else 0.0
    return {
        "raw_count": len(raw_tokens),
        "net_count": len(net_tokens),
        "net_tokens": net_tokens,
        "removed": removed,
        "nonspace_chars": nonspace,
        "words": words,
        "per_100": density,
    }


def _is_caption_para(p: _Para) -> bool:
    """结合语法与居中排版判别真实题注，避免把“表 4.3 显示……”或“Table 4.3 shows...”误作题注。"""
    s = p.text.strip()
    if not CAPTION.match(s):
        return False
    if CAPTION_PROSE_LEAD_RE.match(s):
        return False
    if re.search(r"[。！？；]", s):
        return False
    if p.jc == "center" and not s.endswith(".") and len(s) <= 220:
        return True
    return len(s) <= 50 and not re.search(r"[，,：:]", s)


def _is_prose(p: _Para) -> bool:
    s = p.text.strip()
    if not s or p.toc or p.math:
        return False
    if _is_caption_para(p) or CHAPTER.match(s) or SUB.match(s):
        return False
    return True


def _is_toc_para(node: ET.Element, text: str) -> bool:
    pstyle = node.find(W + "pPr/" + W + "pStyle")
    if pstyle is not None:
        sv = (pstyle.get(W + "val") or "").lower()
        if sv.startswith("toc") or "目录" in sv:
            return True
    instr = " ".join(n.text or "" for n in node.iter(W + "instrText"))
    if re.search(r"\bTOC\b|\bPAGEREF\b", instr):
        return True
    if TOC_LEADER_RE.search(text.strip()):
        return True
    return False


def _is_standalone_math(node: ET.Element, text: str) -> bool:
    if node.find(".//" + M + "oMathPara") is not None:
        return True
    if node.find(".//" + M + "oMath") is not None:
        plain = "".join(n.text or "" for n in node.iter(W + "t")).strip()
        if len(re.sub(r"\s+", "", plain)) <= 12:
            return True
    return False


def _extract_doc_elements(path) -> tuple[list[_Para], list[tuple[int, list[list[str]]]]]:
    """从 DOCX 提取顶层段落和表格行小数索引（完全只读）。"""
    paras: list[_Para] = []
    tbl_index: list[tuple[int, list[list[str]]]] = []
    with ZipFile(path) as archive:
        root = read_xml(archive, "word/document.xml")
        styles = Styles(archive)
    body = root.find(W + "body")
    if body is None:
        return paras, tbl_index

    idx = 0
    for child in body:
        if child.tag == W + "p":
            idx += 1
            txt = content(child).strip()
            jc = styles.get(child, "jc") or "left"
            paras.append(_Para(idx, txt, jc, _is_toc_para(child, txt), _is_standalone_math(child, txt)))
        elif child.tag == W + "tbl":
            idx += 1
            rows_decs: list[list[str]] = []
            for tr in child.findall(W + "tr"):
                row_txt = " ".join(content(tc) for tc in tr.findall(W + "tc"))
                decs = re.findall(r"[+−-]?\d+\.\d+%?", normalize_text(row_txt))
                if len(set(decs)) >= 3:
                    rows_decs.append(decs)
            if rows_decs:
                tbl_index.append((idx, rows_decs))
        elif child.tag == W + "sdt":
            sdt_pr = child.find(W + "sdtPr")
            sdt_is_toc = (
                sdt_pr is not None
                and any("table of contents" in (n.get(W + "val") or "").lower()
                        or "toc" in (n.get(W + "val") or "").lower()
                        for n in sdt_pr.iter())
            )
            for p_node in child.findall(".//" + W + "p"):
                idx += 1
                txt = content(p_node).strip()
                jc = styles.get(p_node, "jc") or "left"
                paras.append(
                    _Para(idx, txt, jc, sdt_is_toc or _is_toc_para(p_node, txt), _is_standalone_math(p_node, txt))
                )
    return paras, tbl_index


def _find_marks(paras: list[_Para]) -> dict[str, int]:
    """定位摘要、Abstract、目录、正文第一章与参考文献的列表下标（0-based）。"""
    marks: dict[str, int] = {}
    for i, p in enumerate(paras):
        if p.toc:
            continue
        label = compact(p.text)
        if label in ("摘要", "中文摘要") and "摘要" not in marks:
            marks["摘要"] = i
        elif label in ("abstract", "英文摘要") and "Abstract" not in marks:
            marks["Abstract"] = i
        elif label == "目录" and "目录" not in marks:
            marks["目录"] = i
        elif CHAPTER.match(p.text.strip()) and "正文" not in marks:
            # 跳过位于目录前的误命中（仅当尚未见到目录但后面确实有目录时不误锁）
            if "目录" in marks or i > 3:
                marks["正文"] = i
        elif label == "参考文献" and "正文" in marks and "参考文献" not in marks:
            marks["参考文献"] = i
    # 兜底：若存在目录但之前已把前置假标题记作正文，修正为目录后的首个章标题
    if "目录" in marks and "正文" in marks and marks["正文"] < marks["目录"]:
        del marks["正文"]
        for i in range(marks["目录"] + 1, len(paras)):
            if not paras[i].toc and CHAPTER.match(paras[i].text.strip()):
                marks["正文"] = i
                break
        if "正文" in marks:
            marks.pop("参考文献", None)
            for i in range(marks["正文"] + 1, len(paras)):
                if not paras[i].toc and compact(paras[i].text) == "参考文献":
                    marks["参考文献"] = i
                    break
    return marks


def parse_zones(paras: list[_Para]) -> tuple[dict, list[tuple[str, str]], dict[str, int]]:
    """按真实标题配对解析叙事区与实验区；二级节确立父分区，三级及以下子节继承父分区。"""
    marks = _find_marks(paras)
    unparsed: list[tuple[str, str]] = []
    zones: dict = {
        "zh_abstract": [],
        "en_abstract": [],
        "research_content": [],
        "final_chapter": [],
        "chapter_intros": [],
        "chapter_summaries": [],
        "method_paras": [],
        "result_paras": [],
        "result_sections": [],
    }

    # 1) 中英文摘要
    for key, start_k, stop_k in (
        ("zh_abstract", "摘要", "Abstract"),
        ("en_abstract", "Abstract", "目录"),
    ):
        if start_k not in marks:
            unparsed.append((key, f"未定位到「{start_k}」标题"))
            continue
        a = marks[start_k]
        b = marks.get(stop_k, marks.get("正文", len(paras)))
        if b <= a:
            unparsed.append((key, f"标题起止异常（索引 {a}..{b}）"))
            continue
        cand = [
            p for p in paras[a + 1 : b]
            if _is_prose(p) and not re.match(r"关\s*[键健]\s*词|key\s*words?", p.text.strip(), re.I)
        ]
        if not cand:
            unparsed.append((key, f"段 {paras[a].n} 后未提取到正文段落"))
        zones[key] = cand

    # 2) 正文章节（严格截尾于参考文献之前）
    body_start = marks.get("正文")
    ref_start = marks.get("参考文献")
    if body_start is None:
        unparsed.append(("body", "未定位到有效正文起始章"))
        return zones, unparsed, marks
    if ref_start is None:
        unparsed.append(("references", "未定位到「参考文献」截尾标题"))
        ref_start = len(paras)
    if body_start >= ref_start:
        unparsed.append(("body", "正文起始位于参考文献之后"))
        return zones, unparsed, marks

    body_ps = [p for p in paras[body_start:ref_start] if not p.toc]
    ch_indices = [i for i, p in enumerate(body_ps) if CHAPTER.match(p.text.strip())]
    if not ch_indices:
        unparsed.append(("chapters", "正文内未识别到章标题"))
        return zones, unparsed, marks

    chapters = []
    for idx, pos in enumerate(ch_indices):
        nxt = ch_indices[idx + 1] if idx + 1 < len(ch_indices) else len(body_ps)
        chapters.append((body_ps[pos], body_ps[pos + 1 : nxt]))

    # 识别最后一个总结与展望/结论章（不硬编码章号）
    final_idx = None
    for idx in range(len(chapters) - 1, -1, -1):
        if FINAL_CH_RE.match(chapters[idx][0].text.strip()):
            final_idx = idx
            break
    if final_idx is None:
        unparsed.append(("final_chapter", "未识别到「总结与展望 / 结论与展望 / 结论」终章标题"))
    else:
        f_head, f_body = chapters[final_idx]
        f_prose = [p for p in f_body if _is_prose(p)]
        if not f_prose:
            unparsed.append(("final_chapter", f"终章 段 {f_head.n} 仅有标题无正文"))
        zones["final_chapter"] = f_prose

    # 遍历非终章：二级节确立父分区，三级及以下子节继承父分区，并核查空小结
    seen_res_secs: set[str] = set()
    summary_heads: list[list] = []
    for idx, (ch_head, ch_body) in enumerate(chapters):
        if idx == final_idx:
            continue
        ch_m = CHAPTER.match(ch_head.text.strip())
        ch_tag = ch_m.group(1) if ch_m else str(idx + 1)
        is_ch1 = ch_tag in ("1", "一")
        parent_sec = "intro"
        cur_sec = "intro"
        cur_sec_title = ch_head.text.strip()
        research_prefix = ""

        for p in ch_body:
            s = p.text.strip()
            sec_m = SUB.match(s)
            if sec_m and len(s) <= 80 and not re.search(r"[。！？；]$", s):
                sec_code = sec_m.group(1)
                level = sec_code.count(".") + 1
                cur_sec_title = s
                if is_ch1 and RESEARCH_SEC_RE.search(s):
                    research_prefix = sec_code
                    cur_sec = "research_content"
                    if level == 2:
                        parent_sec = "research_content"
                else:
                    if research_prefix and not sec_code.startswith(research_prefix + "."):
                        research_prefix = ""
                    if research_prefix and sec_code.startswith(research_prefix + "."):
                        cur_sec = "research_content"
                    elif SUMMARY_SEC_RE.search(s):
                        cur_sec = "summary"
                        summary_heads.append([ch_tag, p.n, 0])
                        if level == 2:
                            parent_sec = "summary"
                    elif level == 2:
                        if sec_code.endswith(".1") and ("引言" in s or "概述" in s or "背景" in s):
                            parent_sec = "intro"
                        elif LEVEL2_RESULT_RE.search(s) and not LEVEL2_METHOD_END_RE.search(s):
                            parent_sec = "results"
                        else:
                            parent_sec = "methods"
                        cur_sec = parent_sec
                    else:
                        if parent_sec == "results":
                            cur_sec = "results"
                        elif LEVEL3_RESULT_RE.search(s) and not LEVEL2_METHOD_END_RE.search(s):
                            cur_sec = "results"
                        else:
                            cur_sec = parent_sec if parent_sec in ("methods", "intro") else "methods"
                if cur_sec == "results" and cur_sec_title not in seen_res_secs:
                    seen_res_secs.add(cur_sec_title)
                    zones["result_sections"].append(cur_sec_title)
                continue
            if not _is_prose(p):
                continue
            if cur_sec == "research_content":
                zones["research_content"].append(p)
            elif cur_sec == "intro":
                zones["chapter_intros"].append((ch_tag, p))
            elif cur_sec == "summary":
                zones["chapter_summaries"].append((ch_tag, p))
                if summary_heads and summary_heads[-1][0] == ch_tag:
                    summary_heads[-1][2] += 1
            elif cur_sec == "results":
                zones["result_paras"].append((ch_tag, cur_sec_title, p))
            else:
                zones["method_paras"].append((ch_tag, cur_sec_title, p))

    if not zones["research_content"]:
        unparsed.append(("research_content", "第 1 章未定位到「主要研究内容 / 主要工作」段落"))
    empty_sums = [f"第{ch}章 段 {pn}" for ch, pn, cnt in summary_heads if cnt == 0]
    if empty_sums:
        unparsed.append(("chapter_summaries", f"已定位本章小结但正文为空：{'; '.join(empty_sums[:4])}"))
    return zones, unparsed, marks


def _table_decimals_near(tbl_index: list[tuple[int, list[list[str]]]], para_n: int, gap: int = 12) -> list[list[str]]:
    out: list[list[str]] = []
    for tbl_n, rows_decs in tbl_index:
        if abs(para_n - tbl_n) <= gap:
            out.extend(rows_decs)
    return out


def check_style(path, items, strict: bool = False, degree: str = "prof-master", extra_whitelist=()) -> dict:
    """运行只读学术文风检查并写入 items，返回统计摘要字典。"""
    paras, tbl_index = _extract_doc_elements(path)
    zones, unparsed, marks = parse_zones(paras)
    lvl = "WARN" if strict else "INFO"

    is_doctor = RULES["degrees"].get(degree, {}).get("level") == "博士"
    abs_net_limit = 6 if is_doctor else 3
    abs_density_limit = 0.35

    for zone_name, reason in unparsed:
        issue(items, lvl, "STYLE_UNPARSED", f"分区 {zone_name}", f"{reason}，无法判定，请人工核对")

    stats: dict = {
        "strict": strict,
        "degree": degree,
        "unparsed": [z for z, _ in unparsed],
        "zone_counts": {k: len(zones[k]) for k in (
            "zh_abstract", "en_abstract", "research_content", "final_chapter",
            "chapter_intros", "chapter_summaries", "method_paras", "result_paras",
        )},
        "result_sections": zones["result_sections"],
    }

    # 1) 中英文摘要负载检查
    if zones["zh_abstract"]:
        zh_text = "\n".join(p.text for p in zones["zh_abstract"])
        zh_m = analyze_numbers(zh_text, is_english=False, extra_whitelist=extra_whitelist)
        stats["zh_abstract"] = {k: zh_m[k] for k in ("raw_count", "net_count", "nonspace_chars", "per_100")}
        reasons = []
        if zh_m["net_count"] > abs_net_limit or zh_m["per_100"] > abs_density_limit:
            reasons.append(
                f"净计 {zh_m['net_count']}（每百字符 {zh_m['per_100']}，粗计 {zh_m['raw_count']}），样本 {zh_m['net_tokens'][:8]}"
            )
        if PVAL_CI_RE.search(normalize_text(zh_text)):
            reasons.append("含显著性检验值或置信区间")
        if len(ZH_TREND_RE.findall(normalize_text(zh_text))) >= 2:
            reasons.append("含连续多组数值升降罗列")
        if TEST_COUNT_RE.search(normalize_text(zh_text)):
            reasons.append("含测试通过项数")
        if reasons:
            loc = f"中文摘要 段 {zones['zh_abstract'][0].n}–{zones['zh_abstract'][-1].n}"
            issue(items, lvl, "STYLE_ABSTRACT", loc, "；".join(reasons) + "。建议将详细实验数据迁回正文实验章")

    if zones["en_abstract"]:
        en_text = "\n".join(p.text for p in zones["en_abstract"])
        en_m = analyze_numbers(en_text, is_english=True, extra_whitelist=extra_whitelist)
        stats["en_abstract"] = {k: en_m[k] for k in ("raw_count", "net_count", "words")}
        reasons = []
        if en_m["net_count"] > abs_net_limit:
            reasons.append(f"英文摘要净计 {en_m['net_count']}（粗计 {en_m['raw_count']}），样本 {en_m['net_tokens'][:8]}")
        if PVAL_CI_RE.search(normalize_text(en_text)):
            reasons.append("含 p 值或置信区间")
        if len(EN_TREND_RE.findall(normalize_text(en_text))) >= 2:
            reasons.append("含连续多组 from X to Y 数值串")
        if TEST_COUNT_RE.search(normalize_text(en_text)):
            reasons.append("含测试通过项数")
        if reasons:
            loc = f"英文摘要 段 {zones['en_abstract'][0].n}–{zones['en_abstract'][-1].n}"
            issue(items, lvl, "STYLE_ABSTRACT", loc, "；".join(reasons) + "。建议与中文摘要逐项回译精炼")

    # 2) 终章（总结与展望）与研究内容/章首/小结负载检查
    if zones["final_chapter"]:
        fin_text = "\n".join(p.text for p in zones["final_chapter"])
        fin_m = analyze_numbers(fin_text, is_english=False, extra_whitelist=extra_whitelist)
        stats["final_chapter"] = {k: fin_m[k] for k in ("raw_count", "net_count", "nonspace_chars", "per_100")}
        zh_num_hits = ZH_RESULT_NUM_RE.findall(fin_text)
        reasons = []
        if fin_m["net_count"] > 0:
            reasons.append(
                f"终章净计 {fin_m['net_count']}（每百字符 {fin_m['per_100']}，粗计 {fin_m['raw_count']}），样本 {fin_m['net_tokens'][:8]}"
            )
        if PVAL_CI_RE.search(normalize_text(fin_text)):
            reasons.append("含显著性检验串")
        if TEST_COUNT_RE.search(normalize_text(fin_text)):
            reasons.append("含测试通过项数")
        if zh_num_hits:
            reasons.append(f"疑似中文数词复述成绩 {zh_num_hits[:4]}")
        if reasons:
            fin_lvl = "WARN" if (strict or fin_m["net_count"] > 2 or fin_m["per_100"] > 0.15) else "INFO"
            loc = f"终章 段 {zones['final_chapter'][0].n}–{zones['final_chapter'][-1].n}"
            issue(items, fin_lvl, "STYLE_CONCLUSION", loc, "；".join(reasons) + "。终章应凝练认识与可检验展望")

    for zone_label, p_list in (
        ("主要研究内容", [("1", p) for p in zones["research_content"]]),
        ("章首引言", zones["chapter_intros"]),
        ("本章小结", zones["chapter_summaries"]),
    ):
        for ch_tag, p in p_list:
            m = analyze_numbers(p.text, is_english=False, extra_whitelist=extra_whitelist)
            bad = []
            if m["net_count"] >= 4:
                bad.append(f"单段净计 {m['net_count']}（{m['net_tokens'][:6]}）")
            if PVAL_CI_RE.search(normalize_text(p.text)):
                bad.append("含检验值/区间")
            if TEST_COUNT_RE.search(normalize_text(p.text)):
                bad.append("含测试通过项数")
            if bad:
                issue(
                    items, lvl, "STYLE_CONCLUSION",
                    f"第{ch_tag}章 {zone_label} 段 {p.n}",
                    "；".join(bad) + "。请将详细定量比较留在本章实验节",
                )

    # 3) 防御性补丁括号与连续说明式开头（扫描正文至参考文献之前）
    body_start = marks.get("正文", 0)
    ref_start = marks.get("参考文献", len(paras))
    prose_body = [p for p in paras[body_start:ref_start] if _is_prose(p)]
    explain_streak: list[_Para] = []
    for p in prose_body:
        s = p.text.strip()
        if POST_NOTE_RE.search(s):
            issue(
                items, lvl, "STYLE_DEFENSIVE", f"段 {p.n}",
                "句号后附加“（注：…）”补丁括号，建议迁至本节实验设置、表注或章末集中讨论段",
            )
        else:
            for pm in PAREN_RE.finditer(s):
                inner = pm.group(1)
                if RESTRICT_CUE_RE.search(inner) and PROTOCOL_CUE_RE.search(inner):
                    issue(
                        items, lvl, "STYLE_DEFENSIVE", f"段 {p.n}",
                        f"括号内夹带协议/免责限定“（{inner[:40]}）”，建议归入实验设置或章末讨论",
                    )
                    break
        if EXPLAIN_OPEN_RE.search(s):
            explain_streak.append(p)
        else:
            if len(explain_streak) >= 3:
                issue(
                    items, "INFO", "STYLE_DEFENSIVE",
                    f"段 {explain_streak[0].n}–{explain_streak[-1].n}",
                    f"连续 {len(explain_streak)} 段以说明/提醒式句首开头，建议重组自然论证衔接",
                )
            explain_streak = []
    if len(explain_streak) >= 3:
        issue(
            items, "INFO", "STYLE_DEFENSIVE",
            f"段 {explain_streak[0].n}–{explain_streak[-1].n}",
            f"连续 {len(explain_streak)} 段以说明/提醒式句首开头，建议重组自然论证衔接",
        )

    # 4) 逐格报数检查（覆盖全部实验/结果父节及其子节）
    result_nontrivial: set[str] = set()
    for ch_tag, _sec_title, p in zones["result_paras"]:
        s = normalize_text(p.text.strip())
        m_all = analyze_numbers(s, extra_whitelist=extra_whitelist)
        for tok in m_all["net_tokens"]:
            if ("." in tok or "%" in tok) and tok not in GENERIC_NUMS:
                result_nontrivial.add(tok)
        table_hit = False
        for row_decs in _table_decimals_near(tbl_index, p.n):
            matched_pos = []
            seen_d = set()
            cursor = 0
            for d in row_decs:
                if d in seen_d:
                    continue
                idx_pos = s.find(d, cursor)
                if idx_pos != -1:
                    seen_d.add(d)
                    matched_pos.append(d)
                    cursor = idx_pos + len(d)
            if (len(matched_pos) >= 3 and ENUM_CUE_RE.search(s)) or len(matched_pos) >= 4:
                issue(
                    items, lvl, "STYLE_TABLE_READOUT", f"第{ch_tag}章 段 {p.n}",
                    f"疑似按序复述相邻表格同行小数 {matched_pos[:5]}，建议改写为总判断+分层/机理解释",
                )
                table_hit = True
                break
        if table_hit or SETUP_CUE_RE.search(s):
            continue
        for sent in re.split(r"[。！？]", s):
            if not sent.strip():
                continue
            ms = analyze_numbers(sent, extra_whitelist=extra_whitelist)
            if ms["net_count"] >= 6 and ENUM_CUE_RE.search(sent):
                issue(
                    items, "INFO", "STYLE_TABLE_READOUT", f"第{ch_tag}章 段 {p.n}",
                    f"单句含 {ms['net_count']} 个净数字且使用枚举连接词（{ms['net_tokens'][:6]}），请核查是否为逐格报数",
                )
                break

    # 5) 跨区重复报数 & 绪论无数字基线清单检查
    for label, p_list in (
        ("中文摘要", zones["zh_abstract"]),
        ("终章", zones["final_chapter"]),
        ("章末小结", [p for _, p in zones["chapter_summaries"]]),
    ):
        if not p_list:
            continue
        joined = "\n".join(p.text for p in p_list)
        toks = {
            t for t in analyze_numbers(joined, extra_whitelist=extra_whitelist)["net_tokens"]
            if ("." in t or "%" in t) and t not in GENERIC_NUMS
        }
        overlap = sorted(toks & result_nontrivial)
        if len(overlap) >= 3:
            issue(
                items, lvl, "STYLE_REPEAT_OR_LIST",
                f"{label} 段 {p_list[0].n}–{p_list[-1].n}",
                f"与正文结果段重复 {len(overlap)} 项非通用数值 {overlap[:6]}，请核查是否跨区重复成绩单",
            )

    for p in zones["research_content"]:
        for sent in re.split(r"[。！？]", p.text):
            names = list(dict.fromkeys(m.group(0) for m in BASELINE_NAMES_RE.finditer(sent)))
            if len(names) >= 4 and COMPARE_CUE_RE.search(sent):
                issue(
                    items, lvl, "STYLE_REPEAT_OR_LIST", f"研究内容 段 {p.n}",
                    f"单句罗列 {len(names)} 种对照/基线方法 {names[:6]}，建议在绪论突出核心困难与设计思路",
                )
                break

    return stats
