"""人工覆盖层：让"PDF 自动生成"和"人工修改"各自独立。

为什么需要：
    PDF 是内容源，但有些东西 PDF 里没有或写错（主页地址变了、职称变了、
    某条不想公开）。如果直接改 cv.json，下次换 PDF 就被覆盖；
    如果把修改写进解析器，又污染了"提取"这一层。
    所以：解析器只产出"自动结果"，人工修改单独存一份，构建时合并。

覆盖规则（写死在这里，避免各处理解不一致）：
    1. 键是条目 ID（或 "profile"）。
    2. `set`   ：字段级覆盖，路径用点号（"data.title"、"contact.emails"）。
    3. `unset` ：把字段置 null / 从对象里移除。
    4. `delete`：整条不输出（保留在报告里，可恢复；不是真删文件）。
    5. `confirm`：把 review.status 改为 ok（人工确认过，不再提示）。
    6. 优先级：人工 > 自动 > null。
    7. 找不到对应 ID 的覆盖写进报告 `unapplied`，不静默丢弃。
"""

import json
from pathlib import Path

SCHEMA = 1


def empty() -> dict:
    """空覆盖表（新建项目时的初始内容）。"""
    return {"schema": SCHEMA, "overrides": {}}


def load(path: Path | str) -> dict:
    """读覆盖表；文件不存在返回空表，损坏则报错（覆盖表坏了不该悄悄忽略）。"""
    path = Path(path)
    if not path.exists():
        return empty()
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("schema", SCHEMA)
    data.setdefault("overrides", {})
    return data


def ensure_file(path: Path | str) -> Path:
    """确保覆盖文件存在（首次运行时创建一个空表，方便用户照格式填写）。"""
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(empty(), ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    return path


def apply_to_item(item: dict, override: dict) -> dict:
    """把一条覆盖应用到条目上，返回执行记录。"""
    actions = []
    for path, value in (override.get("set") or {}).items():
        _set_path(item, path, value)
        actions.append({"action": "set", "path": path})

    for path in (override.get("unset") or []):
        _unset_path(item, path)
        actions.append({"action": "unset", "path": path})

    if override.get("confirm"):
        item.setdefault("review", {})
        item["review"]["status"] = "ok"
        item["review"]["reasons"] = []
        item["review"]["confirmed"] = True
        actions.append({"action": "confirm"})

    return actions


def apply(collections: list[dict], profile: dict, table: dict) -> tuple[list[dict], dict, list[dict]]:
    """把覆盖表应用到 collections 与 profile。

    输入：collections / profile / 覆盖表
    输出：(新 collections, 新 profile, 报告)
    """
    overrides = table.get("overrides", {})
    index: dict[str, tuple[str, dict]] = {}
    for collection in collections:
        for item in collection["items"]:
            index[item["id"]] = (collection["key"], item)
            # uid 也进索引：后台（Pages CMS）按 uid 引用条目，
            # 因为 id 会随标题变化，uid 不会。
            if item.get("uid"):
                index[item["uid"]] = (collection["key"], item)

    applied = []
    unapplied = []
    deleted = []

    for target_id, override in overrides.items():
        if target_id == "profile":
            actions = apply_to_item(profile, override)
            applied.append({"id": "profile", "collection": "profile", "actions": actions})
            continue

        if target_id not in index:
            unapplied.append({"id": target_id, "reason": "id_not_found"})
            continue

        collection_key, item = index[target_id]
        if override.get("delete"):
            deleted.append({"id": target_id, "collection": collection_key})
            item["_deleted"] = True
            applied.append({"id": target_id, "collection": collection_key,
                            "actions": [{"action": "delete"}]})
            continue

        actions = apply_to_item(item, override)
        applied.append({"id": target_id, "collection": collection_key, "actions": actions})

    # 真正移除被删除的条目（在收集完索引之后，避免影响其它覆盖）
    for collection in collections:
        collection["items"] = [i for i in collection["items"] if not i.pop("_deleted", False)]
        collection["item_count"] = len(collection["items"])

    report = {"applied": applied, "unapplied": unapplied, "deleted": deleted}
    return collections, profile, report


def _set_path(obj: dict, path: str, value) -> None:
    """按点号路径赋值，缺失的中间对象自动创建。"""
    keys = path.split(".")
    cursor = obj
    for key in keys[:-1]:
        if not isinstance(cursor.get(key), dict):
            cursor[key] = {}
        cursor = cursor[key]
    cursor[keys[-1]] = value


def _unset_path(obj: dict, path: str) -> None:
    """按点号路径把字段置为 null（保留字段，前端好处理）。"""
    keys = path.split(".")
    cursor = obj
    for key in keys[:-1]:
        if not isinstance(cursor.get(key), dict):
            return
        cursor = cursor[key]
    if keys[-1] in cursor:
        cursor[keys[-1]] = None


# ---------------- CMS 表单（cms/edits.json）----------------

# 允许在后台编辑的字段 → 在 cv.json 里的路径。
# 只列"改了不会破坏结构"的字段；作者顺序、id、order 一律不开放。
EDIT_FIELDS = [
    ("title", "data.title"),
    ("venue", "data.venue.name"),
    ("volume", "data.volume"),
    ("issue", "data.issue"),
    ("pages", "data.pages"),
    ("year", "data.year"),
    ("note", "data.note"),
]


def _looks_numeric(value: str) -> bool:
    return value.strip().lstrip("-").isdigit()


def from_edits(edits_doc: dict) -> dict:
    """把 CMS 的列表结构转成覆盖表。

    输入（cms/edits.json）：
        {"edits": [{"uid": "pub:0042", "title": "新标题", "hidden": false, ...}]}
    输出（覆盖表）：
        {"overrides": {"pub:0042": {"set": {"data.title": "新标题"}}}}

    空字符串视为"不修改"，这样后台留空的字段不会把原文清空。
    """
    entries: dict[str, dict] = {}

    for row in edits_doc.get("edits") or []:
        uid = str(row.get("uid") or "").strip()
        if not uid:
            continue

        entry: dict = {}
        set_map: dict[str, object] = {}

        for field, path in EDIT_FIELDS:
            raw = row.get(field)
            if raw is None:
                continue
            if isinstance(raw, str):
                text = raw.strip()
                if not text:
                    continue
                # 年份转数字，避免把 int 字段写成字符串
                set_map[path] = int(text) if field == "year" and _looks_numeric(text) else text
            else:
                set_map[path] = raw

        if set_map:
            entry["set"] = set_map
        if row.get("hidden"):
            entry["delete"] = True
        if row.get("confirm"):
            entry["confirm"] = True

        if entry:
            entries[uid] = entry

    return {"schema": 1, "overrides": entries}


def merge(base: dict, extra: dict) -> dict:
    """合并两份覆盖表：extra（CMS）优先，但同一 uid 的字段会合并而不是整条替换。"""
    merged = {k: dict(v) for k, v in (base.get("overrides") or {}).items()}

    for key, entry in (extra.get("overrides") or {}).items():
        current = merged.setdefault(key, {})
        if entry.get("set"):
            current["set"] = {**(current.get("set") or {}), **entry["set"]}
        if entry.get("confirm"):
            current["confirm"] = True
        if entry.get("delete"):
            current["delete"] = True

    return {"schema": base.get("schema", 1), "overrides": merged}
