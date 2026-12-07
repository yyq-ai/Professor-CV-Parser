"""批量导入：把一份"清单型 PDF"转成表格，再导入 additions。

为什么要这一步：
    新内容如果是一份 PDF（比如近五年论文清单），让人对着 PDF 一条条手打，
    和在 CMS 里逐条填没有区别。解析器已经能把"作者, 标题, 期刊, 年份"拆出来，
    应该让它先出一张表，人只做审核。

流程：
    PDF --parse-pdf-table--> CSV（草稿，可编辑）
    CSV --import-csv-------> cms/additions.json（status=draft）
    --approve-additions----> status=approved → 构建时才会出现在网站上
"""

import csv
import io
import re
from pathlib import Path

from . import additions as additions_mod, pdf_reader
from .parsers import publication_parser

# 表格列：导入和导出用同一套，方便"导出→改→再导入"
COLUMNS = [
    "group",
    "year",
    "title",
    "authors",
    "venue",
    "volume",
    "issue",
    "pages",
    "doi",
    "note",
    "status",
]

_NUMBERED = re.compile(r"^\d{1,3}\.\s+")
_BLANK = re.compile(r"^\s*$")


def _line_text(line: dict) -> str:
    return "".join(span.get("text", "") for span in line.get("spans", [])).strip()


def _entries_from_pages(pages: list[dict]) -> list[dict]:
    """按"编号行开新条目"切分；完全没有编号时才退回"一个文本块 = 一条"。

    注意：编号出现之前的行（封面、个人信息、前面几个栏目）必须丢掉，
    否则会把整页前言和第一篇论文粘成一条。
    """
    lines: list[tuple[int, str]] = []
    for page in pages:
        for block in page.get("blocks", []):
            for line in block.get("lines", []):
                text = _line_text(line)
                if text:
                    lines.append((page.get("page"), text))

    numbered = [i for i, (_, text) in enumerate(lines) if _NUMBERED.match(text)]

    if len(numbered) >= 3:
        entries: list[dict] = []
        current: dict | None = None
        for page_no, text in lines[numbered[0]:]:
            if _NUMBERED.match(text):
                if current:
                    entries.append(current)
                current = {"lines": [text], "page": page_no}
            elif current:
                current["lines"].append(text)
        if current:
            entries.append(current)
        return entries

    # 没有编号：按文本块切
    blocks: list[dict] = []
    for page in pages:
        for block in page.get("blocks", []):
            text = " ".join(_line_text(l) for l in block.get("lines", []))
            if text.strip():
                blocks.append({"lines": [text.strip()], "page": page.get("page")})
    return blocks


def pdf_to_rows(pdf_path: Path | str, *, self_name: str) -> list[dict]:
    """PDF → 表格行（草稿）。解析不出关键字段的行会带上 warning，但仍保留供人工修。"""
    doc = pdf_reader.extract_document(pdf_path)
    entries = _entries_from_pages(doc["pages"])

    rows: list[dict] = []
    for entry in entries:
        raw = "\n".join(entry["lines"])
        parsed = publication_parser.parse(
            {"text_raw": raw, "subsection_title": "Publications"},
            vocab=set(),
            self_name=self_name,
        )
        fields = parsed["fields"]
        venue_type = fields.get("venue_type")
        group = venue_type if venue_type in additions_mod.VALID_GROUPS else "journal"

        warnings = list(parsed.get("warnings") or [])
        if not fields.get("title"):
            warnings.append("缺标题")
        if not fields.get("venue"):
            warnings.append("缺期刊")
        if not fields.get("year"):
            warnings.append("缺年份")

        rows.append(
            {
                "group": group,
                "year": fields.get("year") or "",
                "title": fields.get("title") or "",
                "authors": ", ".join(a["name"] for a in fields.get("authors") or []),
                "venue": fields.get("venue") or "",
                "volume": fields.get("volume") or "",
                "issue": fields.get("issue") or "",
                "pages": fields.get("pages") or "",
                "doi": fields.get("doi") or "",
                "note": fields.get("note") or "",
                "status": "draft",
                # 非表格列，仅用于命令行提示
                "_raw": raw,
                "_warnings": warnings,
                "_page": entry["page"],
            }
        )

    return rows


def write_csv(rows: list[dict], path: Path | str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in COLUMNS})
    return path


def read_csv(path: Path | str) -> list[dict]:
    path = Path(path)
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return [dict(row) for row in csv.DictReader(fh)]


def _key(row: dict) -> str:
    year = str(row.get("year") or "").strip()
    title = re.sub(r"[^a-z0-9]+", "", str(row.get("title") or "").lower())
    return f"{year}:{title}"


def existing_keys(cv_path: Path | str | None) -> set[str]:
    """把 cv.json 里已有的论文也算进去，避免重复导入。"""
    if not cv_path:
        return set()
    path = Path(cv_path)
    if not path.exists():
        return set()

    import json

    data = json.loads(path.read_text(encoding="utf-8"))
    keys = set()
    for collection in data.get("collections", []):
        if collection.get("key") != "publications":
            continue
        for item in collection.get("items", []):
            d = item.get("data") or {}
            keys.add(_key({"year": d.get("year"), "title": d.get("title")}))
    return keys


def merge_rows(
    rows: list[dict],
    existing_doc: dict,
    *,
    skip_keys: set[str] | None = None,
    approve: bool = False,
) -> tuple[dict, dict]:
    """把表格行合并进 additions。

    返回 (新的 additions 文档, 报告)。报告里有 added / duplicate / invalid 三类。
    """
    skip_keys = set(skip_keys or set())
    doc = {
        "publications": list(existing_doc.get("publications") or []),
        "text": list(existing_doc.get("text") or []),
    }

    known = {_key(r) for r in doc["publications"]}
    known |= skip_keys

    report = {"added": 0, "duplicate": 0, "invalid": []}

    for index, row in enumerate(rows, start=1):
        # 只有 type=text 的行才当文字条目
        if str(row.get("group") or "").lower() == "text" or str(row.get("type") or "").lower() == "text":
            value = str(row.get("title") or row.get("value") or "").strip()
            section = str(row.get("venue") or row.get("section") or "").strip()
            if value and section:
                doc["text"].append({"section": section, "value": value})
                report["added"] += 1
            else:
                report["invalid"].append({"row": index, "reason": "文字条目缺 section 或 value"})
            continue

        key = _key(row)
        if not str(row.get("title") or "").strip():
            report["invalid"].append({"row": index, "reason": "缺标题"})
            continue
        if not str(row.get("venue") or "").strip():
            report["invalid"].append({"row": index, "reason": "缺期刊/会议"})
            continue
        if not str(row.get("year") or "").strip().isdigit():
            report["invalid"].append({"row": index, "reason": "缺年份或年份不是数字"})
            continue
        if key in known:
            report["duplicate"] += 1
            continue

        entry = {k: row.get(k, "") for k in COLUMNS if k != "status"}
        entry["group"] = (
            entry["group"] if entry.get("group") in additions_mod.VALID_GROUPS else "journal"
        )
        if not approve:
            entry["status"] = "draft"

        doc["publications"].append(entry)
        known.add(key)
        report["added"] += 1

    return doc, report


def to_csv_text(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k, "") for k in COLUMNS})
    return buf.getvalue()
