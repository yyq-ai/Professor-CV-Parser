"""Phase 3 验算：用独立于 itemizer 的方法重算条目数，再和解析结果对账。

为什么要独立实现：
    如果验算也调用 itemizer，那只是"用同一个逻辑再跑一遍"，证明不了什么。
    这里直接扫 02_sections.json 的文本行、抓行首编号、按"必须等于上一条+1"
    重建真编号序列，再和 03_items.json 的条目逐条比对。

输出：
    - 每个子类的 PDF 真编号数 vs 解析条数
    - 异常编号行（如页码 228 被误认为编号）
    - 遗漏 / 重复 / 错误合并 / 错误拆分
    - 逐条核验表（供人工抽查）
"""

import re
from collections import defaultdict

_NUMBER = re.compile(r"^(\d{1,3})\.\s")


def verify(sections_doc: dict, items_doc: dict) -> tuple[dict, list[dict]]:
    """执行验算，返回 (汇总, 逐条明细行)。"""
    section = _publications_section(sections_doc)
    items = _publications_items(items_doc)

    truth = _ground_truth(section)
    parsed = _parsed_counts(items)

    anomalies = [row for info in truth.values() for row in info["bad"]]
    missing = _missing(truth, items)
    duplicates = _duplicates(items)
    merged = _merged(items)
    split = _split(items)

    rows = [_row(item) for item in items]

    summary = {
        "by_subsection": [
            {
                "subsection_id": sid,
                "truth": len(truth[sid]["valid"]),
                "parsed": parsed.get(sid, 0),
                "diff": parsed.get(sid, 0) - len(truth[sid]["valid"]),
            }
            for sid in sorted(truth)
        ],
        "truth_total": sum(len(info["valid"]) for info in truth.values()),
        "parsed_total": sum(parsed.values()),
        "anomalies": [
            {"number": num, "page": page, "block": block, "line": line}
            for num, page, block, line in anomalies
        ],
        "missing": missing,
        "duplicates": duplicates,
        "merged": merged,
        "split": split,
        "review_required": sum(1 for i in items if i["review"]["required"]),
    }
    return summary, rows


def _publications_section(sections_doc: dict) -> dict:
    for section in sections_doc["sections"]:
        if section["section_type"] == "publications":
            return section
    raise ValueError("02_sections.json 里没有 publications 章节")


def _publications_items(items_doc: dict) -> list[dict]:
    for section in items_doc["sections"]:
        if section["section_type"] == "publications":
            return section["items"]
    raise ValueError("03_items.json 里没有 publications 章节")


def _ground_truth(section: dict) -> dict:
    """扫描 PDF 文本，按编号连续性重建真编号。"""
    bounds = [
        (sub["start"]["page"], sub["start"]["block"], sub["start"]["line"], sub["subsection_id"])
        for sub in section["subsections"]
    ]

    def which(fragment):
        current = None
        for page, block, line, sid in bounds:
            if (fragment["page"], fragment["block"], fragment["line_start"]) < (page, block, line):
                break
            current = sid
        return current

    raw: dict[str, list[tuple[int, int, int, int]]] = defaultdict(list)
    for fragment in section["content"]:
        sid = which(fragment)
        if not sid:
            continue
        line_no = fragment["line_start"]
        for text in fragment["text"].split("\n"):
            match = _NUMBER.match(text)
            if match:
                raw[sid].append((int(match.group(1)), fragment["page"], fragment["block"], line_no))
            line_no += 1

    truth = {}
    for sid, numbers in raw.items():
        valid = []
        bad = []
        expected = 1
        for number, page, block, line in numbers:
            if number == expected:
                valid.append((number, page, block, line))
                expected += 1
            else:
                bad.append((number, page, block, line))
        truth[sid] = {"valid": valid, "bad": bad}
    return truth


def _parsed_counts(items: list[dict]) -> dict:
    counts: dict[str, int] = defaultdict(int)
    for item in items:
        counts[item["subsection_id"]] += 1
    return counts


def _missing(truth: dict, items: list[dict]) -> list[dict]:
    """PDF 里的真编号，必须在 items 里有一条同编号、同起始行的记录。"""
    starts = {(item["subsection_id"], item["number"], item["refs"]["start"]["page"],
               item["refs"]["start"]["block"]) for item in items}
    problems = []
    for sid, info in truth.items():
        for number, page, block, _line in info["valid"]:
            if (sid, number, page, block) not in starts:
                problems.append({"subsection_id": sid, "number": number,
                                 "page": page, "block": block})
    return problems


def _duplicates(items: list[dict]) -> list[dict]:
    seen = {}
    dupes = []
    for item in items:
        key = (item["subsection_id"], item["number"])
        if key in seen:
            dupes.append({"subsection_id": item["subsection_id"], "number": item["number"]})
        seen[key] = item["item_id"]
    return dupes


def _merged(items: list[dict]) -> list[dict]:
    """一条记录里出现两个**连续**编号行 → 说明两条被并成一条。"""
    problems = []
    for item in items:
        numbers = [
            int(match.group(1))
            for match in (_NUMBER.match(line) for line in item["text_raw"].split("\n"))
            if match
        ]
        for previous, nxt in zip(numbers, numbers[1:]):
            if nxt == previous + 1:
                problems.append({"item_id": item["item_id"], "numbers": numbers})
                break
    return problems


def _split(items: list[dict]) -> list[dict]:
    """编号 n 的结尾不是句末符号、却紧跟 n+1 → 说明一条被拆成两条。"""
    problems = []
    for previous, nxt in zip(items, items[1:]):
        if previous["subsection_id"] != nxt["subsection_id"]:
            continue
        if nxt["number"] != previous["number"] + 1:
            continue
        if not previous["text_normalized"].rstrip().endswith((".", ")", "”", "’")):
            problems.append({"item_id": previous["item_id"], "number": previous["number"]})
    return problems


def _row(item: dict) -> dict:
    fields = item["fields"]
    refs = item["refs"]
    return {
        "item_id": item["item_id"],
        "subsection": item["subsection_id"],
        "number": item["number"],
        "page": refs["start"]["page"],
        "block": refs["start"]["block"],
        "line": refs["start"]["line"],
        "line_count": len(item["lines"]),
        "status": item["parse_status"],
        "review": "|".join(item["review"]["reasons"]),
        "title_source": item["title_source"] or "",
        "year": fields["year"],
        "authors": len(fields["authors"]),
        "title": (fields["title"] or "")[:90],
        "venue": (fields["venue"] or "")[:60],
    }


def to_csv(rows: list[dict]) -> str:
    """逐条核验表转 CSV。"""
    import csv
    import io

    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
