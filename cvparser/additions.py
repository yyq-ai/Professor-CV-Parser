"""手工新增的条目（cms/additions.json）。

为什么单独一个文件：
    cv.json 只能由 PDF 解析产生 —— 这是"网站内容 = CV 内容"的基础。
    但现实里总有"论文刚录用、PDF 还没更新"的窗口期，需要一个可控的例外。

规则（刻意收得很窄）：
    1. 只允许"新增论文"和"给某个原文栏目补一行文字"
    2. 新增的论文 uid 用 manual:<序号>，id 用 pub:manual-<序号>，一眼能看出不是解析出来的
    3. source.pages 为空：页面上不会出现"查看原文"（原文里确实没有）
    4. review.reasons 带 manual_entry，复核清单能筛出来
    5. 不允许改已有条目 —— 那是 overrides / edits 的事
"""

import json
from pathlib import Path

VALID_GROUPS = {
    "journal",
    "conference",
    "chinese_journal",
    "editorial",
    "edited_book",
    "book_chapter",
}


def empty() -> dict:
    return {"publications": [], "text": []}


def load(path: Path | str) -> dict:
    path = Path(path)
    if not path.exists():
        return empty()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty()
    data.setdefault("publications", [])
    data.setdefault("text", [])
    return data


def _split_authors(raw) -> list[dict]:
    """作者写成一个字符串，逗号分隔；解析成 [{name, is_self}]。"""
    if not raw:
        return []
    text = str(raw).replace("，", ",")
    names = [n.strip() for n in text.split(",") if n.strip()]
    return [{"name": n, "is_self": False} for n in names]


def _clean(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def count_drafts(doc: dict) -> int:
    """还没审核通过的条目数（导入的默认是 draft，构建时不会出现在网站上）。"""
    return sum(1 for r in (doc.get("publications") or []) if r.get("status") == "draft")


def publications(doc: dict, start_order: int = 1, *, include_drafts: bool = False) -> list[dict]:
    """把 additions.publications 转成 cv.json 的 publication item 列表。

    status == "draft" 的条目默认跳过 —— 这是"导入后必须人工审核"的闸门。
    """
    items: list[dict] = []

    for index, row in enumerate(doc.get("publications") or [], start=1):
        if not include_drafts and row.get("status") == "draft":
            continue
        title = _clean(row.get("title"))
        venue = _clean(row.get("venue"))
        year_raw = _clean(row.get("year"))
        if not (title and venue and year_raw and str(year_raw).isdigit()):
            # 缺关键字段的条目直接跳过：宁可少一条，也不要污染数据
            continue

        group = str(row.get("group") or "journal").strip()
        if group not in VALID_GROUPS:
            group = "journal"

        items.append(
            {
                "id": f"pub:manual-{index}",
                "uid": f"manual:{index:04d}",
                "order": start_order + len(items),
                "group": group,
                "review": {"status": "ok", "reasons": ["manual_entry"]},
                "source": {"pages": [], "refs": [], "raw_text": title},
                "data": {
                    "authors": _split_authors(row.get("authors")),
                    "title": title,
                    "title_source": "manual",
                    "venue": {"name": venue, "type": group},
                    "volume": _clean(row.get("volume")),
                    "issue": _clean(row.get("issue")),
                    "pages": _clean(row.get("pages")),
                    "article_no": None,
                    "year": int(str(year_raw)),
                    "doi": _clean(row.get("doi")),
                    "note": _clean(row.get("note")),
                    "number_in_source": len(items) + 1,
                },
            }
        )

    return items


def raw_blocks(doc: dict, start_order: int = 1) -> dict[str, list[dict]]:
    """把 additions.text 转成 raw_sections 里的块，按栏目分组。

    页面上就是多一行文字；page=0 表示"不是从 PDF 里来的"。
    """
    grouped: dict[str, list[dict]] = {}

    for row in doc.get("text") or []:
        section = _clean(row.get("section"))
        value = _clean(row.get("value"))
        if not section or not value:
            continue

        blocks = grouped.setdefault(section, [])
        n = len(blocks) + 1
        blocks.append(
            {
                "id": f"raw:{section}:manual-{n}",
                "order": start_order + len(blocks),
                "page": 0,
                "block": 0,
                "lines": [0, 0],
                "raw_text": value,
            }
        )

    return grouped
