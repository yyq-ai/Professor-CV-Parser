"""cv.json 的校验：宁可报出来，也不要带着问题上线。

结构（Phase 4 v2）：
    profile      个人信息（单例）
    collections  已结构化栏目（有 items + data）
    raw_sections 未解析栏目（有 blocks，只有原文与位置）

分两级：
    errors   —— 结构性错误（重复 ID、缺来源、计数对不上），有错就不该发布
    warnings —— 数据质量提示（推断字段、未解析栏目、缺字段），可以发布但要人看
"""

VALID_REVIEW_STATUS = {"ok", "inferred", "partial", "partial_structure"}

# 日期语义：必须显式声明，且与 current/end 自洽（详见 docs/CV_SCHEMA.md）
VALID_DATES_STATUS = {"range", "open_ended", "single_date", "unknown"}


def validate(cv: dict, build_report: dict | None = None) -> dict:
    """输入 cv.json 的 dict，输出校验报告。"""
    errors: list[dict] = []
    warnings: list[dict] = []

    _check_schema(cv, errors)
    _check_ids(cv, errors)
    _check_collections(cv, errors)
    _check_raw_sections(cv, errors)
    _check_publications(cv, errors, warnings)
    _check_work_education(cv, warnings)
    _check_dates(cv, errors)
    _check_duplicates(cv, errors, warnings)
    _check_types(cv, errors)
    _check_profile(cv, warnings)
    _check_overrides(build_report or {}, warnings)
    _check_review(cv, warnings)

    return {
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "stats": _stats(cv),
    }


def _check_schema(cv: dict, errors: list) -> None:
    if not cv.get("schema_version"):
        errors.append({"code": "missing_schema_version", "detail": "cv.json 缺少 schema_version"})
    if not (cv.get("source") or {}).get("pdf", {}).get("sha256"):
        errors.append({"code": "missing_source_hash", "detail": "缺少 PDF sha256，无法判断来源"})


def _check_ids(cv: dict, errors: list) -> None:
    seen: dict[str, str] = {}
    for collection in cv.get("collections", []):
        for item in collection["items"]:
            _register_id(item.get("id"), collection["key"], seen, errors)
    for section in cv.get("raw_sections", []):
        for block in section["blocks"]:
            _register_id(block.get("id"), f"raw:{section['key']}", seen, errors)


def _register_id(item_id: str | None, where: str, seen: dict, errors: list) -> None:
    if not item_id:
        errors.append({"code": "missing_id", "detail": f"{where} 有条目缺 id"})
        return
    if item_id in seen:
        errors.append({"code": "duplicate_id",
                       "detail": f"id 重复：{item_id}（{seen[item_id]} 与 {where}）"})
    else:
        seen[item_id] = where


def _check_collections(cv: dict, errors: list) -> None:
    for collection in cv.get("collections", []):
        actual = len(collection["items"])
        if collection.get("item_count") != actual:
            errors.append({"code": "item_count_mismatch",
                           "detail": f"{collection['key']} 声明 {collection.get('item_count')}，实际 {actual}"})
        for item in collection["items"]:
            item_id = item.get("id", "?")
            source = item.get("source") or {}
            if not source.get("refs"):
                errors.append({"code": "missing_source_refs",
                               "detail": f"{item_id} 缺少来源位置（page/block/lines）"})
            if not source.get("raw_text"):
                errors.append({"code": "missing_raw_text", "detail": f"{item_id} 缺少原始文本"})
            status = (item.get("review") or {}).get("status")
            if status not in VALID_REVIEW_STATUS:
                errors.append({"code": "invalid_review_status",
                               "detail": f"{item_id} 的 review.status 非法：{status!r}"})
            if not isinstance(item.get("data"), dict):
                errors.append({"code": "invalid_data", "detail": f"{item_id} 的 data 不是对象"})


def _check_raw_sections(cv: dict, errors: list) -> None:
    for section in cv.get("raw_sections", []):
        actual = len(section["blocks"])
        if section.get("block_count") != actual:
            errors.append({"code": "block_count_mismatch",
                           "detail": f"{section['key']} 声明 {section.get('block_count')} 块，实际 {actual}"})
        for block in section["blocks"]:
            block_id = block.get("id", "?")
            if not block.get("raw_text"):
                errors.append({"code": "missing_raw_text", "detail": f"{block_id} 缺少原始文本"})
            if block.get("page") is None or block.get("block") is None:
                errors.append({"code": "missing_position",
                               "detail": f"{block_id} 缺少 page/block 位置"})
            if block.get("lines") is None:
                errors.append({"code": "missing_lines", "detail": f"{block_id} 缺少行区间"})


def _check_publications(cv: dict, errors: list, warnings: list) -> None:
    publications = next((c for c in cv.get("collections", []) if c["key"] == "publications"), None)
    if not publications:
        warnings.append({"code": "missing_publications", "detail": "没有 publications 栏目"})
        return

    groups = publications.get("groups", [])
    total = sum(g["count"] for g in groups)
    if total != len(publications["items"]):
        errors.append({"code": "group_count_mismatch",
                       "detail": f"子类计数合计 {total}，items 实际 {len(publications['items'])}"})

    missing_title = sum(1 for i in publications["items"] if not i["data"].get("title"))
    missing_venue = sum(1 for i in publications["items"] if not (i["data"].get("venue") or {}).get("name"))
    missing_year = sum(1 for i in publications["items"] if not i["data"].get("year"))
    if missing_title or missing_venue or missing_year:
        warnings.append({"code": "publication_fields_missing",
                         "detail": f"缺标题 {missing_title} / 缺期刊 {missing_venue} / 缺年份 {missing_year}"})

    inferred = [i["id"] for i in publications["items"] if i["review"]["status"] == "inferred"]
    if inferred:
        warnings.append({"code": "inferred_titles",
                         "detail": f"{len(inferred)} 条标题是推断的，需人工确认：{inferred}"})


def _check_work_education(cv: dict, warnings: list) -> None:
    for key, required in (("work", "position"), ("education", "degree")):
        collection = next((c for c in cv.get("collections", []) if c["key"] == key), None)
        if not collection:
            continue
        incomplete = [i["id"] for i in collection["items"]
                      if not i["data"].get(required) or not i["data"].get("confidence")]
        if incomplete:
            warnings.append({"code": f"{key}_incomplete",
                             "detail": f"{len(incomplete)} 条 {key} 记录字段不全：{incomplete[:5]}"})
        low = [i["id"] for i in collection["items"] if (i["data"].get("confidence") or 0) < 0.6]
        if low:
            warnings.append({"code": f"{key}_low_confidence",
                             "detail": f"{len(low)} 条 {key} 置信度偏低：{low[:5]}"})


def _check_dates(cv: dict, errors: list) -> None:
    """日期语义必须显式且自洽。

    单日期条目（single_date）**不能**被理解为已结束，也不能自动推断区间：
        它只说明"CV 没给结束时间"，所以要求 end=null 且 current=false；
        current=true 只能出现在 open_ended（CV 明确写 present）。
    """
    for key in ("work", "education"):
        collection = next((c for c in cv.get("collections", []) if c["key"] == key), None)
        if not collection:
            continue
        for item in collection["items"]:
            data = item["data"]
            status = data.get("dates_status")
            item_id = item["id"]

            if status not in VALID_DATES_STATUS:
                errors.append({"code": "invalid_dates_status",
                               "detail": f"{item_id} 的 dates_status 非法：{status!r}"})
                continue

            if status == "open_ended" and not data.get("current"):
                errors.append({"code": "dates_status_conflict",
                               "detail": f"{item_id} 标为 open_ended 但 current=false"})
            if status == "open_ended" and data.get("end"):
                errors.append({"code": "dates_status_conflict",
                               "detail": f"{item_id} 标为 open_ended 但有 end"})
            if status == "range" and not data.get("end"):
                errors.append({"code": "dates_status_conflict",
                               "detail": f"{item_id} 标为 range 但缺 end"})
            if status == "single_date" and (data.get("end") or data.get("current")):
                errors.append({"code": "dates_status_conflict",
                               "detail": f"{item_id} 标为 single_date 却有 end/current"})


def _check_duplicates(cv: dict, errors: list, warnings: list) -> None:
    """重复记录检查。

    DOI 重复 → error（同一个 DOI 不可能对应两篇不同论文）；
    年份+标题重复 → warning（可能是同名不同文，也可能是解析重复，需要人看）。
    """
    publications = next((c for c in cv.get("collections", []) if c["key"] == "publications"), None)
    if not publications:
        return

    items = publications["items"]
    dois: dict[str, list[str]] = {}
    titles: dict[tuple, list[str]] = {}

    for item in items:
        data = item["data"]
        doi = (data.get("doi") or "").strip().lower()
        if doi:
            dois.setdefault(doi, []).append(item["id"])
        title = _norm_title(data.get("title"))
        if title:
            titles.setdefault((title, data.get("year")), []).append(item["id"])

    for doi, ids in dois.items():
        if len(ids) > 1:
            errors.append({"code": "duplicate_doi",
                           "detail": f"DOI {doi} 被 {len(ids)} 条记录使用：{ids}"})

    for (title, year), ids in titles.items():
        if len(ids) > 1:
            warnings.append({"code": "duplicate_title_year",
                             "detail": f"标题+年份重复（{year}）：{ids}"})


def _norm_title(text) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _check_types(cv: dict, errors: list) -> None:
    """字段类型检查：前端直接消费，类型错了比缺字段更麻烦。"""
    for collection in cv.get("collections", []):
        key = collection["key"]
        for item in collection["items"]:
            data = item["data"]
            item_id = item["id"]

            if key == "publications":
                if not isinstance(data.get("authors"), list):
                    errors.append({"code": "invalid_type",
                                   "detail": f"{item_id}.authors 应为数组"})
                if data.get("year") is not None and not isinstance(data["year"], int):
                    errors.append({"code": "invalid_type",
                                   "detail": f"{item_id}.year 应为整数或 null"})
                if data.get("title") is not None and not isinstance(data["title"], str):
                    errors.append({"code": "invalid_type",
                                   "detail": f"{item_id}.title 应为字符串或 null"})
            if key in ("work", "education"):
                confidence = data.get("confidence")
                if confidence is not None and not isinstance(confidence, (int, float)):
                    errors.append({"code": "invalid_type",
                                   "detail": f"{item_id}.confidence 应为数字"})
                for field in ("start", "end"):
                    value = data.get(field)
                    if value is not None and not isinstance(value, dict):
                        errors.append({"code": "invalid_type",
                                       "detail": f"{item_id}.{field} 应为对象或 null"})


def _check_profile(cv: dict, warnings: list) -> None:
    profile = cv.get("profile") or {}
    if not (profile.get("name") or {}).get("display"):
        warnings.append({"code": "profile_name_missing", "detail": "profile 没有姓名"})
    contact = profile.get("contact") or {}
    if not contact.get("emails"):
        warnings.append({"code": "profile_email_missing", "detail": "profile 没有邮箱"})
    if not profile.get("title"):
        reason = ((profile.get("inference") or {}).get("title") or {}).get("reason")
        warnings.append({"code": "profile_title_missing",
                         "detail": f"profile 没有 title（原因：{reason or 'unknown'}）"})
    for affiliation in profile.get("affiliations") or []:
        if not affiliation.get("name"):
            warnings.append({"code": "affiliation_name_missing",
                             "detail": f"affiliation {affiliation.get('record_id')} 没有机构名"})


def _check_overrides(report: dict, warnings: list) -> None:
    overrides = report.get("overrides") or {}
    if overrides.get("unapplied"):
        warnings.append({"code": "overrides_unapplied",
                         "detail": f"{len(overrides['unapplied'])} 条人工覆盖没找到对应 ID："
                                   f"{[u['id'] for u in overrides['unapplied']]}"})
    if overrides.get("deleted"):
        warnings.append({"code": "items_deleted_by_override",
                         "detail": f"人工删除了 {len(overrides['deleted'])} 条"})


def _check_review(cv: dict, warnings: list) -> None:
    raw_blocks = sum(len(s["blocks"]) for s in cv.get("raw_sections", []))
    if raw_blocks:
        titles = [s["title"] for s in cv.get("raw_sections", [])]
        warnings.append({"code": "raw_sections_present",
                         "detail": f"{raw_blocks} 个文本块属于未解析栏目：{titles}"})


def _stats(cv: dict) -> dict:
    collections = cv.get("collections", [])
    raw_sections = cv.get("raw_sections", [])
    return {
        "collections": len(collections),
        "items": sum(len(c["items"]) for c in collections),
        "by_collection": {c["key"]: len(c["items"]) for c in collections},
        "raw_sections": len(raw_sections),
        "raw_blocks": sum(len(s["blocks"]) for s in raw_sections),
    }
