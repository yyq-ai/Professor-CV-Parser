"""Work Experience 解析器：一条记录 = 一个职位。

输入（itemizer 产出的一条）：
    ⋆ Distinguished Professor, 2025. 10 to present
    School of Artificial Intelligence, University of Chinese Academy of Sciences,
    Beijing, China.

输出：
    position / organization / department / location
    start {raw,year,month} / end {…} / current
    description[]（本 CV 没有，留空）
    confidence（0–1，按关键字段命中比例）
    warnings（缺字段的原因）

原则：抽不到就是 None，不猜；原始文本由上层保留。
"""

import re

from . import base

# 首行：职位 + 日期。职位里一般不含逗号，所以按最后一个逗号切
_HEADER = re.compile(r"^(?P<position>.+?),\s*(?P<rest>\d{4}\..*)$")


def parse(item: dict, **_) -> dict:
    """解析一条 Work 记录。

    额外的关键字参数（vocab / self_name / span_lookup）由 items.py 统一传入，
    这里用不到，直接忽略 —— 保持所有 parser 的调用签名一致。
    """
    lines = [line for line in item["text_raw"].split("\n") if line.strip()]
    if not lines:
        return _empty(["empty_item"])

    header = base.strip_bullet(lines[0])
    body = lines[1:]

    position, dates_part = _split_header(header)
    if not position:
        position = header

    start, end, current, raw_dates = base.split_dates(dates_part)
    department, organization, location = base.split_org_location(body)

    warnings = []
    if not position:
        warnings.append("no_position")
    if not start:
        warnings.append("no_start_date")
    if not organization:
        warnings.append("no_organization")

    score = base.confidence({
        "position": bool(position),
        "dates": bool(start),
        "organization": bool(organization),
        "location": bool(location),
    })

    return {
        "position": position or None,
        "organization": organization,
        "department": department,
        "location": location,
        "start": start,
        "end": end,
        "current": current,
        "dates_status": base.dates_status(start, end, current),
        "dates_raw": raw_dates or None,
        "description": [],
        "confidence": score,
        "warnings": warnings,
    }


def _split_header(header: str) -> tuple[str, str]:
    """把 "职位, 日期" 拆开；没有日期时整行都是职位。"""
    match = _HEADER.match(header)
    if match:
        return match.group("position").strip(), match.group("rest").strip()
    return header.strip(), ""


def _empty(warnings: list[str]) -> dict:
    return {
        "position": None, "organization": None, "department": None, "location": None,
        "start": None, "end": None, "current": False, "dates_status": "unknown",
        "dates_raw": None, "description": [], "confidence": 0.0, "warnings": warnings,
    }
