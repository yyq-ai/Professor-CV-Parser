"""Education 解析器：一条记录 = 一个学位。

输入：
    ⋆ Ph.D. Degree in Control Theory and Control Engineering, 2004. 9– 2009. 7
    Laboratory of Complex Systems and Intelligence Science, Institute of Automation,
    Chinese Academy of Sciences, Beijing, China.
    (Graduated with honor)
    Advisors: Prof. Zeng-Guang Hou and Prof. Min Tan

输出：
    degree / degree_level / major / institution / department / location
    start / end / advisors[] / honors[] / confidence / warnings

学位等级（degree_level）做一次归一化（phd / master / bachelor），
但 degree 原样保留（"Ph.D. Degree"），网页想显示什么由它自己决定。
"""

import re

from . import base

_HEADER = re.compile(r"^(?P<degree>.+?)(?:\s+in\s+(?P<major>.+?))?,\s*(?P<rest>\d{4}\..*)$")
_ADVISORS = re.compile(r"^advisors?\s*:\s*(.+)$", re.IGNORECASE)
_HONOR = re.compile(r"\(([^()]*)\)")


def parse(item: dict, **_) -> dict:
    """解析一条 Education 记录。

    额外关键字参数（vocab / self_name / span_lookup）统一接收后忽略，
    保持与 publication_parser 相同的调用签名。
    """
    lines = [line.strip() for line in item["text_raw"].split("\n") if line.strip()]
    if not lines:
        return _empty(["empty_item"])

    header = base.strip_bullet(lines[0])
    body = lines[1:]

    degree, major, dates_part = _split_header(header)
    start, end, current, raw_dates = base.split_dates(dates_part)

    advisors: list[str] = []
    honors: list[str] = []
    org_lines: list[str] = []

    for line in body:
        advisor_match = _ADVISORS.match(line)
        if advisor_match:
            advisors = base.split_people(advisor_match.group(1))
            continue
        honor_match = _HONOR.search(line)
        if honor_match and "honor" in honor_match.group(1).lower():
            honors.append(honor_match.group(1).strip())
            line = _HONOR.sub("", line).strip()
        if line:
            org_lines.append(line)

    department, institution, location = base.split_org_location(org_lines)

    warnings = []
    if not degree:
        warnings.append("no_degree")
    if not major:
        warnings.append("no_major")
    if not institution:
        warnings.append("no_institution")
    if not start:
        warnings.append("no_start_date")

    score = base.confidence({
        "degree": bool(degree),
        "major": bool(major),
        "institution": bool(institution),
        "dates": bool(start),
    })

    return {
        "degree": degree or None,
        "degree_level": _degree_level(degree),
        "major": major,
        "institution": institution,
        "department": department,
        "location": location,
        "start": start,
        "end": end,
        "current": current,
        "dates_status": base.dates_status(start, end, current),
        "dates_raw": raw_dates or None,
        "advisors": advisors,
        "honors": honors,
        "confidence": score,
        "warnings": warnings,
    }


def _split_header(header: str) -> tuple[str, str, str]:
    """把 "学位 in 专业, 日期" 拆成 (学位, 专业, 日期)。"""
    match = _HEADER.match(header)
    if not match:
        return header.strip(), "", ""
    return (match.group("degree").strip(),
            (match.group("major") or "").strip(),
            match.group("rest").strip())


def _degree_level(degree: str) -> str | None:
    """归一化学位等级，便于网页分组；识别不了就 None。"""
    text = (degree or "").lower()
    if "ph.d" in text or "doctor" in text:
        return "phd"
    if "master" in text or "m.s" in text:
        return "master"
    if "bachelor" in text or "b.s" in text:
        return "bachelor"
    return None


def _empty(warnings: list[str]) -> dict:
    return {
        "degree": None, "degree_level": None, "major": None, "institution": None,
        "department": None, "location": None, "start": None, "end": None,
        "current": False, "dates_status": "unknown", "dates_raw": None,
        "advisors": [], "honors": [], "confidence": 0.0, "warnings": warnings,
    }
