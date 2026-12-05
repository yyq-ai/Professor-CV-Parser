"""Phase 2：章节识别与内容归属。

输入：Phase 1 的 01_raw.json（页 → 块 → 行 → span）
输出：02_sections.json（章节 + 内容引用 + 未归属内容）

三条设计原则（都由 Phase 1 的实际数据决定）：

1. **按行扫描，不按块归属**
   实测 `p1 blk2` 一个块里有 10 行 —— 前 9 行是 Basic Information 的字段，
   第 10 行才是 Work Experience 标题。所以块的边界不等于章节边界，
   必须切到行，并把同一块里属于同一章节的连续行合并成"块碎片"。

2. **只记录引用，不复制 span**
   内容存 `(page, block, line_start, line_end)` + 拼好的文本。
   Phase 3 需要样式（哪段加粗是作者、哪段斜体是期刊）时，
   用 `(page, block)` 回查 01_raw.json 即可，避免两份数据不一致。

3. **认不出的内容一律保留**
   页脚、封面标题、第一个章节之前的内容，全部进 `unassigned` 并带 `reason`。
   宁可让人看到"这条没归类"，也不能静默丢掉。
"""

import collections
from datetime import datetime

from .config import (
    DOCUMENT_TITLE_MIN_SIZE,
    EXPECTED_SECTIONS,
    FOOTER_PREFIX,
    HEADER_COLOR,
    HEADER_MIN_SIZE,
    SECTION_ALIASES,
    SECTIONS_RULE_VERSION,
    SUBSECTION_MAX_LEN,
)
from .layout import line_text

# 加粗标志位：PyMuPDF 的 flags 是位掩码，第 5 位（值 16）表示 bold
_BOLD = 16


def normalize_title(text: str) -> str:
    """把标题归一化成可以互相比较的键。

    输入：原始标题，如 "Funding & Project"、"Research Projects"
    输出：小写、无空格、& 换成 and 的键，如 "fundingandproject"

    为什么需要：PDF 里的标题可能有多余空格、大小写差异，
    直接字符串比较很容易漏。"&" 和 "and" 混用也要统一。
    只用于**对账**，不用于改写输出里的 title。
    """
    text = text.strip().lower().replace("&", "and")
    text = "".join(text.split())  # 去掉所有空白（含全角空格）
    return text.rstrip(":")


# 规范标题 → section_type。用 EXPECTED_SECTIONS 生成，避免两处维护。
_CANONICAL = {normalize_title(title): stype for title, stype in EXPECTED_SECTIONS}


def heading_candidate(line: dict):
    """判断这一行是不是"大字号加粗"的标题候选。

    输入：line dict
    输出：命中的 span（dict）或 None

    判据：size >= HEADER_MIN_SIZE 且 flags & 16（加粗）。
    不用颜色做必要条件 —— 颜色是这份 PDF 的样式选择，换版可能变；
    加粗 + 字号是排版语义，更稳定。颜色只用于事后校验。
    """
    for span in line["spans"]:
        if span["size"] >= HEADER_MIN_SIZE and span["flags"] & _BOLD:
            return span
    return None


def classify_heading(line: dict, text: str) -> dict | None:
    """给一行标题分类。

    输入：line dict + 该行文本
    输出：None（不是标题）、或 dict：
        {"kind": "section"|"document_title", "title", "section_type", "status", "span"}

    三种结果：
        whitelist        命中 EXPECTED_SECTIONS，类型确定
        alias            命中别名表（如 "Research Projects"），类型确定但记为 alias
        unknown_heading  白名单外的大号加粗行 —— **仍然开新章节**，标 unknown
        document_title   字号 >= 20 且不在白名单：认为是封面大标题，不开章节
    """
    span = heading_candidate(line)
    if span is None:
        return None

    key = normalize_title(text)

    if key in _CANONICAL:
        return {"kind": "section", "title": text,
                "section_type": _CANONICAL[key], "status": "whitelist", "span": span}

    if key in SECTION_ALIASES:
        return {"kind": "section", "title": text,
                "section_type": SECTION_ALIASES[key], "status": "alias", "span": span}

    max_size = max((s["size"] for s in line["spans"]), default=0.0)
    if max_size >= DOCUMENT_TITLE_MIN_SIZE:
        return {"kind": "document_title", "title": text, "span": span}

    # 认不出的标题：照样开章节，交给人工确认类型，内容不会丢
    return {"kind": "section", "title": text,
            "section_type": "unknown", "status": "unknown_heading", "span": span}


def is_subsection(line: dict, text: str) -> bool:
    """判断一行是不是章节内的二级标题（如 "Edited Book:"）。

    判据（四条同时满足）：
        1. 整行加粗 —— 正文里的 "Name:" 只是字段名，同一行还有非加粗内容
        2. 行尾是冒号
        3. 首字符是大写字母 —— 排除 Students 里的 "⋆PhD Students:"（首字符是 ⋆）
        4. 长度 < SUBSECTION_MAX_LEN —— 排除长句子

    实测命中 Publications 的 6 个子标题；Students 的 3 个 "⋆…:" 被第 1、3 条排除。
    """
    if len(text) >= SUBSECTION_MAX_LEN or not text.endswith(":") or not text[:1].isupper():
        return False
    bold_spans = [s for s in line["spans"] if s["text"].strip()]
    if not bold_spans:
        return False
    return all(span["flags"] & _BOLD for span in bold_spans)


def build_sections(raw: dict, source_label: str = "output/01_raw.json") -> dict:
    """把 01_raw 的 dict 转成 02_sections 的 dict。

    输入：raw —— Phase 1 的输出（必须是已解析的 dict，不是路径）
    输出：可直接 json.dump 的 dict

    为什么不接收文件路径：测试要能直接喂人造数据（比如"标题和正文共块"的假页面），
    不必依赖真实 PDF。读写文件的职责留给 CLI。
    """
    sections: list[dict] = []
    unassigned: list[dict] = []
    current = None

    counters = {"lines_total": 0, "lines_empty": 0, "lines_heading": 0,
                "lines_content": 0, "lines_unassigned": 0}
    diagnostics = {"whitelist_missing": [], "unknown_headings": [], "alias_matches": [],
                   "style_warnings": [], "empty_sections": [], "duplicate_headings": []}
    seen_types = collections.Counter()
    seen_titles = collections.Counter()

    for page in raw["pages"]:
        for block in page["blocks"]:
            for line in block["lines"]:
                counters["lines_total"] += 1
                text = line_text(line)

                # 空行：不产生内容，但计入总数，保证对账公式成立
                if line.get("empty") or not text:
                    counters["lines_empty"] += 1
                    continue

                ref = (page["page"], block["block"], line["line"])

                # ---- 1) 页脚 ----
                if text.startswith(FOOTER_PREFIX):
                    _add_unassigned(unassigned, ref, text, "footer")
                    counters["lines_unassigned"] += 1
                    continue

                # ---- 2) 标题 ----
                head = classify_heading(line, text)
                if head and head["kind"] == "document_title":
                    _add_unassigned(unassigned, ref, text, "document_title")
                    counters["lines_unassigned"] += 1
                    continue
                if head:
                    _close_subsection(current)
                    current = _start_section(head, ref, len(sections) + 1)
                    sections.append(current)
                    counters["lines_heading"] += 1
                    seen_types[head["section_type"]] += 1
                    seen_titles[head["title"]] += 1
                    _note_heading(diagnostics, head, ref)
                    continue

                # ---- 3) 第一个标题之前的内容 ----
                if current is None:
                    _add_unassigned(unassigned, ref, text, "before_first_section")
                    counters["lines_unassigned"] += 1
                    continue

                # ---- 4) 普通内容 ----
                if is_subsection(line, text):
                    _close_subsection(current)
                    _open_subsection(current, text, ref)
                _append_content(current, ref, text)
                counters["lines_content"] += 1
                if current["_open_sub"] is not None:
                    current["_open_sub"]["line_count"] += 1

    # ---- 收尾：关闭未完成的子标题、算统计、去内部字段 ----
    for section in sections:
        _close_subsection(section)
        _finalize_section(section)

    _fill_diagnostics(diagnostics, sections, seen_types, seen_titles, unassigned)

    return {
        "meta": {
            "phase": 2,
            "source": source_label,
            "source_sha256": raw.get("meta", {}).get("source_sha256", ""),
            "source_pages": raw.get("meta", {}).get("page_count", 0),
            "rule_version": SECTIONS_RULE_VERSION,
            # 约定：所有 range 的 start 与 end 都是**闭区间**（两端都包含）
            "range_semantics": "inclusive",
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "stats": {
                "sections": len(sections),
                "subsections": sum(len(s["subsections"]) for s in sections),
                "lines_total": counters["lines_total"],
                "lines_heading": counters["lines_heading"],
                "lines_content": counters["lines_content"],
                "lines_unassigned": counters["lines_unassigned"],
                "lines_empty": counters["lines_empty"],
                "unassigned_by_reason": dict(collections.Counter(u["reason"] for u in unassigned)),
            },
            "diagnostics": diagnostics,
        },
        "sections": sections,
        "unassigned": unassigned,
    }


# ---------------- 内部工具 ----------------

def _start_section(head: dict, ref: tuple, index: int) -> dict:
    """开一个新章节。

    下划线开头的键是内部状态（当前碎片、最后一行位置、打开的子标题），
    最后会被 _finalize_section 删掉，不会出现在 JSON 里。
    """
    return {
        "section_id": f"S{index:02d}",
        "title": head["title"],
        "section_type": head["section_type"],
        "level": 1,
        "recognition_status": head["status"],
        "heading": {"page": ref[0], "block": ref[1], "line": ref[2], "text": head["title"]},
        "start_page": ref[0],
        "end_page": ref[0],
        "content": [],
        "subsections": [],
        "_frag": None,
        "_last_ref": ref,
        "_open_sub": None,
    }


def _append_content(section: dict, ref: tuple, text: str) -> None:
    """把一行内容追加到章节的"块碎片"里。

    同一页 + 同一块 + 行号连续 → 扩展上一条碎片；
    否则新开一条。这样 `p1 blk2` 会正确拆成 Basic Information 的 0–8 行
    和 Work Experience 的标题行（标题行进 heading，不进 content）。
    """
    page, block, line_no = ref
    frag = section["_frag"]

    if (frag and frag["page"] == page and frag["block"] == block
            and frag["line_end"] == line_no - 1):
        frag["line_end"] = line_no
        frag["text"] = frag["text"] + "\n" + text
    else:
        frag = {"page": page, "block": block, "line_start": line_no,
                "line_end": line_no, "text": text}
        section["content"].append(frag)
        section["_frag"] = frag

    section["_last_ref"] = ref


def _open_subsection(section: dict, title: str, ref: tuple) -> None:
    """记录一个二级标题的位置（不切分内容）。"""
    sub = {
        "subsection_id": f"{section['section_id']}.{len(section['subsections']) + 1}",
        "title": title.rstrip(":"),
        "start": {"page": ref[0], "block": ref[1], "line": ref[2]},
        "end": None,
        "line_count": 0,
    }
    section["subsections"].append(sub)
    section["_open_sub"] = sub


def _close_subsection(section: dict | None) -> None:
    """关闭当前子标题，把结束位置定为"最后一个内容行"。"""
    if not section or section["_open_sub"] is None:
        return
    last = section["_last_ref"]
    section["_open_sub"]["end"] = {"page": last[0], "block": last[1], "line": last[2]}
    section["_open_sub"] = None


def _finalize_section(section: dict) -> None:
    """算统计字段、补子标题的碎片范围、清掉内部状态。"""
    content = section["content"]
    section["fragment_count"] = len(content)
    section["block_count"] = len({(f["page"], f["block"]) for f in content})
    section["line_count"] = sum(f["line_end"] - f["line_start"] + 1 for f in content)
    section["char_count"] = sum(len(f["text"].replace("\n", "")) for f in content)
    section["end_page"] = section["_last_ref"][0]
    if content:
        section["end"] = {"page": section["_last_ref"][0],
                          "block": section["_last_ref"][1],
                          "line": section["_last_ref"][2]}
    else:
        # 空章节：结束位置就是标题行本身
        h = section["heading"]
        section["end"] = {"page": h["page"], "block": h["block"], "line": h["line"]}

    # 子标题 → 它覆盖了哪些碎片（供 Phase 3 直接切片，不用自己推）
    for sub in section["subsections"]:
        sub["fragment_ranges"] = _fragment_ranges(content, sub["start"], sub["end"])

    for key in ("_frag", "_last_ref", "_open_sub"):
        section.pop(key, None)


def _fragment_ranges(content: list[dict], start: dict, end: dict) -> list[dict]:
    """算出子标题覆盖的碎片区间。

    输入：
        content —— 章节的碎片列表（按文档顺序）
        start/end —— 子标题的起止位置 {page, block, line}
    输出：区间列表，形如
        [{"fragment_start": 0, "fragment_end": 3,
          "start": {page, block, line}, "end": {page, block, line}}]
        **两端都包含**：fragment_start 与 fragment_end 指向的碎片都算在内。

    为什么返回列表而不是单个对象：
        将来若出现"子标题与条目同块"或中间夹了别的内容，一个子标题可能对应
        多段不连续的碎片，列表能容纳这种情况；当前数据只有一段。
    """
    first = _fragment_index(content, start)
    last = _fragment_index(content, end)
    if first is None or last is None or last < first:
        return []
    return [{
        "fragment_start": first,
        "fragment_end": last,
        "start": {"page": start["page"], "block": start["block"], "line": start["line"]},
        "end": {"page": end["page"], "block": end["block"], "line": end["line"]},
    }]


def _fragment_index(content: list[dict], ref: dict) -> int | None:
    """找出某个 (page, block, line) 落在第几个碎片里。

    「标题与正文同块」时，line 用来在块内定位到具体碎片 —— 这就是
    Phase 2 碎片保留 line_start/line_end 的意义。
    """
    for index, frag in enumerate(content):
        if (frag["page"] == ref["page"] and frag["block"] == ref["block"]
                and frag["line_start"] <= ref["line"] <= frag["line_end"]):
            return index
    return None


def _add_unassigned(bucket: list, ref: tuple, text: str, reason: str) -> None:
    """记录一条未归属内容（页脚 / 封面标题 / 首章之前的内容）。"""
    bucket.append({"page": ref[0], "block": ref[1], "line_start": ref[2],
                   "line_end": ref[2], "text": text, "reason": reason})


def _note_heading(diagnostics: dict, head: dict, ref: tuple) -> None:
    """记录标题相关的诊断信息（未知标题、别名命中、样式不符）。"""
    if head["status"] == "unknown_heading":
        diagnostics["unknown_headings"].append(
            {"page": ref[0], "block": ref[1], "line": ref[2], "text": head["title"]})
    if head["status"] == "alias":
        diagnostics["alias_matches"].append(
            {"page": ref[0], "text": head["title"], "section_type": head["section_type"]})
    if head["span"]["color"] != HEADER_COLOR:
        diagnostics["style_warnings"].append(
            {"page": ref[0], "text": head["title"], "color": head["span"]["color"],
             "expected": HEADER_COLOR})


def _fill_diagnostics(diagnostics: dict, sections: list, seen_types, seen_titles,
                      unassigned: list) -> None:
    """补齐需要全局信息才能判断的诊断项。"""
    found = set(seen_types)
    diagnostics["whitelist_missing"] = [
        title for title, stype in EXPECTED_SECTIONS if stype not in found
    ]
    diagnostics["empty_sections"] = [
        s["section_id"] for s in sections if s["line_count"] == 0
    ]
    diagnostics["duplicate_headings"] = [
        title for title, count in seen_titles.items() if count > 1
    ]


def summarize(result: dict) -> list[str]:
    """把结果整理成适合命令行打印的文本行。"""
    meta = result["meta"]
    stats = meta["stats"]
    lines = [f"识别章节 {stats['sections']} 个，子标题 {stats['subsections']} 个",
             f"{'ID':<5}{'标题':<28}{'页':<10}{'行':>6}{'碎片':>6}  状态"]
    for section in result["sections"]:
        pages = (f"p{section['start_page']}"
                 if section["start_page"] == section["end_page"]
                 else f"p{section['start_page']}-{section['end_page']}")
        lines.append(
            f"{section['section_id']:<5}{section['title']:<28}{pages:<10}"
            f"{section['line_count']:>6}{section['fragment_count']:>6}  {section['recognition_status']}"
        )
    by_reason = stats["unassigned_by_reason"]
    if by_reason:
        detail = "、".join(f"{reason} {count}" for reason, count in sorted(by_reason.items()))
        lines.append(f"未归属 {stats['lines_unassigned']} 行（{detail}）")
    return lines
