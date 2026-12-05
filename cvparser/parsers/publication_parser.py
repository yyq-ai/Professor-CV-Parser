"""Publications 解析器：从一条记录里抽出作者、标题、期刊、年份等字段。

职责边界：
    只负责"解"，不负责"切" —— 条目边界由 itemizer 决定，这里拿到的已经是一条。
    因此本模块可以单独测：喂一段文本，看字段对不对。

失败时不许编造：
    任何字段抽不到就是 None，并在 warnings 里说明原因。
    原始文本（text_raw）始终保留，规范化文本（text_normalized）另存一份。

样式信息（谁的名字是加粗的）：
    这里不直接读 PDF —— 由调用方传入 span_lookup (page, block) -> lines，
    需要时按行回查 Phase 1 的 span。这样 Phase 3 不依赖 pymupdf。
"""

import re

from .. import textjoin
from ..config import HYPHEN_DECISIONS

# 引号：这份 CV 用中文全角引号 “ ”
_OPEN_QUOTE = "“"
_CLOSE_QUOTE = "”"

_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_DOI = re.compile(r"DOI[:\s]*\s*(10\.\d{4,9}/[^\s,;]+)", re.IGNORECASE)
_VOLUME = re.compile(r"vols?\.\s*([0-9]+(?:\s*[-–]\s*[0-9]+)?)", re.IGNORECASE)
_ISSUE = re.compile(r"\bno\.\s*([0-9]+)", re.IGNORECASE)
_PAGES = re.compile(r"\bpp\.\s*([0-9]+(?:\s*[-–]\s*[0-9]+)?)", re.IGNORECASE)
_ARTICLE_NO = re.compile(r"article\s+no\.\s*([0-9A-Za-z\-]+)", re.IGNORECASE)

# 期刊名到哪里结束：遇到这些标记就截断
_VENUE_CUT = re.compile(
    r",\s*(?:vols?\.|no\.|pp\.|article\s+no\.|in\s+press|accepted\b|DOI\b|\d{4}\b)",
    re.IGNORECASE,
)
# 会议条目里常见的地点 / 日期尾巴，从 venue 末尾剥掉
_MONTHS = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
_TRAILING_DATE = re.compile(
    r",\s*" + _MONTHS + r"\s*\d{1,2}\s*[-–]\s*(?:" + _MONTHS + r"\s*)?\d{1,2}"
    r"(?:\s*,\s*(?:19|20)\d{2})?\s*$"
)
_TRAILING_DAY_YEAR = re.compile(
    r",\s*" + _MONTHS + r"\s*\d{1,2}\s*,\s*(?:19|20)\d{2}\s*$"
)
_TRAILING_YEAR = re.compile(r",\s*(?:19|20)\d{2}\.?\s*$")
_PLACE_HINT = re.compile(r"Conference|Proceedings|Symposium|Workshop|Congress|Meeting", re.IGNORECASE)
_TRAILING_PLACE = re.compile(r",\s*[A-ZÅÄÖ][A-Za-zÅÄÖäöü\-]+(?:\s+[A-ZÅÄÖ][A-Za-zÅÄÖäöü\-]+){0,2}\s*$")

_SUBSECTION_VENUE_TYPE = {
    "Edited Book": "edited_book",
    "Book Chapter": "book_chapter",
    "Editorial": "editorial",
    "Referred Journal Papers": "journal",
    "Referred International Conference Papers": "conference",
    "Referred Papers in Chinese Journals": "chinese_journal",
}


def parse(item: dict, *, vocab: set[str], self_name: str,
          span_lookup: dict | None = None) -> dict:
    """解析一条 Publications 记录。

    输入：
        item       —— itemizer 产出的条目（含 text_raw / refs / subsection_title）
        vocab      —— 全文词表（给连字符判断用）
        self_name  —— 本人的姓名，用于标记作者列表里的本人
        span_lookup—— 可选，(page, block) -> lines，用来判断加粗
    输出：{"text_normalized", "fields", "warnings", "parse_status"}
    """
    warnings: list[str] = []
    review: list[dict] = []
    applied: list[dict] = []

    lines = item["text_raw"].split("\n")
    joined = textjoin.join_lines(lines, vocab, review,
                                 decisions=HYPHEN_DECISIONS, applied=applied)

    body = re.sub(r"^\d{1,3}\.\s*", "", joined, count=1).strip()

    authors_raw, title, rest, title_source, title_evidence = _split_title(body)

    authors = _parse_authors(authors_raw, self_name)

    if span_lookup is not None:
        bold_self = _bold_self_in_item(item, span_lookup, self_name)
        for author in authors:
            if author["is_self"] and bold_self:
                author["bold"] = True

    venue = _parse_venue(rest, subsection_title=item["subsection_title"])
    year = _parse_year(joined)
    doi = _parse_doi(joined)

    # 有些条目的 DOI 写在句末括号里："(DOI: 10.1109/xxx)"。
    # 要求：DOI 提到 doi 字段；括号原文完整保留在 note_raw；括号里的其他内容留在 note。
    note_raw = _parse_note(joined)
    note, doi_in_note = _split_doi_from_note(note_raw)
    if doi is None and doi_in_note:
        doi = doi_in_note

    volume = _first(_VOLUME, joined)
    issue = _first(_ISSUE, joined)
    pages = _first(_PAGES, joined)
    article_no = _first(_ARTICLE_NO, joined)

    warnings = []
    if not authors:
        warnings.append("no_authors")
    if not title:
        warnings.append("no_title")
    if not venue:
        warnings.append("no_venue")
    if year is None:
        warnings.append("no_year")
    if review:
        warnings.append("hyphen_uncertain")
    if title_source == "eds_inferred":
        warnings.append("no_quoted_title")

    review_reasons = []
    if review:
        review_reasons.append("hyphen_uncertain")
    if title_source == "eds_inferred":
        review_reasons.append("title_inferred_from_eds")

    fields = {
        "authors": authors,
        "title": title,
        "title_source": title_source,
        "venue": venue,
        "venue_type": _SUBSECTION_VENUE_TYPE.get(item["subsection_title"], "unknown"),
        "volume": volume,
        "issue": issue,
        "pages": pages,
        "article_no": article_no,
        "year": year,
        "doi": doi,
        "note": note,
        # 括号里的原始内容（含 DOI 原文），保证"完整 note"不丢
        "note_raw": note_raw,
    }

    review_info = {
        "required": bool(review_reasons),
        "reasons": review_reasons,
        # 推断依据：把 "(Eds)" 之后的原文附上，方便人工确认标题
        "evidence": title_evidence,
    }

    return {
        "text_normalized": joined,
        "fields": fields,
        "warnings": sorted(set(warnings)),
        "parse_status": _status(fields, title_source),
        "review": review_info,
        # 本次实际用到的已确认连字符判定（用于审核记录）
        "hyphen_decisions": applied,
    }


def _split_title(body: str) -> tuple[str, str | None, str, str | None, str | None]:
    """把正文拆成 (作者段, 标题, 剩余段, 标题来源)。

    标题来源（title_source）：
        "quoted"       从引号里取的，可信
        "eds_inferred" 编著书没有引号，从 "(Eds)" 之后的第一段推断 —— **必须标记待人工确认**
        None           没取到标题

    正常条目：`作者, “标题,” 期刊, ...`
    编著书：`作者 (Eds), 书名, 出版社, ...`（没有引号）
    """
    start = body.find(_OPEN_QUOTE)
    end = body.find(_CLOSE_QUOTE, start + 1) if start != -1 else -1

    if start != -1 and end == -1:
        # 少数条目收尾引号打成了 ’（U+2019），形如 "... improvement,’ Mechanism and ..."
        # apostrophe 在单词里很常见（Director’s），所以只在"逗号 + 引号"时认定为收尾。
        loose = re.search(r",\s*[’']", body[start + 1:])
        if loose:
            end = start + 1 + loose.end() - 1   # 指向引号本身

    if start != -1 and end != -1:
        authors_raw = body[:start].strip().rstrip(",")
        title = body[start + 1:end].strip().rstrip(",")
        rest = body[end + 1:].strip().lstrip(",").strip()
        return authors_raw, (title or None), rest, ("quoted" if title else None), None

    # 没有引号：编著书这类，用 "(Eds)" 定位
    eds = re.search(r"\(Eds?\.?\)", body)
    if eds:
        authors_raw = body[:eds.end()].strip()
        segment = body[eds.end():].strip().lstrip(",").strip()
        title = segment.split(",")[0].strip() if segment else ""
        # 书名之后剩下的才是出版社/丛书信息，不能把书名重复算进 venue
        rest_after_title = segment[len(title):].lstrip(",").strip() if title else segment
        # 推断依据：把 "(Eds)" 之后的完整原文留着，人工一眼能看出标题是怎么切的
        evidence = f"(Eds) 之后原文：{segment}"
        return authors_raw, (title or None), rest_after_title, "eds_inferred", evidence

    return body, None, "", None, None


def _parse_authors(authors_raw: str, self_name: str) -> list[dict]:
    """把作者段拆成列表，并标记本人。

    作者之间用逗号分隔；个别条目用 " and " 连接最后一位。
    缩写里的点（Andrew C.S. Leung）不会被当成分隔符 —— 只按逗号切。
    """
    cleaned = re.sub(r"\(Eds?\.?\)", "", authors_raw)
    cleaned = cleaned.replace("∗", "").replace("*", "")

    parts: list[str] = []
    for chunk in cleaned.split(","):
        for piece in re.split(r"\s+and\s+", chunk):
            name = piece.strip().strip(".").strip()
            if name:
                parts.append(name)

    authors = []
    for name in parts:
        authors.append({
            "name": name,
            "is_self": name.lower() == self_name.lower(),
        })
    return authors


def _parse_venue(rest: str, subsection_title: str) -> str | None:
    """从标题之后的文本里取出期刊/会议名。"""
    if not rest:
        return None

    cut = _VENUE_CUT.search(rest)
    venue = rest[:cut.start()] if cut else rest
    venue = venue.strip().strip(",").strip()

    # 会议条目常带 "城市, 日期" 尾巴，剥掉
    if _PLACE_HINT.search(venue):
        for _ in range(5):
            new = _TRAILING_DATE.sub("", venue)
            new = _TRAILING_DAY_YEAR.sub("", new)
            new = _TRAILING_YEAR.sub("", new)
            new = _TRAILING_PLACE.sub("", new)
            new = new.strip().strip(",").strip()
            if new == venue:
                break
            venue = new

    venue = re.sub(r"^in\s+", "", venue).strip()
    if not venue:
        return None
    return venue


def _parse_year(text: str) -> int | None:
    """取最后一个 4 位年份。

    为什么取最后一个：文本开头常有会议名里的年份（"The 2024 IEEE ..."），
    真正的出版年在末尾。
    """
    years = _YEAR.findall(text)
    return int(years[-1]) if years else None


def _parse_doi(text: str) -> str | None:
    """抽 DOI，去掉紧邻的标点。

    注意括号里的 DOI 会被带上右括号（"...6997721)"），必须剥掉。
    """
    match = _DOI.search(text)
    return match.group(1).rstrip(").,;") if match else None


def _split_doi_from_note(note: str | None) -> tuple[str | None, str | None]:
    """把 note 里的 DOI 拆出来。

    要求（用户确认过）：
        - DOI 单独进 doi 字段；
        - 括号里的**其他内容**继续留在 note，不能因为抽走 DOI 就丢掉；
        - 只有 DOI、没有其他内容时，note 记为 None。

    例：
        "(DOI: 10.1109/MFI.2014.6997721)"        → note=None, doi=10.1109/MFI.2014.6997721
        "(Best Paper Award, DOI: 10.1109/x)"     → note="Best Paper Award", doi=10.1109/x
    """
    if not note:
        return note, None

    match = re.search(r"DOI[:\s]*\s*(10\.\d{4,9}/[^\s,;)]+)", note, re.IGNORECASE)
    if not match:
        return note, None

    remaining = (note[:match.start()] + note[match.end():]).strip(" ,;()").strip()
    return (remaining or None), match.group(1).rstrip(").,;")


def _parse_note(text: str) -> str | None:
    """取条目的备注：句末括号（如 Best Paper Award），或出版状态（in press / accepted）。"""
    match = re.search(r"\(([^()]*)\)\s*\.?\s*$", text)
    if match:
        return match.group(1).strip()

    status = re.search(r"\b(in\s+press|accepted)\b", text, re.IGNORECASE)
    return status.group(1) if status else None


def _first(pattern: re.Pattern, text: str) -> str | None:
    match = pattern.search(text)
    return match.group(1).strip() if match else None


def _status(fields: dict, title_source: str | None) -> str:
    """解析状态。

    - ok          作者/标题/期刊/年份齐全，且标题来自引号（可信）
    - partial     缺 1 项核心字段；**或**标题是推断的（编著书无引号，靠 (Eds) 定位）
    - needs_review 缺 2 项以上

    为什么"推断标题"算 partial：
        字段虽然填上了，但来源不是显式标注，属于"不确定信息"，
        不能和引号里的标题同等看待（用户明确要求不标记为完全成功）。
    """
    core = [fields["authors"], fields["title"], fields["venue"], fields["year"]]
    missing = sum(1 for value in core if not value)

    if missing >= 2:
        return "needs_review"
    if missing == 1:
        return "partial"
    if title_source == "eds_inferred":
        return "partial"
    return "ok"


def _bold_self_in_item(item: dict, span_lookup: dict, self_name: str) -> bool:
    """检查本人姓名在这条记录里是否以加粗出现（PDF 里用粗体标本人）。

    两种情况都要处理：
        1. 姓名被拆成多个 span（"Long" + " " + "Cheng,"）
        2. 姓名跨行（第一行末 "Long"，第二行首 "Cheng,"）
    所以把**整条记录里所有加粗文本**拼起来再找，而不是逐 span 找。
    """
    needle = self_name.lower()
    bold_parts: list[str] = []

    for line in item["lines"]:
        raw_lines = span_lookup.get((line["page"], line["block"]), [])
        index = line["line"]
        if 0 <= index < len(raw_lines):
            bold_parts.append(
                "".join(span["text"] for span in raw_lines[index]["spans"] if span["flags"] & 16)
            )

    return needle in " ".join(bold_parts).lower()
