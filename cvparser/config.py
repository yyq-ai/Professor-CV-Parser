"""项目路径与常量。

从 v2 起，所有"只对某一份 CV 成立"的值都不再写在这里，而是来自
`profiles/<id>.json`。本文件只负责把它们读出来，并保持原来的常量名不变 ——
这样其余模块（sections / items / parsers / cli）一行都不用改。

选哪份 profile：
    CV_PROFILE 环境变量，默认 "long-cheng"
    （CLI 的 --profile 会在导入本模块之前把它写进环境变量）
"""

import os
from pathlib import Path

from . import profile as profile_mod

# cvparser/config.py → 上一级就是项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

PROFILE_ID = os.environ.get("CV_PROFILE", "long-cheng")
try:
    PROFILE = profile_mod.load(PROFILE_ID)
except profile_mod.ProfileError as exc:
    # 配置错了要给一句人话，而不是 KeyError / FileNotFoundError 的堆栈
    raise SystemExit(f"\n[配置错误] {exc}\n") from None

INPUT_PDF = PROJECT_ROOT / PROFILE.pdf

# CV_OUTPUT_DIR 可临时改输出目录（测试/对比用）。
# 不设时写 profile 里的 output_dir，生产环境就是 output/。
OUTPUT_DIR = PROJECT_ROOT / (os.environ.get("CV_OUTPUT_DIR") or PROFILE.output_dir)

RAW_JSON = OUTPUT_DIR / "01_raw.json"        # Phase 1 产物
RAW_TXT = OUTPUT_DIR / "01_raw.txt"          # 人工核对用的平铺文本

# 清洗规则的版本号。写进 JSON 的 meta；规则一改就升版本，
# 这样快照测试能立刻看出"数据变了是因为规则变了"，而不是提取出错。
NORMALIZER_VERSION = "1"


# ============ Phase 2：章节识别 ============

SECTIONS_JSON = OUTPUT_DIR / "02_sections.json"   # Phase 2 产物
SECTIONS_TXT = OUTPUT_DIR / "02_sections.txt"     # 人工核对版

# 识别规则的版本号。规则改动就升版本，方便判断"结果变了"是数据问题还是规则问题。
SECTIONS_RULE_VERSION = "2.0"

# 以下 5 个版面参数来自 profile.layout —— 换一份排版不同的 CV 时改配置即可。
HEADER_MIN_SIZE = float(PROFILE.layout["header_min_size"])
DOCUMENT_TITLE_MIN_SIZE = float(PROFILE.layout["document_title_min_size"])
HEADER_COLOR = str(PROFILE.layout["header_color"])
SUBSECTION_MAX_LEN = int(PROFILE.layout["subsection_max_len"])
FOOTER_PREFIX = str(PROFILE.layout["footer_prefix"])

# 期望的章节：(PDF 里的原始标题, 规范键 section_type)，顺序即文档顺序。
EXPECTED_SECTIONS = PROFILE.expected_sections

# 别名：把"另一种叫法"映射到规范键，仅用于对账（不用于改名）。
SECTION_ALIASES = PROFILE.section_aliases


# ============ Phase 3：条目切分与解析 ============

ITEMS_JSON = OUTPUT_DIR / "03_items.json"
ITEMS_TXT = OUTPUT_DIR / "03_items.txt"
HYPHEN_REVIEW_CSV = OUTPUT_DIR / "03_hyphen_review.csv"
VERIFY_CSV = OUTPUT_DIR / "03_verification.csv"

ITEMS_RULE_VERSION = "3.0"

# 本人姓名：用于在作者列表里标记 is_self
SELF_NAME = PROFILE.self_name

# 章节 → 切条策略。通用模块（itemizer）只认 kind，具体哪个章节用哪种策略由 profile 决定。
SECTION_ITEM_RULES = PROFILE.item_rules

# 连字符复核的人工建议 / 已确认判定。都是"这一份 PDF"的人工判断，放在 profile 里。
HYPHEN_REVIEW_HINTS = PROFILE.hyphen_hints
HYPHEN_DECISIONS = PROFILE.hyphen_decisions
HYPHEN_DECISIONS_CSV = OUTPUT_DIR / "03_hyphen_decisions.csv"


# ============ Phase 4：面向网页的 cv.json ============

CV_JSON = OUTPUT_DIR / "cv.json"
CV_REPORT = OUTPUT_DIR / "cv_validation.json"
ID_REGISTRY = OUTPUT_DIR / "id_registry.json"
OVERRIDES_JSON = PROJECT_ROOT / "cms" / "overrides.json"
# Pages CMS 的表单产物（列表结构），构建时转成覆盖表再合并
EDITS_JSON = PROJECT_ROOT / "cms" / "edits.json"
# 手工新增的条目（论文/文字），构建时追加到对应栏目
ADDITIONS_JSON = PROJECT_ROOT / "cms" / "additions.json"

# Phase 4 收尾：解析报告与待确认清单（与校验报告分工）
PARSE_REPORT = OUTPUT_DIR / "parse_report.json"
REVIEW_NEEDED = OUTPUT_DIR / "review_needed.json"
