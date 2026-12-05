"""Phase 2 的测试：章节识别的规则、切分算法、真实文档结果。

分三层：
    TestRules*       纯规则单测，喂人造数据，不碰 PDF
    TestBuild*       切分算法（人造数据），覆盖"标题与正文共块"等边界
    TestRealDocument 完整 CV 的基线断言 + 覆盖率不变式

覆盖率的不可变式（最重要的一条）：
    所有章节内容行 ∪ 所有标题行 ∪ 所有未归属行 == 01_raw 的全部行，且不重复。

运行：python -m unittest tests.test_sections -v
"""

import json
import re
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import pdf_reader, sections  # noqa: E402
from cvparser.config import EXPECTED_SECTIONS, INPUT_PDF  # noqa: E402

BODY = "#2B2B2B"
HEAD = "#701112"


# ---------------- 造数据的小工具 ----------------

def make_span(text, size=9.96, bold=False, color=BODY, x=0.0):
    return {"span": 0, "text": text, "size": size, "font": "Test",
            "flags": 20 if bold else 4, "color": color, "bbox": [x, 0.0, x + 40.0, 10.0]}


def make_line(texts, *, size=9.96, bold=False, color=BODY, empty=False):
    if isinstance(texts, str):
        texts = [texts]
    spans = []
    for i, text in enumerate(texts):
        span = make_span(text, size=size, bold=bold, color=color, x=i * 50.0)
        span["span"] = i
        spans.append(span)
    return {"line": 0, "bbox": [0, 0, 200, 10], "dir": [1, 0], "wmode": 0,
            "empty": empty, "spans": spans}


def header(text, size=17.22):
    """造一个章节标题行（加粗 + 深红 + 17.22pt）。"""
    return make_line(text, size=size, bold=True, color=HEAD)


def make_block(lines, index=0):
    for i, line in enumerate(lines):
        line["line"] = i
    return {"block": index, "bbox": [0, 0, 200, 10], "lines": lines}


def make_page(blocks, number=1):
    for i, block in enumerate(blocks):
        block["block"] = i
    return {"page": number, "width": 595.28, "height": 841.89, "rotation": 0,
            "blank": False, "blocks": blocks}


def make_raw(*pages):
    return {"meta": {"page_count": len(pages), "source_sha256": "test"}, "pages": list(pages)}


# ---------------- 规则单测 ----------------

class TestNormalizeTitle(unittest.TestCase):
    def test_case_and_space_insensitive(self):
        self.assertEqual(sections.normalize_title("Work  Experience"),
                         sections.normalize_title("work experience"))

    def test_ampersand_equals_and(self):
        # "Funding & Project" 与 "Funding and Project" 应归一成同一个键
        self.assertEqual(sections.normalize_title("Funding & Project"),
                         sections.normalize_title("Funding and Project"))

    def test_trailing_colon_removed(self):
        self.assertEqual(sections.normalize_title("Edited Book:"), "editedbook")


class TestHeadingRules(unittest.TestCase):
    def test_whitelist_hit(self):
        line = header("Work Experience")
        result = sections.classify_heading(line, "Work Experience")
        self.assertEqual(result["kind"], "section")
        self.assertEqual(result["section_type"], "work")
        self.assertEqual(result["status"], "whitelist")

    def test_cover_title_not_a_heading(self):
        # 封面 24.79pt 但**不加粗**（flags=4），不是标题候选
        line = make_line("Curriculum Vitae", size=24.79, bold=False, color=HEAD)
        self.assertIsNone(sections.classify_heading(line, "Curriculum Vitae"))

    def test_large_bold_unknown_is_document_title(self):
        line = header("Some Book Title", size=24.0)
        result = sections.classify_heading(line, "Some Book Title")
        self.assertEqual(result["kind"], "document_title")

    def test_small_bold_unknown_is_new_section(self):
        # 认不出但字号在 15~20 之间：仍开新章节，标 unknown，绝不丢内容
        line = header("Invited Talks")
        result = sections.classify_heading(line, "Invited Talks")
        self.assertEqual(result["kind"], "section")
        self.assertEqual(result["section_type"], "unknown")
        self.assertEqual(result["status"], "unknown_heading")

    def test_alias_maps_to_canonical_type(self):
        line = header("Research Projects")
        result = sections.classify_heading(line, "Research Projects")
        self.assertEqual(result["section_type"], "projects")
        self.assertEqual(result["status"], "alias")

    def test_body_text_with_colon_is_not_heading(self):
        line = make_line(["Name:", " Long Cheng"])
        self.assertIsNone(sections.classify_heading(line, "Name: Long Cheng"))


class TestSubsectionRule(unittest.TestCase):
    def test_bold_colon_line_matches(self):
        line = make_line("Edited Book:", bold=True)
        self.assertTrue(sections.is_subsection(line, "Edited Book:"))

    def test_bullet_colon_line_rejected(self):
        # Students 里的 "⋆PhD Students:" —— 首字符不是大写字母
        line = make_line("⋆PhD Students:", bold=True)
        self.assertFalse(sections.is_subsection(line, "⋆PhD Students:"))

    def test_partial_bold_line_rejected(self):
        # "Name: Long Cheng" 只有前半加粗，不是整行加粗
        line = make_line(["Name:", " Long Cheng"])
        self.assertFalse(sections.is_subsection(line, "Name: Long Cheng"))

    def test_long_line_rejected(self):
        long_text = "A" * 70 + ":"
        line = make_line(long_text, bold=True)
        self.assertFalse(sections.is_subsection(line, long_text))


# ---------------- 切分算法（人造数据） ----------------

class TestBuildSectionsSynthetic(unittest.TestCase):
    def test_section_boundary_inside_one_block(self):
        """标题和正文共块时，必须按行切开。

        真实 CV 的 p1 blk2 就是这个结构：9 行字段 + 1 行标题。
        """
        page = make_page([make_block([
            header("Basic Information"),
            make_line("Name: Long Cheng"),
            header("Work Experience"),
            make_line("⋆ Professor"),
        ])])
        result = sections.build_sections(make_raw(page))
        first, second = result["sections"]

        self.assertEqual(first["content"][0]["line_start"], 1)
        self.assertEqual(first["content"][0]["line_end"], 1)
        self.assertEqual(second["heading"]["line"], 2)
        self.assertEqual(second["content"][0]["line_start"], 3)

    def test_footer_between_content_does_not_split_section(self):
        page = make_page([
            make_block([header("Teaching")]),
            make_block([make_line("⋆ Course A")]),
            make_block([make_line("Last update: September 28, 2026")]),
            make_block([make_line("⋆ Course B")]),
        ])
        result = sections.build_sections(make_raw(page))
        section = result["sections"][0]

        self.assertEqual(section["line_count"], 2)              # 两门课，页脚不算
        self.assertEqual([u["reason"] for u in result["unassigned"]], ["footer"])
        self.assertIn("Course B", section["content"][-1]["text"])

    def test_content_before_first_heading_is_unassigned(self):
        page = make_page([make_block([
            make_line("Dr. Long Cheng"),
            header("Basic Information"),
        ])])
        result = sections.build_sections(make_raw(page))
        self.assertEqual(len(result["sections"]), 1)
        self.assertEqual(result["unassigned"][0]["reason"], "before_first_section")
        self.assertEqual(result["unassigned"][0]["text"], "Dr. Long Cheng")

    def test_document_title_goes_to_unassigned(self):
        page = make_page([make_block([
            header("A Very Big Title", size=24.0),
            header("Publications"),
        ])])
        result = sections.build_sections(make_raw(page))
        self.assertEqual([s["title"] for s in result["sections"]], ["Publications"])
        self.assertEqual(result["unassigned"][0]["reason"], "document_title")

    def test_empty_lines_counted_but_not_content(self):
        page = make_page([make_block([
            header("Teaching"),
            make_line("", empty=True),
            make_line("⋆ Course A"),
        ])])
        result = sections.build_sections(make_raw(page))
        stats = result["meta"]["stats"]
        self.assertEqual(stats["lines_empty"], 1)
        self.assertEqual(result["sections"][0]["line_count"], 1)

    def test_unknown_heading_creates_section_and_diagnostic(self):
        page = make_page([
            make_block([header("Invited Talks")]),
            make_block([make_line("some talk")]),
        ])
        result = sections.build_sections(make_raw(page))
        section = result["sections"][0]
        self.assertEqual(section["section_type"], "unknown")
        self.assertEqual(section["recognition_status"], "unknown_heading")
        self.assertEqual(len(result["meta"]["diagnostics"]["unknown_headings"]), 1)

    def test_whitelist_missing_reports_absent_sections(self):
        page = make_page([make_block([header("Basic Information")])])
        result = sections.build_sections(make_raw(page))
        missing = result["meta"]["diagnostics"]["whitelist_missing"]
        self.assertEqual(len(missing), len(EXPECTED_SECTIONS) - 1)

    def test_subsection_positions(self):
        page = make_page([make_block([
            header("Publications"),
            make_line("Edited Book:", bold=True),
            make_line("1. A book"),
            make_line("Book Chapter:", bold=True),
            make_line("2. A chapter"),
        ])])
        result = sections.build_sections(make_raw(page))
        subs = result["sections"][0]["subsections"]

        self.assertEqual([s["title"] for s in subs], ["Edited Book", "Book Chapter"])
        self.assertEqual(subs[0]["start"]["line"], 1)
        # 第一个子标题的结束位置 = 第二个子标题出现前的最后一行
        self.assertEqual(subs[0]["end"]["line"], 2)
        self.assertEqual(subs[1]["start"]["line"], 3)
        self.assertEqual(subs[0]["line_count"], 2)

    def test_subsection_heading_stays_in_content(self):
        # 子标题行本身仍是章节内容（否则覆盖率会漏行）
        page = make_page([make_block([
            header("Publications"),
            make_line("Edited Book:", bold=True),
        ])])
        result = sections.build_sections(make_raw(page))
        self.assertIn("Edited Book:", result["sections"][0]["content"][0]["text"])


# ---------------- 真实文档 ----------------

# (section_id, title, section_type, start_page, end_page, line_count, fragment_count)
EXPECTED_TABLE = [
    ("S01", "Basic Information", "basic_info", 1, 1, 9, 1),
    ("S02", "Work Experience", "work", 1, 2, 41, 26),
    ("S03", "Educational Background", "education", 2, 2, 7, 4),
    ("S04", "Research Interests", "research_interests", 2, 2, 5, 5),
    ("S05", "Professional Activities", "professional_activities", 2, 7, 199, 191),
    ("S06", "Funding & Project", "projects", 7, 9, 86, 72),
    ("S07", "Teaching", "teaching", 9, 9, 3, 3),
    ("S08", "Honors and Awards", "awards", 9, 11, 93, 93),
    ("S09", "Students", "students", 11, 12, 43, 42),
    ("S10", "Patents", "patents", 12, 12, 13, 6),
    ("S11", "Publications", "publications", 13, 30, 835, 326),
    ("S12", "References", "references", 30, 30, 1, 1),
]

# 每个章节里 ⋆ 条目数（合计 301，与 Phase 1 的 test_bullet_symbol_survived 对齐）
EXPECTED_BULLETS = [0, 13, 2, 5, 173, 38, 2, 65, 3, 0, 0, 0]

EXPECTED_SUBSECTIONS = [
    "Edited Book", "Book Chapter", "Editorial",
    "Referred Journal Papers", "Referred International Conference Papers",
    "Referred Papers in Chinese Journals",
]


class TestRealDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = pdf_reader.extract_document(INPUT_PDF)
        cls.result = sections.build_sections(cls.raw)
        cls.sections = cls.result["sections"]
        cls.meta = cls.result["meta"]

    # ---- 章节清单 ----
    def test_section_table(self):
        self.assertEqual(len(self.sections), len(EXPECTED_TABLE))
        for section, expected in zip(self.sections, EXPECTED_TABLE):
            sid, title, stype, start, end, lines, frags = expected
            with self.subTest(section=sid):
                self.assertEqual(section["section_id"], sid)
                self.assertEqual(section["title"], title)
                self.assertEqual(section["section_type"], stype)
                self.assertEqual(section["start_page"], start)
                self.assertEqual(section["end_page"], end)
                self.assertEqual(section["line_count"], lines)
                self.assertEqual(section["fragment_count"], frags)
                self.assertEqual(section["recognition_status"], "whitelist")

    def test_no_section_named_curriculum_vitae(self):
        self.assertNotIn("Curriculum Vitae", [s["title"] for s in self.sections])

    def test_cross_page_sections(self):
        by_type = {s["section_type"]: s for s in self.sections}
        self.assertEqual(by_type["work"]["start_page"], 1)
        self.assertEqual(by_type["work"]["end_page"], 2)
        self.assertEqual(by_type["publications"]["start_page"], 13)
        self.assertEqual(by_type["publications"]["end_page"], 30)

    def test_subsections(self):
        pubs = [s for s in self.sections if s["section_type"] == "publications"][0]
        self.assertEqual([sub["title"] for sub in pubs["subsections"]], EXPECTED_SUBSECTIONS)
        # 子标题必须按文档顺序排列
        starts = [(sub["start"]["page"], sub["start"]["block"], sub["start"]["line"])
                  for sub in pubs["subsections"]]
        self.assertEqual(starts, sorted(starts))
        # 各子标题的行数之和 == 章节总行数（说明子标题没有重叠、没有漏掉的区段）
        self.assertEqual(sum(sub["line_count"] for sub in pubs["subsections"]),
                         pubs["line_count"])

    def test_subsection_fragment_ranges(self):
        """子标题的碎片区间：连续、无重叠、完整覆盖、端点能对上。"""
        pubs = [s for s in self.sections if s["section_type"] == "publications"][0]
        ranges = [r for sub in pubs["subsections"] for r in sub["fragment_ranges"]]

        self.assertEqual(len(ranges), 6)
        # 首尾必须覆盖整个章节
        self.assertEqual(ranges[0]["fragment_start"], 0)
        self.assertEqual(ranges[-1]["fragment_end"], pubs["fragment_count"] - 1)
        # 区间之间必须首尾相接（不重叠、不留空）
        for prev, nxt in zip(ranges, ranges[1:]):
            self.assertEqual(nxt["fragment_start"], prev["fragment_end"] + 1)

        # 区间端点要能和子标题的 block 对上
        for sub in pubs["subsections"]:
            rng = sub["fragment_ranges"][0]
            self.assertEqual(rng["start"]["block"], sub["start"]["block"])
            self.assertEqual(rng["end"]["block"], sub["end"]["block"])

        # 按区间切片，第一条必须是子标题本身，最后一条是中文期刊的 7 号
        first = pubs["content"][ranges[0]["fragment_start"]]
        self.assertEqual(first["text"], "Edited Book:")
        last = pubs["content"][ranges[-1]["fragment_end"]]
        self.assertTrue(last["text"].startswith("7. "))

    def test_students_labels_are_not_subsections(self):
        students = [s for s in self.sections if s["section_type"] == "students"][0]
        self.assertEqual(students["subsections"], [])
        self.assertIn("PhD Students:", students["content"][0]["text"])

    # ---- 覆盖率（核心不变式） ----
    def _all_line_refs(self):
        return {(p["page"], b["block"], l["line"])
                for p in self.raw["pages"] for b in p["blocks"] for l in b["lines"]}

    def _covered_refs(self):
        refs = []
        for section in self.sections:
            h = section["heading"]
            refs.append((h["page"], h["block"], h["line"]))
            for frag in section["content"]:
                for line_no in range(frag["line_start"], frag["line_end"] + 1):
                    refs.append((frag["page"], frag["block"], line_no))
        for item in self.result["unassigned"]:
            refs.append((item["page"], item["block"], item["line_start"]))
        return refs

    def test_every_line_covered_exactly_once(self):
        covered = self._covered_refs()
        self.assertEqual(len(covered), len(set(covered)), "有行被重复归属")
        self.assertEqual(set(covered), self._all_line_refs(), "有行丢失或有凭空多出的引用")
        self.assertEqual(len(covered), 1379)

    def test_stats_add_up(self):
        stats = self.meta["stats"]
        self.assertEqual(stats["lines_total"], 1379)
        self.assertEqual(stats["lines_heading"], 12)
        self.assertEqual(stats["lines_content"], 1335)
        self.assertEqual(stats["lines_unassigned"], 32)
        self.assertEqual(
            stats["lines_heading"] + stats["lines_content"]
            + stats["lines_unassigned"] + stats["lines_empty"],
            stats["lines_total"],
        )

    # ---- 内容交叉验证 ----
    def test_bullet_counts_match_phase1(self):
        counts = [section["content"].__len__() for section in self.sections]
        self.assertEqual(len(counts), len(self.sections))
        bullets = []
        for section in self.sections:
            bullets.append(sum(frag["text"].count("\u22c6") for frag in section["content"]))
        self.assertEqual(bullets, EXPECTED_BULLETS)
        self.assertEqual(sum(bullets), 301)

    def test_numbered_items(self):
        per_section = {}
        for section in self.sections:
            found = sum(len(re.findall(r"(?m)^\d{1,3}\.\s", frag["text"]))
                        for frag in section["content"])
            per_section[section["section_type"]] = found
        self.assertEqual(per_section["publications"], 321)
        self.assertEqual(per_section["patents"], 6)

    # ---- 未归属与诊断 ----
    def test_unassigned_reasons(self):
        reasons = [item["reason"] for item in self.result["unassigned"]]
        self.assertEqual(reasons.count("footer"), 30)
        self.assertEqual(reasons.count("before_first_section"), 2)
        self.assertEqual(self.meta["stats"]["unassigned_by_reason"],
                         {"before_first_section": 2, "footer": 30})

    def test_diagnostics_are_clean(self):
        diag = self.meta["diagnostics"]
        self.assertEqual(diag["whitelist_missing"], [])
        self.assertEqual(diag["unknown_headings"], [])
        self.assertEqual(diag["style_warnings"], [])
        self.assertEqual(diag["empty_sections"], [])
        self.assertEqual(diag["duplicate_headings"], [])
        self.assertEqual(diag["alias_matches"], [])

    def test_every_section_has_content(self):
        for section in self.sections:
            with self.subTest(section=section["section_id"]):
                self.assertGreater(section["line_count"], 0)
                self.assertGreater(section["char_count"], 0)

    # ---- 确定性 ----
    def test_deterministic(self):
        again = sections.build_sections(self.raw)
        for result in (self.result, again):
            result["meta"].pop("created_at", None)
        self.assertEqual(json.dumps(again, sort_keys=True, ensure_ascii=False),
                         json.dumps(self.result, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
