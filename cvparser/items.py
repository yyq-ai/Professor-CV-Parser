"""Phase 3 总装：切条 → 解析 → 统计。

输入：02_sections.json（章节）+ 01_raw.json（可选，用于词表和加粗判断）
输出：03_items.json（条目 + 字段 + 来源位置）+ 连字符复核清单

为什么 01_raw 是"可选"：
    词表可以退化成只用章节文本构建，加粗判断可以跳过 ——
    这样即使没跑 Phase 1 也能出结果（只是字段质量下降）。
    但正常流程应该带上，才能判断"哪个作者是加粗的本人"。
"""

import csv
import io
import re
from datetime import datetime

from . import itemizer, parsers, textjoin
from .config import (
    HYPHEN_REVIEW_HINTS,
    ITEMS_RULE_VERSION,
    SECTION_ITEM_RULES,
    SELF_NAME,
)


def build_items(sections_doc: dict, raw: dict | None = None) -> dict:
    """把章节文档变成条目文档。

    输入：
        sections_doc —— 02_sections.json 的 dict
        raw          —— 01_raw.json 的 dict（可选）
    输出：可直接 json.dump 的 dict
    """
    vocab = _build_vocab(raw, sections_doc)
    span_lookup = _build_span_lookup(raw)

    out_sections = []
    total_items = 0
    status_counter = {"ok": 0, "partial": 0, "needs_review": 0}
    review_required = 0
    review_counter: dict[str, int] = {}
    by_subsection: dict[str, int] = {}
    hyphen_review: list[dict] = []
    applied_decisions: list[dict] = []
    skipped: list[dict] = []

    for section in sections_doc["sections"]:
        section_type = section["section_type"]
        rule = SECTION_ITEM_RULES.get(section_type)
        parser = parsers.get_parser(section_type)

        if rule is None or parser is None:
            # 本阶段只做 Publications；其他章节原样记录，不解析
            skipped.append({
                "section_id": section["section_id"],
                "title": section["title"],
                "section_type": section_type,
                "reason": "parser_not_implemented",
            })
            continue

        itemized = itemizer.build_items(section, rule)

        items_out = []
        for item in itemized["items"]:
            parsed = parser(item, vocab=vocab, self_name=SELF_NAME,
                            span_lookup=span_lookup)
            parsed = _normalize_parsed(parsed, item)

            record = {
                "item_id": item["item_id"],
                "number": item["number"],
                "subsection_id": item["subsection_id"],
                "subsection_title": item["subsection_title"],
                "refs": item["refs"],
                "lines": item["lines"],
                "text_raw": item["text_raw"],
                "text_normalized": parsed["text_normalized"],
                "fields": parsed["fields"],
                "title_source": parsed["fields"].get("title_source"),
                "parse_status": parsed["parse_status"],
                "review": parsed["review"],
                "warnings": parsed["warnings"],
                "hyphen_decisions": parsed["hyphen_decisions"],
            }
            items_out.append(record)
            status_counter[parsed["parse_status"]] = status_counter.get(parsed["parse_status"], 0) + 1
            if parsed["review"]["required"]:
                review_required += 1
                for reason in parsed["review"]["reasons"]:
                    review_counter[reason] = review_counter.get(reason, 0) + 1
            if item["subsection_id"]:
                by_subsection[item["subsection_id"]] = by_subsection.get(item["subsection_id"], 0) + 1

            if "hyphen_uncertain" in parsed["warnings"]:
                hyphen_review.extend(_hyphen_entries(record, item, vocab))

            # 记录本次实际用到的已确认判定（供审核与回溯）
            for decision in parsed["hyphen_decisions"]:
                applied_decisions.append({
                    "item_id": record["item_id"],
                    "page": record["refs"]["start"]["page"],
                    "block": record["refs"]["start"]["block"],
                    **decision,
                })

        total_items += len(items_out)

        out_sections.append({
            "section_id": section["section_id"],
            "title": section["title"],
            "section_type": section_type,
            "items": items_out,
            "unparsed": itemized["unparsed"],
            "warnings": itemized["warnings"],
        })

    return {
        "meta": {
            "phase": 3,
            "source": "output/02_sections.json",
            "source_sha256": sections_doc.get("meta", {}).get("source_sha256", ""),
            "rule_version": ITEMS_RULE_VERSION,
            "sections_processed": len(out_sections),
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "stats": {
                "items": total_items,
                "by_subsection": dict(sorted(by_subsection.items())),
                "parse_status": status_counter,
                "review": {
                    "required": review_required,
                    "by_reason": dict(sorted(review_counter.items())),
                },
                "hyphen_review": len(hyphen_review),
                "hyphen_decisions": len(applied_decisions),
                "sections_skipped": len(skipped),
            },
            "skipped_sections": skipped,
        },
        "sections": out_sections,
        "hyphen_review": hyphen_review,
        "hyphen_decisions": applied_decisions,
    }


def _normalize_parsed(parsed: dict, item: dict) -> dict:
    """把不同 parser 的返回值统一成同一种信封。

    Publications 的 parser 返回 {text_normalized, fields, warnings, parse_status, review, …}；
    Work / Education 的 parser 直接返回字段字典（更简单）。
    这里补齐缺失的键，避免每个 parser 都套一层壳。
    """
    if "fields" in parsed:
        return parsed

    warnings = list(parsed.get("warnings") or [])
    review_required = bool(warnings)
    return {
        "text_normalized": item["text_raw"].replace("\n", " "),
        "fields": parsed,
        "warnings": warnings,
        "parse_status": "ok" if not warnings else "partial",
        "review": {
            "required": review_required,
            "reasons": ["parser_warnings"] if review_required else [],
            "evidence": None,
        },
        "hyphen_decisions": [],
    }


def _build_vocab(raw: dict | None, sections_doc: dict) -> set[str]:
    """构造词表：优先用 Phase 1 的全文，退化时用章节文本。"""
    texts = []
    if raw:
        for page in raw["pages"]:
            for block in page["blocks"]:
                for line in block["lines"]:
                    texts.append("".join(span["text"] for span in line["spans"]))
    else:
        for section in sections_doc["sections"]:
            for frag in section["content"]:
                texts.append(frag["text"])
    return textjoin.build_vocabulary(texts)


def _build_span_lookup(raw: dict | None) -> dict | None:
    """(page, block) -> 该 block 的 lines（用于判断加粗）。"""
    if not raw:
        return None
    lookup = {}
    for page in raw["pages"]:
        for block in page["blocks"]:
            lookup[(page["page"], block["block"])] = block["lines"]
    return lookup


def _hyphen_entries(record: dict, item: dict, vocab: set[str]) -> list[dict]:
    """把一条记录里的"不确定连字符"提取出来，供人工复核。

    额外带上 PDF 原文片段和人工建议（HYPHEN_REVIEW_HINTS），
    但**解析结果仍然保守保留连字符** —— 建议只是给审核用的参考。
    """
    entries = []
    lines = item["text_raw"].split("\n")
    for index in range(len(lines) - 1):
        match = re.search(r"([A-Za-z][A-Za-z\-']*)-$", lines[index])
        head = re.match(r"([A-Za-z][A-Za-z\-']*)", lines[index + 1])
        if not match or not head:
            continue
        left, right = match.group(1), head.group(1)
        if (left + right).lower() in vocab or f"{left}-{right}".lower() in vocab:
            continue

        suggestion, reason = HYPHEN_REVIEW_HINTS.get(
            (left, right), ("", "两种写法都未在文中出现，无法判断")
        )
        entries.append({
            "item_id": record["item_id"],
            "page": record["refs"]["start"]["page"],
            "block": record["refs"]["start"]["block"],
            "kept_as": f"{left}-{right}",
            "if_hyphenation": f"{left}{right}",
            "pdf_context": f"...{lines[index][-45:]} ⏎ {lines[index + 1][:45]}...",
            "suggestion": suggestion,
            "reason": reason,
        })
    return entries


def to_csv(rows: list[dict]) -> str:
    """把复核清单转成 CSV 文本。

    用标准库 csv 处理引号与逗号，避免把原文里的逗号替换掉。
    """
    if not rows:
        return "item_id,page,block,kept_as,if_hyphenation,pdf_context,suggestion,reason\n"
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
