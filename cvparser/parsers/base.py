"""解析器的共用工具：日期、机构与地点拆分。

为什么单独放：
    Work 和 Education 的正文都是"部门, 机构, 城市, 国家"这种结构，
    拆法完全一样。写在 base 里，两个 parser 共用，避免各写一套。

不追求"猜得准"，只做**结构化的拆分**，拆不出来就留 null，
并让上面的 parser 记 warning —— 这比猜一个错的强。
"""

import re

# 日期部分：2025. 10 / 2025. 10 to present / 2011. 10– 2014.11 / 2015. 12
_DATES = re.compile(
    r"(?P<start_year>\d{4})\.\s*(?P<start_month>\d{1,2})"
    r"(?:\s*(?:to|[-–—])\s*"
    r"(?:(?P<end_year>\d{4})\.\s*(?P<end_month>\d{1,2})|(?P<present>present))"
    r")?",
    re.IGNORECASE,
)

# 结尾地点识别：按逗号切段，从最后一段判断是不是国家/地区
_COUNTRIES = {
    "china", "usa", "u.s.a.", "us", "uk", "canada", "qatar", "japan",
    "singapore", "germany", "france", "australia", "italy", "netherlands",
    "korea", "taiwan", "hong kong", "hong kong sar china",
}

# 机构关键词：University/Institute/Academy 优先级高于 College。
# 注意不要把 Laboratory/School/Center 算进来 —— 它们通常是"部门"（如
# "Laboratory of Complex Systems … , Institute of Automation …"）。
_STRONG_ORG = re.compile(r"\b(University|Institute|Academy)\b", re.IGNORECASE)
_WEAK_ORG = re.compile(r"\bCollege\b", re.IGNORECASE)


def strip_bullet(text: str) -> str:
    """去掉条目开头的 ⋆ 与多余空白。"""
    return text.lstrip("⋆ ").strip()


def split_dates(text: str) -> tuple[dict | None, dict | None, bool, str]:
    """从一行里找起止时间。

    输入："Distinguished Professor, 2025. 10 to present"
    输出：(start, end, is_current, raw_dates)
        start/end 形如 {"raw": "2025. 10", "year": 2025, "month": 10}
    """
    match = _DATES.search(text)
    if not match:
        return None, None, False, ""

    raw = match.group(0).strip()
    start = {"raw": f"{match.group('start_year')}. {match.group('start_month')}",
             "year": int(match.group("start_year")),
             "month": int(match.group("start_month"))}

    if match.group("end_year"):
        end = {"raw": f"{match.group('end_year')}. {match.group('end_month')}",
               "year": int(match.group("end_year")),
               "month": int(match.group("end_month"))}
        return start, end, False, raw

    if match.group("present"):
        return start, None, True, raw

    # 只有一个日期：不确定是"开始"还是"某次任职"，标记为未结束但不推断
    return start, None, False, raw


def split_org_location(lines: list[str]) -> tuple[str | None, str | None, str | None]:
    """把机构段落拆成 (部门, 机构, 地点)。

    输入：条目里除去首行（职位/学位）与备注之后的所有行
    输出：三个字符串或 None

    思路（按逗号切段，从后往前处理，避免正则贪婪吃错）：
        1. 最后一段若是国家/地区 → 它是地点的一部分；
        2. 继续往前看：只要不含机构关键词，就当"城市/州"，并入地点；
        3. 剩下的段里找第一个含 University/Institute/Academy 的段（没有就找 College），
           它和之后的部分算"机构"，之前的算"部门"。
    """
    # 每一行是"部门 / 机构 / 地点"里的一段，行边界等同于逗号边界：
    # "State Key Laboratory … Systems" ⏎ "Institute of Automation, …" 要当成两段。
    cleaned = [line.strip().rstrip(",") for line in lines if line.strip()]
    if not cleaned:
        return None, None, None
    text = ", ".join(cleaned)

    segments = [s.strip().rstrip(".") for s in text.split(",") if s.strip()]

    location_parts: list[str] = []
    if segments and _is_country(segments[-1]):
        location_parts.append(segments.pop())
        # 往前收 1–2 段"城市/州"，遇到机构关键词就停
        while segments and len(location_parts) < 3 and not _has_org(segments[-1]):
            location_parts.insert(0, segments.pop())

    location = ", ".join(location_parts) or None

    if not segments:
        return None, None, location

    org_index = next((i for i, s in enumerate(segments) if _STRONG_ORG.search(s)), None)
    if org_index is None:
        org_index = next((i for i, s in enumerate(segments) if _WEAK_ORG.search(s)), None)

    if org_index is None:
        # 没有机构关键词：整段当作机构，不硬拆
        return None, ", ".join(segments), location

    department = ", ".join(segments[:org_index]) or None
    organization = ", ".join(segments[org_index:]) or None
    return department, organization, location


def _is_country(segment: str) -> bool:
    return segment.strip().lower().rstrip(".") in _COUNTRIES


def _has_org(segment: str) -> bool:
    return bool(_STRONG_ORG.search(segment) or _WEAK_ORG.search(segment))


def split_people(text: str) -> list[str]:
    """把 "Prof. A and Prof. B" 拆成人名列表。"""
    text = text.strip().rstrip(".")
    parts = re.split(r"\s+and\s+|,\s*(?=(?:Prof|Dr)\.)", text)
    return [p.strip() for p in parts if p.strip()]


def dates_status(start: dict | None, end: dict | None, current: bool) -> str:
    """把"日期到底属于哪种情况"显式写出来，避免下游误读。

    取值（只有这四种）：
        "range"       —— 起止都有
        "open_ended"  —— 有起点、CV 写的是 present（在任）
        "single_date" —— 只有一个日期，CV 没给结束时间，也**没有证据**说它在任
        "unknown"     —— 没有可识别的日期

    为什么需要它：
        单日期条目如果只给 `end=null, current=false`，下游很容易误读成
        "已经结束"或"仍在任"。`single_date` 明确表示：**结束时间未知**，
        既不等于已结束，也不能自动推断区间。
    """
    if not start:
        return "unknown"
    if current:
        return "open_ended"
    if end:
        return "range"
    return "single_date"


def confidence(found: dict[str, bool]) -> float:
    """按"关键字段命中比例"给一个粗置信度（0–1）。

    不是概率，只是给审核排序用的相对值：
        核心字段全找到 → 0.9；缺一个 → 0.6；缺两个以上 → 0.3
    """
    total = len(found)
    if not total:
        return 0.0
    missing = sum(1 for ok in found.values() if not ok)
    if missing == 0:
        return 0.9
    if missing == 1:
        return 0.6
    return 0.3
