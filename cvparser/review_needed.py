"""待人工确认清单：把需要人看的条目单独列出来。

与 cv_validation.json 的分工：
    validation 说"有没有问题"
    review_needed 说"具体哪几条、原文是什么、在哪一页"

只读 cv.json。输出给人逐条处理，不参与自动决策。
"""

from datetime import datetime

# 需要人工确认的状态
_NEEDS_REVIEW = {"inferred", "partial"}

# 置信度低于这个值的 work/education 记录也要看
_LOW_CONFIDENCE = 0.6


def build(cv: dict) -> dict:
    """收集需要人工确认的条目。"""
    items = []

    for collection in cv["collections"]:
        for item in collection["items"]:
            reasons = _reasons(item, collection["key"])
            if not reasons:
                continue
            items.append({
                "id": item["id"],
                "collection": collection["key"],
                "status": item["review"]["status"],
                "reasons": reasons,
                "page": item["source"]["refs"][0]["page"],
                "block": item["source"]["refs"][0]["block"],
                "lines": item["source"]["refs"][0]["lines"],
                "raw_text": item["source"]["raw_text"],
                "evidence": item["review"].get("evidence"),
                "suggested_action": _suggest(collection["key"], reasons),
            })

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_sha256": cv["source"]["pdf"]["sha256"],
        "counts": {
            "total": len(items),
            "by_collection": _by_collection(items),
            "unparsed_sections": len(cv.get("raw_sections", [])),
            "unparsed_blocks": sum(s["block_count"] for s in cv.get("raw_sections", [])),
        },
        "items": items,
        "unparsed_sections": [
            {"key": s["key"], "title": s["title"], "blocks": s["block_count"],
             "pages": s["pages"], "note": "未解析栏目，内容保存在 raw_sections"}
            for s in cv.get("raw_sections", [])
        ],
    }


def _reasons(item: dict, collection_key: str) -> list[str]:
    """判断这一条为什么需要人看。"""
    reasons = []
    status = item["review"]["status"]
    if status in _NEEDS_REVIEW:
        reasons.extend(item["review"].get("reasons") or [status])

    data = item.get("data") or {}
    confidence = data.get("confidence")
    if confidence is not None and confidence < _LOW_CONFIDENCE:
        reasons.append(f"low_confidence:{confidence}")

    if collection_key == "publications" and not data.get("title"):
        reasons.append("missing_title")

    return reasons


def _suggest(collection: str, reasons: list[str]) -> str:
    if "title_inferred_from_eds" in reasons:
        return "核对标题；确认后写入 cms/overrides.json 的 confirm"
    if "low_confidence" in " ".join(reasons):
        return "核对原文，必要时用 overrides 修正字段"
    if "missing_title" in reasons:
        return "补齐标题或用 overrides 覆盖"
    return "人工核对"


def _by_collection(items: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for item in items:
        counts[item["collection"]] = counts.get(item["collection"], 0) + 1
    return counts
