"""通用切条：把章节内容按"起始规则"切成候选条目。

职责边界（很重要）：
    这里**只负责切**：判断"哪一行开始一条新记录、哪些行是它的续行"。
    它不认识作者、标题、期刊 —— 那些是 parsers/ 的事。

为什么策略放在 config 而不是写死在这里：
    章节格式是"某份 CV 的写法"，不是通用规律。本模块只实现三种**通用的
    起始形态**（numbered / bullet / keyvalue），具体哪个章节用哪种，
    由 config.SECTION_ITEM_RULES 决定。换一份 CV 只改配置。

三种 kind：
    numbered  以编号开头（`1. `），可选择要求编号连续（防"假编号"）
    bullet    以项目符号开头（`⋆`）
    keyvalue  以 `Key:` 开头（基本信息类）
"""

import re

# 三种起始形态的默认正则（可在 config 里覆盖）
DEFAULT_PATTERNS = {
    "numbered": r"^\d{1,3}\.\s",
    "bullet": r"^⋆\s*",
    "keyvalue": r"^[A-Z][A-Za-z ]+:",
}


def build_items(section: dict, rule: dict) -> dict:
    """把一个章节切成条目。

    输入：
        section —— 02_sections.json 里的一个章节 dict
        rule    —— {"kind": "numbered"|"bullet"|"keyvalue",
                    "pattern": 正则（可选，缺省用 DEFAULT_PATTERNS）,
                    "require_sequence": bool（仅 numbered，缺省 False）}
    输出：
        {"items": [...], "unparsed": [...], "warnings": [...]}

    每个 item 含：
        item_id / number / subsection_id / refs / lines / text_raw
    """
    kind = rule.get("kind", "bullet")
    pattern = re.compile(rule.get("pattern") or DEFAULT_PATTERNS[kind])
    require_sequence = bool(rule.get("require_sequence", False))

    items: list[dict] = []
    unparsed: list[dict] = []
    warnings: list[str] = []

    heading_refs = _subsection_heading_refs(section)
    sub_map = _subsection_map(section)

    current: dict | None = None
    expected: int | None = None

    for frag_index, line in _iter_lines(section):
        text = line["text"]

        # 子标题行（如 "Edited Book:"）：既不是条目，也不是上一条的续行
        if (line["page"], line["block"], line["line"]) in heading_refs:
            current = _close_item(current, items)
            expected = None
            continue

        number, is_start = _match_start(text, pattern, kind,
                                        current, expected, require_sequence)

        if is_start:
            current = _close_item(current, items)
            current = {
                "number": number,
                "subsection_id": sub_map.get(frag_index, (None, None))[0],
                "subsection_title": sub_map.get(frag_index, (None, None))[1],
                "lines": [],
                "pages": set(),
            }
            expected = (number + 1) if (number is not None) else None
        elif current is None:
            # 章节开头就有续行（没有起始行）—— 保留，不丢
            unparsed.append({
                "page": line["page"], "block": line["block"], "line": line["line"],
                "text": text, "reason": "no_item_start",
            })
            continue
        elif require_sequence and number is not None:
            # 编号跳号：判定为续行（真编号不会跳），记警告
            warnings.append(
                f"number_out_of_sequence:p{line['page']}/b{line['block']}:"
                f"expected {expected}, got {number}"
            )

        current["lines"].append({"page": line["page"], "block": line["block"],
                                 "line": line["line"], "text": text})
        current["pages"].add(line["page"])

    _close_item(current, items)

    for index, item in enumerate(items, start=1):
        item["item_id"] = f"{section['section_id']}-{index:04d}"

    return {"items": items, "unparsed": unparsed, "warnings": warnings}


def _match_start(text, pattern, kind, current, expected, require_sequence):
    """判断这一行是不是新条目的开始。

    返回 (编号, 是否起始)。编号只对 numbered 有效。
    """
    match = pattern.match(text)
    if kind == "numbered":
        if not match:
            return None, False
        number = int(re.match(r"\d+", text).group(0))
        if current is None:
            return number, True
        if require_sequence:
            # 只有"正好等于上一条 +1"才算新条目；否则视为续行（如假编号 228）
            return number, number == expected
        return number, True

    # bullet / keyvalue：匹配即新条目
    return None, bool(match)


def _iter_lines(section: dict):
    """按文档顺序展开章节的块碎片，产出 (碎片下标, 行信息)。

    行信息含 page / block / line / text，line 是**块内行号**（不是碎片内偏移）。
    """
    for frag_index, frag in enumerate(section["content"]):
        texts = frag["text"].split("\n")
        for offset, text in enumerate(texts):
            yield frag_index, {
                "page": frag["page"],
                "block": frag["block"],
                "line": frag["line_start"] + offset,
                "text": text,
            }


def _close_item(current: dict | None, items: list[dict]) -> None:
    """收尾当前条目：算 refs / 文本，放进 items。

    返回 None，方便调用方 `current = _close_item(current, items)`。
    """
    if current is None or not current["lines"]:
        return None

    first = current["lines"][0]
    last = current["lines"][-1]
    texts = [line.pop("text") for line in current["lines"]]

    current["refs"] = {
        "start": {"page": first["page"], "block": first["block"], "line": first["line"]},
        "end": {"page": last["page"], "block": last["block"], "line": last["line"]},
        "pages": sorted(current["pages"]),
    }
    current["text_raw"] = "\n".join(texts)
    current.pop("pages", None)
    items.append(current)
    return None


def _subsection_map(section: dict) -> dict[int, tuple[str, str]]:
    """碎片下标 → (subsection_id, subsection_title)。

    依赖 Phase 2 的 fragment_ranges（闭区间）。没有子标题的章节返回空表。
    """
    mapping: dict[int, tuple[str, str]] = {}
    for sub in section.get("subsections", []):
        for rng in sub.get("fragment_ranges", []):
            for index in range(rng["fragment_start"], rng["fragment_end"] + 1):
                mapping[index] = (sub["subsection_id"], sub["title"])
    return mapping


def _subsection_heading_refs(section: dict) -> set[tuple[int, int, int]]:
    """子标题所在的行（这些行不进任何条目）。"""
    return {
        (sub["start"]["page"], sub["start"]["block"], sub["start"]["line"])
        for sub in section.get("subsections", [])
    }
