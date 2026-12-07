"""profile：一份 CV 的全部专属配置。

为什么要有这一层：
    解析器的"算法"是通用的，但"这份 CV 长什么样"是专用的 ——
    栏目名、标题字号、本人姓名、断词判定，换个人就全变。
    把这些放进 profiles/<id>.json，换人时只加一份配置，不改代码。

加载顺序：
    CV_PROFILE 环境变量 → 默认 "long-cheng"
    （CLI 的 --profile 会在导入 config 之前把它写进环境变量）
"""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILE_DIR = PROJECT_ROOT / "profiles"

# 缺字段时的兜底值。profile 只写"和默认不同"的部分也能跑。
DEFAULTS = {
    "output_dir": "output",
    "layout": {
        "header_min_size": 15.0,
        "document_title_min_size": 20.0,
        "header_color": "#701112",
        "subsection_max_len": 60,
        "footer_prefix": "Last update:",
    },
    "sections": {
        "expected": [],
        "aliases": {},
        "item_rules": {"default": {"kind": "bullet"}},
    },
    "hyphen_decisions": {},
    "hyphen_hints": {},
}


class ProfileError(ValueError):
    """profile 缺失或格式不对 —— 用清晰的报错，而不是 KeyError 堆栈。"""


def _merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


class Profile:
    """解析后的 profile。字段名和 config.py 里的常量一一对应。"""

    def __init__(self, data: dict, source: Path):
        self.source = source
        self.id: str = data.get("id") or source.stem
        self.label: str = data.get("label") or self.id
        self.pdf: str = data["pdf"]
        self.self_name: str = data.get("self_name") or ""
        self.output_dir: str = data.get("output_dir") or "output"
        self.layout: dict = data["layout"]

        sections = data["sections"]
        # JSON 里是数组，这里转回元组列表，和 config 原来的类型保持一致
        self.expected_sections: list[tuple[str, str]] = [
            (str(item[0]), str(item[1])) for item in sections.get("expected", [])
        ]
        self.section_aliases: dict[str, str] = dict(sections.get("aliases") or {})
        self.item_rules: dict[str, dict] = dict(sections.get("item_rules") or {})

        # "left|right" → (left, right)
        self.hyphen_decisions: dict[tuple[str, str], str] = {
            tuple(k.split("|", 1)): v for k, v in (data.get("hyphen_decisions") or {}).items()
        }
        self.hyphen_hints: dict[tuple[str, str], tuple[str, str]] = {
            tuple(k.split("|", 1)): tuple(v)
            for k, v in (data.get("hyphen_hints") or {}).items()
        }


def _available() -> list[str]:
    if not PROFILE_DIR.exists():
        return []
    return sorted(p.stem for p in PROFILE_DIR.glob("*.json"))


def load(profile_id: str = "long-cheng") -> Profile:
    """按 id 加载 profile；不存在时把可选项列出来，方便排查拼写错误。"""
    path = PROFILE_DIR / f"{profile_id}.json"
    if not path.exists():
        options = "、".join(_available()) or "（profiles/ 目录下没有配置文件）"
        raise ProfileError(f"找不到 profile：{path}\n可选：{options}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ProfileError(f"profile 不是合法 JSON：{path}\n{exc}") from exc

    if not data.get("pdf"):
        raise ProfileError(f"profile 缺少必填字段 pdf：{path}")

    return Profile(_merge(DEFAULTS, data), path)
