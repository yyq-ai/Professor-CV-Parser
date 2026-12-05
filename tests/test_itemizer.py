"""itemizer 的测试：切条规则 + 编号连续性 + 子标题跳过。

前半部分是**人造数据**（不依赖 PDF），专门测边界；
后半部分用真实 CV，断言条目数和编号。

运行：python -m unittest tests.test_itemizer -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import itemizer, pdf_reader, sections  # noqa: E402
from cvparser.config import INPUT_PDF, SECTION_ITEM_RULES  # noqa: E402


def make_fragment(page, block, lines, line_start=0):
    return {"page": page, "block": block, "line_start": line_start,
            "line_end": line_start + len(lines) - 1, "text": "\n".join(lines)}


def make_section(content, subsections=None, section_id="S99"):
    return {"section_id": section_id, "title": "Test", "section_type": "publications",
            "content": content, "subsections": subsections or []}


class TestNumberedStrategy(unittest.TestCase):
    RULE = {"kind": "numbered", "require_sequence": True}

    def test_basic_split(self):
        section = make_section([make_fragment(1, 0, ["1. First", "continuation", "2. Second"])])
        result = itemizer.build_items(section, self.RULE)

        self.assertEqual([i["number"] for i in result["items"]], [1, 2])
        self.assertEqual(len(result["items"][0]["lines"]), 2)
        self.assertEqual(result["items"][0]["text_raw"], "1. First\ncontinuation")

    def test_fake_number_is_continuation(self):
        """编号不连续（75 之后出现 228）必须判为续行。

        真实案例 p27 blk15：页码 "pp. 223–228" 被行内断开，
        "228." 看起来像编号，其实是上一条的页码。
        """
        section = make_section([make_fragment(1, 0, [
            "75. Real entry",
            "Proceedings ..., pp. 223–",
            "228. (Best Paper Award)",
            "76. Next entry",
        ])])
        result = itemizer.build_items(section, self.RULE)

        self.assertEqual([i["number"] for i in result["items"]], [75, 76])
        self.assertEqual(len(result["items"][0]["lines"]), 3)
        self.assertTrue(any("number_out_of_sequence" in w for w in result["warnings"]))

    def test_without_sequence_check_every_number_is_new(self):
        rule = {"kind": "numbered", "require_sequence": False}
        section = make_section([make_fragment(1, 0, ["1. A", "5. B"])])
        result = itemizer.build_items(section, rule)
        self.assertEqual([i["number"] for i in result["items"]], [1, 5])

    def test_multiple_blocks_and_pages(self):
        section = make_section([
            make_fragment(1, 0, ["1. A"]),
            make_fragment(2, 5, ["continuation of A", "2. B"]),
        ])
        result = itemizer.build_items(section, self.RULE)
        first = result["items"][0]
        self.assertEqual(first["refs"]["pages"], [1, 2])
        self.assertEqual(first["refs"]["end"], {"page": 2, "block": 5, "line": 0})


class TestOtherStrategies(unittest.TestCase):
    def test_bullet(self):
        section = make_section([make_fragment(1, 0, ["⋆ One", "detail", "⋆ Two"])])
        result = itemizer.build_items(section, {"kind": "bullet"})
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual(result["items"][1]["text_raw"], "⋆ Two")

    def test_keyvalue(self):
        section = make_section([make_fragment(1, 0, ["Name: Long Cheng", "Citizen: P.R. China"])])
        result = itemizer.build_items(section, {"kind": "keyvalue"})
        self.assertEqual(len(result["items"]), 2)

    def test_subsection_heading_is_not_an_item(self):
        subsection = {"subsection_id": "S99.1", "title": "Edited Book",
                      "start": {"page": 1, "block": 1, "line": 0},
                      "fragment_ranges": [{"fragment_start": 1, "fragment_end": 2}]}
        section = make_section([
            make_fragment(1, 0, ["1. Before"]),
            make_fragment(1, 1, ["Edited Book:"]),
            make_fragment(1, 2, ["1. Inside"]),
        ], subsections=[subsection])
        result = itemizer.build_items(section, {"kind": "numbered", "require_sequence": True})

        # 子标题既不成条，也算不上"续行"
        self.assertEqual([i["number"] for i in result["items"]], [1, 1])
        self.assertEqual(result["items"][1]["subsection_id"], "S99.1")

    def test_leading_continuation_goes_to_unparsed(self):
        section = make_section([make_fragment(1, 0, ["orphan line", "1. First"])])
        result = itemizer.build_items(section, {"kind": "numbered", "require_sequence": True})
        self.assertEqual(len(result["unparsed"]), 1)
        self.assertEqual(result["unparsed"][0]["reason"], "no_item_start")
        self.assertEqual(len(result["items"]), 1)


class TestRealDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = pdf_reader.extract_document(INPUT_PDF)
        doc = sections.build_sections(raw)
        pubs = [s for s in doc["sections"] if s["section_type"] == "publications"][0]
        cls.result = itemizer.build_items(pubs, SECTION_ITEM_RULES["publications"])
        cls.section = pubs

    def test_item_count(self):
        self.assertEqual(len(self.result["items"]), 320)

    def test_numbers_continuous_per_subsection(self):
        by_sub: dict[str, list[int]] = {}
        for item in self.result["items"]:
            by_sub.setdefault(item["subsection_id"], []).append(item["number"])
        expected = {"S11.1": 2, "S11.2": 1, "S11.3": 6,
                    "S11.4": 188, "S11.5": 116, "S11.6": 7}
        for subsection_id, count in expected.items():
            with self.subTest(subsection=subsection_id):
                self.assertEqual(by_sub[subsection_id], list(range(1, count + 1)))

    def test_one_sequence_warning_only(self):
        self.assertEqual(len(self.result["warnings"]), 1)
        self.assertIn("expected 76, got 228", self.result["warnings"][0])

    def test_no_unparsed(self):
        self.assertEqual(self.result["unparsed"], [])

    def test_coverage(self):
        """条目行 + 子标题行 == 章节全部行，不重不漏。"""
        all_lines = {(f["page"], f["block"], n)
                     for f in self.section["content"]
                     for n in range(f["line_start"], f["line_end"] + 1)}
        covered = [(l["page"], l["block"], l["line"])
                   for item in self.result["items"] for l in item["lines"]]
        headings = {(s["start"]["page"], s["start"]["block"], s["start"]["line"])
                    for s in self.section["subsections"]}

        self.assertEqual(len(covered), len(set(covered)), "有行被两个条目共用")
        self.assertEqual(set(covered) | headings, all_lines)
        self.assertEqual(len(all_lines), 835)


if __name__ == "__main__":
    unittest.main()
