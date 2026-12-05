"""条目 ID：稳定、可复现、换版不乱。

为什么不能直接用编号或标题：
    编号会随插入/删除平移；标题可能被修正。两者都会让 ID 变化，
    而 CMS 里的关联（人工修改、外链、图片）绑在 ID 上，一变就全断。

策略：
    1. **指纹**（fingerprint）决定"这是不是同一条记录"：
       有 DOI 用 DOI（最稳）；没有用 年份+标题规范化；再没有用原文哈希。
    2. **ID 文本**保持可读：`pub:2026:torque-sensorless-physical-human-robot`。
    3. **注册表**（id_registry.json）记住 指纹 → ID：
       重复运行、条目重排都不会换 ID；标题修正后指纹变化，会得到新 ID，
       旧 ID 作为"未匹配"出现在校验报告里，由人工决定是否合并。
    4. 同一 ID 被两条不同指纹占用时，追加 `-2`、`-3`。

这个模块不依赖任何解析结果，纯字符串处理，方便单测。
"""

import hashlib
import json
import re
from pathlib import Path

SCHEMA = 1

# 标题里允许出现在 slug 中的字符（其余一律转 -）
_NON_SLUG = re.compile(r"[^a-z0-9]+")

# DOI 里的非法字符（用于 slug，如果将来需要）
_DOI_BAD = re.compile(r"[^0-9a-zA-Z]+")


def slugify(text: str, limit: int = 48) -> str:
    """把标题变成 URL 友好的片段。非 ASCII 会被丢掉，全空时返回空串。

    截断时优先在单词边界切（不会出现 `...human-robot-interacti` 这种半截词）。
    """
    if not text:
        return ""
    slug = _NON_SLUG.sub("-", text.lower()).strip("-")
    if len(slug) > limit:
        slug = slug[:limit]
        if "-" in slug:
            slug = slug.rsplit("-", 1)[0]
        slug = slug.strip("-")
    return slug


def fingerprint(entry: dict) -> str:
    """计算一条记录的指纹（判断"是不是同一条"）。

    输入：{"doi":..., "year":..., "title":...}
    输出：字符串，优先级 doi > 年份+标题 > （调用方给 raw 哈希）
    """
    doi = (entry.get("doi") or "").strip().lower()
    if doi:
        return f"doi:{doi}"

    year = entry.get("year")
    title = (entry.get("title") or "").strip()
    if title:
        return f"title:{year or 'na'}:{slugify(title, 120)}"

    return ""


def fingerprint_from_raw(raw_text: str) -> str:
    """没有 DOI、没有标题时的兜底指纹（取原文哈希前 12 位）。"""
    digest = hashlib.sha1((raw_text or "").strip().encode("utf-8")).hexdigest()
    return f"raw:{digest[:12]}"


def build_id(prefix: str, entry: dict, fallback_hash: str = "") -> str:
    """生成 ID 文本（不保证唯一，唯一性由注册表处理）。

    形如 `pub:2026:torque-sensorless-physical-human-robot`；
    标题缺失时用 `pub:2026:untitled-<hash>`。
    """
    year = entry.get("year") or "na"
    slug = slugify(entry.get("title") or "")
    if not slug:
        slug = f"untitled-{fallback_hash[:8]}" if fallback_hash else "untitled"
    return f"{prefix}:{year}:{slug}"


class IdRegistry:
    """指纹 → ID 的持久化登记簿。

    用法：
        registry = IdRegistry.load(path)
        item_id = registry.assign(fingerprint, proposed_id)
        registry.save(path)
    """

    def __init__(self, data: dict | None = None):
        data = data or {}
        self.by_fingerprint: dict[str, str] = dict(data.get("by_fingerprint", {}))
        self.by_id: dict[str, str] = dict(data.get("by_id", {}))

    @classmethod
    def load(cls, path: Path | str) -> "IdRegistry":
        path = Path(path)
        if not path.exists():
            return cls()
        try:
            return cls(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            # 登记簿坏了不该让整条流水线停摆：退回空表，靠校验报告提示
            return cls()

    def save(self, path: Path | str) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema": SCHEMA,
                   "by_fingerprint": dict(sorted(self.by_fingerprint.items())),
                   "by_id": dict(sorted(self.by_id.items()))}
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)

    def assign(self, fingerprint: str, proposed_id: str) -> tuple[str, bool]:
        """给一条记录分配 ID。

        返回 (id, 是否新增)。重复运行时应全部返回 False（说明没产生新记录）。
        """
        if fingerprint and fingerprint in self.by_fingerprint:
            return self.by_fingerprint[fingerprint], False

        candidate = proposed_id
        suffix = 2
        while candidate in self.by_id and self.by_id[candidate] != fingerprint:
            candidate = f"{proposed_id}-{suffix}"
            suffix += 1

        if fingerprint:
            self.by_fingerprint[fingerprint] = candidate
        self.by_id[candidate] = fingerprint
        return candidate, True

    def orphaned(self, seen_fingerprints: set[str]) -> list[dict]:
        """找出"上一版有、这一版没出现"的条目（标题改了、被删了）。"""
        return [
            {"id": item_id, "fingerprint": fp}
            for item_id, fp in sorted(self.by_id.items())
            if fp and fp not in seen_fingerprints
        ]

    def __len__(self) -> int:
        return len(self.by_id)
