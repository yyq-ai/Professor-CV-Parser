"""项目用到的路径与常量，集中放一处。

为什么单独一个文件：
    路径、版本号这类东西会被 CLI、测试、后续各阶段反复引用。
    集中定义后，换机器或改目录只需要动这里，不用在项目里搜字符串。

注意：
    PROJECT_ROOT 用 __file__ 反推，而不是写死绝对路径。
    这样项目拷到别的电脑、别的盘也能跑。
"""

from pathlib import Path

# cvparser/config.py → 上一级就是项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_PDF = PROJECT_ROOT / "input" / "cv_20261031.pdf"

OUTPUT_DIR = PROJECT_ROOT / "output"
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

# 主章节标题：字号 >= 15pt 且加粗。
# 实测正文 9.96pt、标题 17.22pt，阈值取 15 有 5pt 余量。
HEADER_MIN_SIZE = 15.0

# 超过这个字号的粗体行视为"文档大标题"（封面），不算章节。
# 本 CV 封面是 24.79pt 但**不加粗**，所以实际不会走到这条分支；
# 留着是为了换一版 CV（封面加粗）时不至于把封面当成章节。
DOCUMENT_TITLE_MIN_SIZE = 20.0

# 标题颜色。只作为一致性校验：颜色对不上会记 style_warning，但仍然认它是标题。
HEADER_COLOR = "#701112"

# 子标题（如 "Edited Book:"）的长度上限。实测最长的
# "Referred International Conference Papers:" 是 43 字符。
SUBSECTION_MAX_LEN = 60

# 页脚前缀。用文本匹配而不是坐标：换一版 CV 日期会变，格式不会变。
FOOTER_PREFIX = "Last update:"

# 期望的章节：(PDF 里的原始标题, 规范键 section_type)。
# 顺序即文档顺序；title 必须和 PDF 完全一致（大小写、& 符号）。
EXPECTED_SECTIONS = [
    ("Basic Information", "basic_info"),
    ("Work Experience", "work"),
    ("Educational Background", "education"),
    ("Research Interests", "research_interests"),
    ("Professional Activities", "professional_activities"),
    ("Funding & Project", "projects"),
    ("Teaching", "teaching"),
    ("Honors and Awards", "awards"),
    ("Students", "students"),
    ("Patents", "patents"),
    ("Publications", "publications"),
    ("References", "references"),
]

# 别名：把"另一种叫法"映射到规范键，仅用于对账（不用于改名）。
# 键必须经过 sections.normalize_title() 处理：小写、去空格、& 换成 and。
SECTION_ALIASES = {
    "researchprojects": "projects",      # 用户预期的名字
    "teachingexperience": "teaching",    # 用户预期的名字
    "awards": "awards",                  # 用户预期的名字（实际叫 Honors and Awards）
    "honors": "awards",
}


# ============ Phase 3：条目切分与解析 ============

ITEMS_JSON = OUTPUT_DIR / "03_items.json"
ITEMS_TXT = OUTPUT_DIR / "03_items.txt"
HYPHEN_REVIEW_CSV = OUTPUT_DIR / "03_hyphen_review.csv"
VERIFY_CSV = OUTPUT_DIR / "03_verification.csv"

ITEMS_RULE_VERSION = "3.0"

# 本人姓名：用于在作者列表里标记 is_self
SELF_NAME = "Long Cheng"

# 章节 → 切条策略。
# 通用模块（itemizer）只认 kind，具体哪个章节用哪种策略放在这里，
# 换一份 CV 只改这张表，不用动代码。
SECTION_ITEM_RULES = {
    "publications": {"kind": "numbered", "require_sequence": True},
    "patents": {"kind": "numbered", "require_sequence": False},
    "basic_info": {"kind": "keyvalue"},
    "work": {"kind": "bullet"},
    "education": {"kind": "bullet"},
    "research_interests": {"kind": "bullet"},
    "professional_activities": {"kind": "bullet"},
    "projects": {"kind": "bullet"},
    "teaching": {"kind": "bullet"},
    "awards": {"kind": "bullet"},
    "students": {"kind": "bullet"},
    "references": {"kind": "bullet"},
    "default": {"kind": "bullet"},
}

# 连字符复核的**人工建议**（仅用于生成复核清单，不改变解析结果）。
# 键是 (左半, 右半)，值是 (建议, 理由)。
# 这些判断来自人工阅读原文，不是程序推断 —— 程序仍然保守地"保留原文"。
HYPHEN_REVIEW_HINTS = {
    ("am", "plification"): ("merge", "断词：amplification（multi-stage optical amplification）"),
    ("series", "parallel"): ("keep", "复合词：series-parallel 是并列结构术语"),
    ("meta", "verse"): ("merge", "断词：metaverse（industrial metaverse）"),
    ("light", "based"): ("keep", "复合词：structured light-based"),
    ("au", "toencoder"): ("merge", "断词：autoencoder（adversarial autoencoder）"),
    ("wa", "ter"): ("merge", "断词：water（water polo ball）"),
    ("dactylopteridae", "inspired"): ("keep", "复合词：术语 + inspired"),
    ("ma", "chines"): ("merge", "断词：machines（hybrid machines）"),
    ("adjacent", "frame"): ("keep", "复合词：adjacent-frame guided"),
    ("de", "occlusion"): ("keep", "复合词：de-occlusion 是任务名（去遮挡）"),
    ("diffeomor", "phic"): ("merge", "断词：diffeomorphic（ODE-driven diffeomorphic mappings）"),
    ("de", "composition"): ("merge", "断词：decomposition（empirical mode decomposition）"),
    ("turning", "mechanism"): ("keep", "复合词：turning-mechanism"),
}

# 已审核确认的连字符判定（2026-12-04 由用户逐条确认）。
# merge = 去掉连字符直接拼（断词）；keep = 保留连字符（复合词）。
# 只有这里列出的 (左半, 右半) 会被改写；其余仍按保守策略"无法判断就保留"。
# 原始文本始终保留在 item["text_raw"]，不受这里影响。
HYPHEN_DECISIONS = {
    ("am", "plification"): "merge",
    ("series", "parallel"): "keep",
    ("meta", "verse"): "merge",
    ("light", "based"): "keep",
    ("au", "toencoder"): "merge",
    ("wa", "ter"): "merge",
    ("dactylopteridae", "inspired"): "keep",
    ("ma", "chines"): "merge",
    ("adjacent", "frame"): "keep",
    ("de", "occlusion"): "keep",
    ("diffeomor", "phic"): "merge",
    ("de", "composition"): "merge",
    ("turning", "mechanism"): "keep",
}

HYPHEN_DECISIONS_CSV = OUTPUT_DIR / "03_hyphen_decisions.csv"


# ============ Phase 4：面向网页的 cv.json ============

CV_JSON = OUTPUT_DIR / "cv.json"
CV_REPORT = OUTPUT_DIR / "cv_validation.json"
ID_REGISTRY = OUTPUT_DIR / "id_registry.json"
OVERRIDES_JSON = PROJECT_ROOT / "cms" / "overrides.json"

# Phase 4 收尾：解析报告与待确认清单（与校验报告分工）
PARSE_REPORT = OUTPUT_DIR / "parse_report.json"
REVIEW_NEEDED = OUTPUT_DIR / "review_needed.json"
