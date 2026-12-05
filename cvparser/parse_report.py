"""解析报告：各栏目的数量、字段填充率、成功率、重复与异常。

与 cv_validation.json 分工：
    cv_validation  负责"能不能发布"（结构错误 + 质量警告）
    parse_report   负责"解析得怎么样"（数字统计，给人看的验收材料）

只读 cv.json，不重新解析。
"""

import re
from collections import Counter
from datetime import datetime

# 每个栏目关心的字段（顺序即报告展示顺序）
FIELDS = {
    "work": ["position", "organization", "department", "location",
             "start", "end", "dates_status", "description"],
    "education": ["degree", "degree_level", "major", "institution", "department",
                  "location", "start", "end", "advisors", "honors"],
    "publications": ["title", "venue", "year", "doi", "volume", "pages", "note"],
    "research_interests": ["label"],
}


def build(cv: dict) -> dict:
    """生成解析报告。"""
    collections = []
    for collection in cv["collections"]:
        key = collection["key"]
        items = collection["items"]
        collections.append({
            "key": key,
            "title": collection["title"],
            "items": len(items),
            "review": _review_counts(items),
            "fields": _field_rates(items, FIELDS.get(key, [])),
            "duplicates": _duplicates(key, items),
        })

    publications = next((c for c in cv["collections"] if c["key"] == "publications"), None)
    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_sha256": cv["source"]["pdf"]["sha256"],
        "schema_version": cv.get("schema_version"),
        "collections": collections,
        "publications_stats": _publication_stats(publications) if publications else None,
        "raw_sections": [
            {"key": s["key"], "title": s["title"], "blocks": s["block_count"],
             "parsed": False, "note": "未解析，仅透传原文"}
            for s in cv.get("raw_sections", [])
        ],
        "totals": {
            "items": sum(c["items"] for c in collections),
            "raw_blocks": sum(s["block_count"] for s in cv.get("raw_sections", [])),
            "review_pending": sum(c["review"]["inferred"] + c["review"]["partial"]
                                  for c in collections),
        },
    }


def _review_counts(items: list[dict]) -> dict:
    counts = Counter(i["review"]["status"] for i in items)
    return {
        "ok": counts.get("ok", 0),
        "inferred": counts.get("inferred", 0),
        "partial": counts.get("partial", 0),
    }


def _field_rates(items: list[dict], fields: list[str]) -> list[dict]:
    """逐字段统计填充率。

    "填充"的判定：非 None、非空字符串、非空列表。
    `current=false` 这种布尔值不算"缺"（它本身就是有效信息）。
    """
    rates = []
    for name in fields:
        filled = sum(1 for item in items if _filled(item.get("data", {}).get(name)))
        rates.append({
            "name": name,
            "filled": filled,
            "rate": round(filled / len(items), 3) if items else 0.0,
        })
    return rates


def _filled(value) -> bool:
    if value is None:
        return False
    if isinstance(value, (str, list, dict)):
        return bool(value)
    return True


def _duplicates(key: str, items: list[dict]) -> dict:
    """重复记录检查（DOI / 年份+标题）。"""
    dois = [i["data"].get("doi") for i in items if i["data"].get("doi")]
    dup_doi = sorted(d for d, n in Counter(d.lower() for d in dois).items() if n > 1)

    titles = [(_norm(i["data"].get("title")), i["data"].get("year")) for i in items]
    dup_title = sorted(
        f"{t} ({y})" for (t, y), n in Counter(t for t in titles if t[0]).items() if n > 1
    )

    return {"doi": dup_doi, "title_year": dup_title}


def _norm(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def _publication_stats(collection: dict) -> dict:
    items = collection["items"]
    by_group = Counter(i["group"] for i in items)
    by_year = Counter(i["data"]["year"] for i in items if i["data"].get("year"))
    return {
        "by_group": dict(sorted(by_group.items())),
        "by_year": {str(y): n for y, n in sorted(by_year.items())},
        "with_doi": sum(1 for i in items if i["data"].get("doi")),
        "with_volume": sum(1 for i in items if i["data"].get("volume")),
        "with_pages": sum(1 for i in items if i["data"].get("pages")),
    }
