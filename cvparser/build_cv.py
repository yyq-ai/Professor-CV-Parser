"""Phase 4：把解析结果转换成面向网页的 cv.json。

输入：02_sections.json（章节）+ 03_items.json（Publications 条目）+ 覆盖表
输出：cv.json（profile + collections）、review 清单、统计

三条边界（别越界）：
    1. 只读 Phase 1–3 的产物，不回头改它们；
    2. 不 import 任何解析器内部逻辑（除了读 JSON），也不做"再解析"；
    3. 网页要什么字段，在这里决定；解析器不知道网页的存在。

未解析章节的处理：
    首版用 raw_text 透传（每个块碎片一条），保留章节名与来源位置。
    等某章有了 parser，再把对应的 collection 换成结构化 data，
    网页按 type 渲染，不需要改其它章节。
"""

import hashlib
import re
from datetime import datetime

from . import additions as additions_mod, config as config_mod, ids, overrides as overrides_mod

SCHEMA_VERSION = "1.2.0"

# 判断一行冒号前是不是"字段名"：字母开头、只含常见标签字符、长度合理。
# 这样 `https://…` 不会被当成键 "https"。
_LOOKS_LIKE_KEY = re.compile(r"^[A-Za-z][A-Za-z ()\-/&.]{1,30}$")

# 各栏目在网页上的"数据类型"（决定用哪种组件渲染）
COLLECTION_TYPES = {
    "work": "timeline",
    "education": "timeline",
    "research_interests": "tags",
    "professional_activities": "list",
    "projects": "list",
    "teaching": "list",
    "awards": "list",
    "students": "list",
    "patents": "list",
    "publications": "bibliography",
    "references": "text",
}

# Publications 子类 → 规范键（与 publication_parser 的 venue_type 一致）
SUBSECTION_KEYS = {
    "Edited Book": "edited_book",
    "Book Chapter": "book_chapter",
    "Editorial": "editorial",
    "Referred Journal Papers": "journal",
    "Referred International Conference Papers": "conference",
    "Referred Papers in Chinese Journals": "chinese_journal",
}

# 章节顺序（basic_info 折进 profile，不单独成栏目）
SKIP_COLLECTION = {"basic_info"}


def build(sections_doc: dict, items_doc: dict, registry: ids.IdRegistry,
          overrides_table: dict | None = None) -> tuple[dict, dict]:
    """组装 cv.json。

    输入：
        sections_doc   —— 02_sections.json 的 dict
        items_doc      —— 03_items.json 的 dict
        registry       —— ID 注册表（会被写入新分配的关系）
        overrides_table—— 人工覆盖表（可为空）
    输出：(cv, build_report)
    """
    profile = build_profile(sections_doc)
    publications = _items_by_section(items_doc, "publications")
    work_records = _items_by_section(items_doc, "work")
    education_records = _items_by_section(items_doc, "education")

    report = {"overrides": {}, "ids": {}, "id_conflicts": []}

    collections = []
    raw_sections = []
    for order, section in enumerate(sections_doc["sections"], start=1):
        section_type = section["section_type"]
        if section_type in SKIP_COLLECTION:
            continue
        if section_type == "publications":
            collection = _publications_collection(section, publications, registry, order, report)
        elif section_type == "work":
            collection = _work_collection(section, work_records, registry, order)
        elif section_type == "education":
            collection = _education_collection(section, education_records, registry, order)
        elif section_type == "research_interests":
            collection = _tags_collection(section, registry, order)
        else:
            raw_sections.append(_raw_section(section, order))
            continue
        collections.append(collection)

    # 手工新增（cms/additions.json）：在覆盖层之前合并，
    # 这样手工条目同样能被 edits/overrides 修改或隐藏。
    _apply_additions(collections, raw_sections)

    # profile 的 title / affiliations 从 Work 推断（保留来源与置信度，覆盖层优先）
    profile = _infer_profile_from_work(profile, collections)

    collections, profile, override_report = overrides_mod.apply(
        collections, profile, overrides_table or overrides_mod.empty())

    stats = _stats(collections, raw_sections)
    cv = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": {
            "pdf": {
                "file": "input/cv_20261031.pdf",
                "sha256": sections_doc["meta"].get("source_sha256", ""),
                "pages": sections_doc["meta"].get("source_pages", 0),
            },
            "pipeline": {
                "raw": "1",
                "sections": sections_doc["meta"].get("rule_version", ""),
                "items": items_doc["meta"].get("rule_version", ""),
                "schema": SCHEMA_VERSION,
            },
        },
        "profile": profile,
        "collections": collections,
        "raw_sections": raw_sections,
        "stats": stats,
    }

    report["overrides"] = override_report
    report["ids"] = {"registry_size": len(registry)}
    return cv, report


# ---------------- profile ----------------

def _footer_last_update(sections_doc: dict) -> dict | None:
    """从页脚 `Last update: September 28, 2026` 抽 CV 的更新日期。

    页脚不属于任何章节，落在 sections_doc["unassigned"] 里（reason=footer）。
    这是"PDF 里有、其他字段都拿不到"的唯一一条元信息，网页页脚要用。
    抽不到就返回 None，不拿别的东西顶替。
    """
    for item in sections_doc.get("unassigned") or []:
        match = re.search(r"Last update:\s*([A-Za-z]+ \d{1,2}, \d{4})", item.get("text") or "")
        if not match:
            continue
        raw = match.group(1)
        try:
            parsed = datetime.strptime(raw, "%B %d, %Y")
        except ValueError:
            return {"raw": raw, "iso": None}
        return {"raw": raw, "iso": parsed.strftime("%Y-%m-%d")}
    return None


def build_profile(sections_doc: dict) -> dict:
    """从 Basic Information 章节抽个人信息。

    输入：02_sections.json
    输出：profile dict（字段抽不到就是 null，不猜）
    """
    section = _find_section(sections_doc, "basic_info")
    fields, refs = {}, []
    if section:
        fields = _parse_key_values(section["content"])
        refs = _section_refs(section)

    name_raw = fields.get("name", "")
    given, family = _split_name(name_raw)

    emails = _emails(fields.get("email", ""))
    phones = _phones(fields.get("tel", ""))
    urls = _urls(fields.get("homepage", ""))
    scholar = next((u for u in urls if "scholar.google" in u), None)
    homepages = [u for u in urls if u != scholar]

    address_raw = fields.get("correspondence address", "") or fields.get("address", "")

    return {
        "id": "profile",
        "name": {
            "display": name_raw or None,
            "prefix": None,
            "given": given,
            "family": family,
        },
        "title": None,
        "affiliations": [],
        "contact": {
            "emails": emails,
            "phones": phones,
            "fax": _clean_text(fields.get("fax")),
            "address": _split_address(address_raw),
            "orcid": _extract(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b", fields.get("orcid", "")),
            "homepages": homepages,
            "scholar": scholar,
        },
        "meta": {"last_updated": _footer_last_update(sections_doc)},
        "source": {"refs": refs},
    }


def _parse_key_values(fragments: list[dict]) -> dict:
    """把 `Key: value` 行解析成字典；没有冒号的行视为上一条的续行。

    输入：章节的块碎片（含 text / page / block / line_start）
    输出：{小写键: 值}

    判断"是不是键值行"不能只看有没有冒号：
        网址里的 `https://…` 也含冒号，会被误当成键 "https"。
        所以要求冒号前的部分是"像标签的文字"（字母开头、无斜杠、长度合理）。
    """
    result: dict[str, str] = {}
    last_key = None

    for fragment in fragments:
        for line in fragment["text"].split("\n"):
            text = line.strip()
            if not text:
                continue

            key = None
            if ":" in text:
                candidate, rest = text.split(":", 1)
                # `https://…` 的冒号后面是 "//"，不是字段值，按续行处理
                if _LOOKS_LIKE_KEY.match(candidate.strip()) and not rest.strip().startswith("//"):
                    key = candidate.strip().lower()

            if key:
                value = text.split(":", 1)[1].strip()
                result[key] = value
                last_key = key
            elif last_key:
                # 续行（例如 Homepage 的第二个网址单独一行）
                result[last_key] = f"{result[last_key]} {text}".strip()
    return result


def _split_name(raw: str) -> tuple[str | None, str | None]:
    """把 "Long Cheng" 拆成 (given, family)。只有一个词时 family 为空。"""
    parts = [p for p in raw.replace("  ", " ").split(" ") if p]
    if len(parts) >= 2:
        return " ".join(parts[:-1]), parts[-1]
    if parts:
        return None, parts[0]
    return None, None


def _emails(value: str) -> list[str]:
    return [e.strip().strip(",") for e in value.replace(";", ",").split(",")
            if "@" in e]


def _phones(value: str) -> list[str]:
    """电话可能写成 "8610-xxx/86-10-yyy (office)"，按 / 和逗号拆。"""
    cleaned = re.sub(r"\([^)]*\)", " ", value)
    parts = []
    for chunk in cleaned.replace(",", "/").split("/"):
        chunk = chunk.strip()
        if chunk:
            parts.append(chunk)
    return parts


def _urls(value: str) -> list[str]:
    return [u.strip().rstrip(";,.") for u in value.split() if u.startswith("http")]


def _clean_text(value: str | None) -> str | None:
    """去掉括号注释与首尾空白（"86-10-82544531 (office)" → "86-10-82544531"）。"""
    if not value:
        return None
    cleaned = re.sub(r"\([^)]*\)", " ", value).strip()
    return cleaned or None


def _extract(pattern: str, value: str) -> str | None:
    import re
    match = re.search(pattern, value or "")
    return match.group(0) if match else None


def _split_address(raw: str) -> dict:
    """把地址拆成常见分量；拆不出来的留 null，但 raw 一定保留。"""
    import re

    if not raw:
        return {"raw": None, "room": None, "building": None, "street": None,
                "district": None, "city": None, "country": None, "postcode": None}

    postcode = re.search(r"\b(\d{5,6})\b\s*$", raw)
    room = re.search(r"\bRoom\s+([A-Za-z0-9\-]+)", raw, re.IGNORECASE)
    building = re.search(r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)\s+Building", raw)
    street = re.search(r"(No\.\s*\d+[^,]*?Road)", raw)
    district = re.search(r"([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)\s+District", raw)

    return {
        "raw": raw,
        "room": room.group(1) if room else None,
        "building": building.group(1) + " Building" if building else None,
        "street": street.group(1) if street else None,
        "district": district.group(1) + " District" if district else None,
        "city": "Beijing" if "Beijing" in raw else None,
        "country": "China" if "China" in raw else None,
        "postcode": postcode.group(1) if postcode else None,
    }


# ---------------- collections ----------------

def _publications_collection(section: dict, items: list[dict],
                             registry: ids.IdRegistry, order: int,
                             report: dict) -> dict:
    """Publications：结构化条目（唯一有 data 的栏目）。"""
    groups = []
    for sub in section.get("subsections", []):
        groups.append({
            "key": SUBSECTION_KEYS.get(sub["title"], "other"),
            "title": sub["title"],
            "count": 0,
        })
    group_index = {g["key"]: g for g in groups}

    cv_items = []
    conflicts: list[dict] = []
    seen: dict[str, tuple[str, str]] = {}   # 指纹 -> (id, 原文哈希)

    for position, item in enumerate(items, start=1):
        fields = item["fields"]
        group_key = SUBSECTION_KEYS.get(item["subsection_title"], "other")
        if group_key in group_index:
            group_index[group_key]["count"] += 1

        fingerprint = ids.fingerprint({"doi": fields.get("doi"),
                                       "year": fields.get("year"),
                                       "title": fields.get("title")})
        if not fingerprint:
            fingerprint = ids.fingerprint_from_raw(item["text_raw"])

        raw_hash = hashlib.sha1(item["text_raw"].encode("utf-8")).hexdigest()[:8]

        # 同名冲突：指纹相同但原文不同 → 是两条不同的记录，必须分开
        if fingerprint in seen and seen[fingerprint][1] != raw_hash:
            conflicts.append({"fingerprint": fingerprint,
                              "first_id": seen[fingerprint][0],
                              "second_raw_hash": raw_hash})
            fingerprint = f"{fingerprint}#{raw_hash}"

        fallback = hashlib.sha1(item["text_raw"].encode("utf-8")).hexdigest()
        proposed = ids.build_id("pub", fields, fallback_hash=fallback)
        item_id, _is_new = registry.assign(fingerprint, proposed)
        uid = registry.uid_for(fingerprint, prefix="pub",
                               year=fields.get("year"),
                               title=fields.get("title") or "",
                               doi=fields.get("doi"))
        seen.setdefault(fingerprint, (item_id, raw_hash))

        status = "inferred" if fields.get("title_source") == "eds_inferred" else "ok"
        if item["review"]["required"]:
            status = "inferred"

        cv_items.append({
            "id": item_id,
            "uid": uid,
            "order": position,
            "group": group_key,
            "review": {
                "status": status,
                "reasons": list(item["review"]["reasons"]),
                **({"evidence": item["review"]["evidence"]} if item["review"].get("evidence") else {}),
            },
            "source": {
                "pages": item["refs"]["pages"],
                "refs": [{"page": item["refs"]["start"]["page"],
                          "block": item["refs"]["start"]["block"],
                          "lines": [item["refs"]["start"]["line"], item["refs"]["end"]["line"]]}],
                "raw_text": item["text_raw"],
            },
            "data": {
                "authors": fields["authors"],
                "title": fields["title"],
                "title_source": fields.get("title_source"),
                "venue": {"name": fields["venue"], "type": fields.get("venue_type")},
                "volume": fields["volume"],
                "issue": fields["issue"],
                "pages": fields["pages"],
                "article_no": fields.get("article_no"),
                "year": fields["year"],
                "doi": fields["doi"],
                "note": fields["note"],
                "number_in_source": item["number"],
            },
        })

    report["id_conflicts"].extend(conflicts)

    return {
        "key": "publications",
        "title": section["title"],
        "type": COLLECTION_TYPES["publications"],
        "order": order,
        "source_section_id": section["section_id"],
        "pages": [section["start_page"], section["end_page"]],
        "item_count": len(cv_items),
        "groups": groups,
        "items": cv_items,
    }


def _tags_collection(section: dict, registry: ids.IdRegistry, order: int) -> dict:
    """Research Interests：每条一个标签（去掉行首的 ⋆）。"""
    items = []
    for fragment in section["content"]:
        for line in fragment["text"].split("\n"):
            label = line.lstrip("⋆ ").strip()
            if not label:
                continue
            slug = ids.slugify(label) or "tag"
            item_id = registry.assign(f"tag:{slug}", f"tag:{slug}")[0]
            uid = registry.uid_for(f"tag:{slug}", prefix="tag", year=None, title=label)
            items.append({
                "id": item_id,
                "uid": uid,
                "order": len(items) + 1,
                "review": {"status": "ok", "reasons": []},
                "source": {"pages": [fragment["page"]],
                           "refs": [{"page": fragment["page"], "block": fragment["block"],
                                     "lines": [fragment["line_start"], fragment["line_end"]]}],
                           "raw_text": line},
                "data": {"label": label},
            })

    return {
        "key": section["section_type"],
        "title": section["title"],
        "type": COLLECTION_TYPES.get(section["section_type"], "list"),
        "order": order,
        "source_section_id": section["section_id"],
        "pages": [section["start_page"], section["end_page"]],
        "item_count": len(items),
        "items": items,
    }


def _work_collection(section: dict, records: list[dict],
                     registry: ids.IdRegistry, order: int) -> dict:
    """Work Experience：一条记录 = 一个职位（已结构化）。"""
    items = []
    for record in records:
        fields = record["fields"]
        start_year = (fields.get("start") or {}).get("year")
        title_for_id = f"{fields.get('position') or ''} {fields.get('organization') or ''}".strip()

        item_id, uid = _assign(registry, "work", {"title": title_for_id, "year": start_year},
                               record["text_raw"])
        items.append({
            "id": item_id,
            "uid": uid,
            "order": len(items) + 1,
            "review": _parser_review(fields),
            "source": _source(record),
            "data": {
                "position": fields.get("position"),
                "organization": fields.get("organization"),
                "department": fields.get("department"),
                "location": fields.get("location"),
                "start": fields.get("start"),
                "end": fields.get("end"),
                "current": fields.get("current", False),
                "dates_status": fields.get("dates_status"),
                "dates_raw": fields.get("dates_raw"),
                "description": fields.get("description", []),
                "confidence": fields.get("confidence"),
            },
        })

    return {
        "key": "work",
        "title": section["title"],
        "type": COLLECTION_TYPES["work"],
        "order": order,
        "source_section_id": section["section_id"],
        "pages": [section["start_page"], section["end_page"]],
        "item_count": len(items),
        "items": items,
    }


def _education_collection(section: dict, records: list[dict],
                          registry: ids.IdRegistry, order: int) -> dict:
    """Education：一条记录 = 一个学位（已结构化）。"""
    items = []
    for record in records:
        fields = record["fields"]
        start_year = (fields.get("start") or {}).get("year")
        title_for_id = f"{fields.get('degree') or ''} {fields.get('institution') or ''}".strip()

        item_id, uid = _assign(registry, "edu", {"title": title_for_id, "year": start_year},
                               record["text_raw"])
        items.append({
            "id": item_id,
            "uid": uid,
            "order": len(items) + 1,
            "review": _parser_review(fields),
            "source": _source(record),
            "data": {
                "degree": fields.get("degree"),
                "degree_level": fields.get("degree_level"),
                "major": fields.get("major"),
                "institution": fields.get("institution"),
                "department": fields.get("department"),
                "location": fields.get("location"),
                "start": fields.get("start"),
                "end": fields.get("end"),
                "current": fields.get("current", False),
                "dates_status": fields.get("dates_status"),
                "dates_raw": fields.get("dates_raw"),
                "advisors": fields.get("advisors", []),
                "honors": fields.get("honors", []),
                "confidence": fields.get("confidence"),
            },
        })

    return {
        "key": "education",
        "title": section["title"],
        "type": COLLECTION_TYPES["education"],
        "order": order,
        "source_section_id": section["section_id"],
        "pages": [section["start_page"], section["end_page"]],
        "item_count": len(items),
        "items": items,
    }


def _apply_additions(collections: list[dict], raw_sections: list[dict]) -> None:
    """把 cms/additions.json 的内容追加到栏目里。

    只做两件事：新增论文、给原文栏目补一行文字。
    追加后 item_count / block_count 同步更新，统计才不会对不上。
    """
    doc = additions_mod.load(config_mod.ADDITIONS_JSON)
    if not doc.get("publications") and not doc.get("text"):
        return

    drafts = additions_mod.count_drafts(doc)
    if drafts:
        print(f"[提示] cms/additions.json 有 {drafts} 条未审核（draft），已跳过")

    publications = next((c for c in collections if c["key"] == "publications"), None)
    if publications is not None:
        extra_items = additions_mod.publications(doc, start_order=len(publications["items"]) + 1)
        if extra_items:
            publications["items"].extend(extra_items)
            publications["item_count"] = len(publications["items"])

    grouped = additions_mod.raw_blocks(doc)
    for section in raw_sections:
        extra_blocks = grouped.get(section["key"])
        if extra_blocks:
            section["blocks"].extend(extra_blocks)
            section["block_count"] = len(section["blocks"])


def _raw_section(section: dict, order: int) -> dict:
    """未解析栏目：按块透传，不伪装成语义条目。

    blocks 保留原文、页码、块号与顺序；ID 是**位置标识符**
    （页码+块号），不承诺跨 PDF 版本稳定 —— 因为这些内容还没有语义身份。
    """
    blocks = []
    for fragment in section["content"]:
        blocks.append({
            "id": f"raw:{section['section_type']}:p{fragment['page']}-b{fragment['block']}",
            "order": len(blocks) + 1,
            "page": fragment["page"],
            "block": fragment["block"],
            "lines": [fragment["line_start"], fragment["line_end"]],
            "raw_text": fragment["text"],
        })

    return {
        "key": section["section_type"],
        "title": section["title"],
        "type": COLLECTION_TYPES.get(section["section_type"], "list"),
        "order": order,
        "source_section_id": section["section_id"],
        "pages": [section["start_page"], section["end_page"]],
        "block_count": len(blocks),
        "blocks": blocks,
    }


def _source(record: dict) -> dict:
    """条目的来源位置（统一格式）。"""
    return {
        "pages": record["refs"]["pages"],
        "refs": [{"page": record["refs"]["start"]["page"],
                  "block": record["refs"]["start"]["block"],
                  "lines": [record["refs"]["start"]["line"], record["refs"]["end"]["line"]]}],
        "raw_text": record["text_raw"],
    }


def _parser_review(fields: dict) -> dict:
    """把 parser 的 warnings + confidence 翻译成 review 状态。"""
    warnings = list(fields.get("warnings") or [])
    confidence = float(fields.get("confidence") or 0.0)
    if not warnings and confidence >= 0.6:
        return {"status": "ok", "reasons": []}
    return {"status": "partial", "reasons": warnings or ["low_confidence"]}


def _infer_profile_from_work(profile: dict, collections: list[dict]) -> dict:
    """从 Work Experience 推断 profile 的 title / affiliations。

    规则：
        - 只取 current=true 的职位；
        - title 取第一个当前职位（CV 顺序，最上面通常是最主要的）；
        - affiliations 列出全部当前职位；
        - 每个推断都记来源（record_id / refs）与置信度；
        - 没有当前职位 → 留空并写明原因，不猜。
    """
    work = next((c for c in collections if c["key"] == "work"), None)
    inference = {"title": None, "affiliations": None}

    if not work or not work["items"]:
        inference["title"] = {"from": None, "reason": "no_work_section"}
        profile["inference"] = inference
        return profile

    current = [i for i in work["items"] if i["data"].get("current")]
    if not current:
        inference["title"] = {"from": None, "reason": "no_current_position"}
        profile["inference"] = inference
        return profile

    top = current[0]
    profile["title"] = top["data"]["position"]
    inference["title"] = {
        "from": "work",
        "record_id": top["id"],
        "confidence": 0.8,
        "refs": top["source"]["refs"],
    }

    profile["affiliations"] = [
        {
            "name": item["data"].get("organization") or item["data"].get("department"),
            "role": item["data"].get("position"),
            "unit": item["data"].get("department"),
            "location": item["data"].get("location"),
            "current": True,
            "record_id": item["id"],
            "confidence": item["data"].get("confidence"),
        }
        for item in current
    ]
    inference["affiliations"] = {
        "from": "work",
        "record_ids": [i["id"] for i in current],
        "confidence": 0.75,
    }

    profile["inference"] = inference
    return profile


def _assign(registry: ids.IdRegistry, prefix: str, entry: dict, raw_text: str) -> tuple[str, str]:
    """指纹 → (可读 id, 稳定 uid)。两者含义不同：

    id   —— 由标题派生，人能看懂，但标题改了会变
    uid  —— 登记簿分配的序号，跨版本不变，后台的修改挂在这上面
    """
    fingerprint = ids.fingerprint(entry)
    if not fingerprint:
        fingerprint = ids.fingerprint_from_raw(raw_text)
    fallback = hashlib.sha1((raw_text or "").encode("utf-8")).hexdigest()
    proposed = ids.build_id(prefix, entry, fallback_hash=fallback)
    item_id = registry.assign(fingerprint, proposed)[0]
    uid = registry.uid_for(fingerprint, prefix=prefix,
                           year=entry.get("year"), title=entry.get("title") or "")
    return item_id, uid


def _items_by_section(items_doc: dict, section_type: str) -> list[dict]:
    for section in items_doc["sections"]:
        if section["section_type"] == section_type:
            return section["items"]
    return []


def _find_section(sections_doc: dict, section_type: str) -> dict | None:
    for section in sections_doc["sections"]:
        if section["section_type"] == section_type:
            return section
    return None


def _section_refs(section: dict) -> list[dict]:
    """把章节的块碎片折成来源引用（给 profile 用）。"""
    return [{"page": f["page"], "block": f["block"],
             "lines": [f["line_start"], f["line_end"]]} for f in section["content"]]


def _assign_id(registry: ids.IdRegistry, prefix: str, entry: dict, raw_text: str) -> str:
    """指纹 → 稳定 ID。有 DOI 用 DOI，没有用 年份+标题，再没有用原文哈希。"""
    fingerprint = ids.fingerprint(entry)
    if not fingerprint:
        fingerprint = ids.fingerprint_from_raw(raw_text)

    fallback = hashlib.sha1((raw_text or "").encode("utf-8")).hexdigest()
    proposed = ids.build_id(prefix, entry, fallback_hash=fallback)
    item_id, _is_new = registry.assign(fingerprint, proposed)
    return item_id


def _stats(collections: list[dict], raw_sections: list[dict]) -> dict:
    by_collection = {c["key"]: c["item_count"] for c in collections}
    review = {"ok": 0, "partial": 0, "inferred": 0}
    for collection in collections:
        for item in collection["items"]:
            status = item["review"]["status"]
            review[status] = review.get(status, 0) + 1

    return {
        "collections": len(collections),
        "items": sum(by_collection.values()),
        "by_collection": by_collection,
        "raw_sections": len(raw_sections),
        "raw_blocks": sum(s["block_count"] for s in raw_sections),
        "review": review,
    }
