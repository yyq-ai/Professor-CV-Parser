"""Publications 解析器的测试：黄金样本 + 连字符 + 作者 + 统计。

黄金样本是人工和 PDF 原文逐条核对过的 6 条记录，
覆盖：正常期刊 / in press+DOI / 会议+奖项 / 编著书（无引号）/ 假编号 / 引号打错。

运行：python -m unittest tests.test_publication_parser -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import items, pdf_reader, sections, textjoin  # noqa: E402
from cvparser.config import INPUT_PDF  # noqa: E402


class TestNoteDoiSplit(unittest.TestCase):
    """括号里同时有 DOI 和其他信息时，两边都不能丢。"""

    def test_only_doi(self):
        from cvparser.parsers.publication_parser import _split_doi_from_note
        note, doi = _split_doi_from_note("DOI: 10.1109/MFI.2014.6997721")
        self.assertIsNone(note)
        self.assertEqual(doi, "10.1109/MFI.2014.6997721")

    def test_doi_plus_text(self):
        from cvparser.parsers.publication_parser import _split_doi_from_note
        note, doi = _split_doi_from_note("Best Paper Award, DOI: 10.1109/TII.2026.3749278")
        self.assertEqual(note, "Best Paper Award")
        self.assertEqual(doi, "10.1109/TII.2026.3749278")
    def test_no_doi(self):
        from cvparser.parsers.publication_parser import _split_doi_from_note
        note, doi = _split_doi_from_note("Best Paper Award")
        self.assertEqual(note, "Best Paper Award")
        self.assertIsNone(doi)


class TestTextJoin(unittest.TestCase):
    """连字符策略：能确定就处理，不能确定就保留并记复核。"""

    def setUp(self):
        self.vocab = {"intelligence", "light-based", "machine", "robotic"}

    def test_hyphenation_merged(self):
        self.assertEqual(
            textjoin.join_lines(["embodied intel-", "ligence,” Machine"], self.vocab),
            "embodied intelligence,” Machine",
        )

    def test_compound_kept(self):
        self.assertEqual(
            textjoin.join_lines(["binocular light-", "based sensor"], self.vocab),
            "binocular light-based sensor",
        )

    def test_uncertain_kept_and_reported(self):
        review = []
        result = textjoin.join_lines(["am-", "plification,"], self.vocab, review)
        self.assertEqual(result, "am-plification,")
        self.assertEqual(len(review), 1)
        self.assertEqual(review[0]["left"], "am")

    def test_page_range_with_en_dash(self):
        self.assertEqual(
            textjoin.join_lines(["pp. 223–", "228. (Best Paper Award)"], self.vocab),
            "pp. 223–228. (Best Paper Award)",
        )

    def test_plain_wrap_gets_space(self):
        self.assertEqual(
            textjoin.join_lines(["dexterous hand", "morphology"], self.vocab),
            "dexterous hand morphology",
        )

    def test_decision_overrides_vocabulary(self):
        """人工判定优先级高于词表推断。"""
        decisions = {("intel", "ligence"): "keep"}   # 词表本来会合并
        applied = []
        result = textjoin.join_lines(["embodied intel-", "ligence,”"],
                                     {"intelligence"},
                                     decisions=decisions, applied=applied)
        self.assertEqual(result, "embodied intel-ligence,”")
        self.assertEqual(applied[0]["decision"], "keep")

    def test_decision_merge_when_vocab_unknown(self):
        decisions = {("am", "plification"): "merge"}
        result = textjoin.join_lines(["optical am-", "plification,”"],
                                     set(), decisions=decisions)
        self.assertEqual(result, "optical amplification,”")


class TestRealDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = pdf_reader.extract_document(INPUT_PDF)
        sections_doc = sections.build_sections(raw)
        cls.doc = items.build_items(sections_doc, raw)
        # items 现在包含 work/education/publications 三类，按类型取 Publications
        cls.items = next(s for s in cls.doc["sections"]
                         if s["section_type"] == "publications")["items"]
        cls.by_ref = {(i["refs"]["start"]["page"], i["refs"]["start"]["block"]): i
                      for i in cls.items}

    def get(self, page, block):
        return self.by_ref[(page, block)]

    # ---------- 统计 ----------
    def test_totals(self):
        stats = self.doc["meta"]["stats"]
        self.assertEqual(len(self.items), 320)          # Publications 320 条不受影响
        self.assertEqual(stats["items"], 335)           # 全量：work 13 + education 2 + publications 320
        self.assertEqual(stats["by_subsection"],
                         {"S11.1": 2, "S11.2": 1, "S11.3": 6,
                          "S11.4": 188, "S11.5": 116, "S11.6": 7})

    def test_status_counts(self):
        """318 条 ok；2 条编著书因标题是推断的 → partial。"""
        statuses = {}
        for item in self.items:
            statuses[item["parse_status"]] = statuses.get(item["parse_status"], 0) + 1
        self.assertEqual(statuses, {"ok": 318, "partial": 2})
        self.assertNotIn("needs_review", statuses)

    def test_review_required_count(self):
        """连字符已按审核结论固化，待人工确认只剩 2 条编著书。"""
        review = self.doc["meta"]["stats"]["review"]
        self.assertEqual(review["required"], 2)
        self.assertEqual(review["by_reason"], {"title_inferred_from_eds": 2})

    def test_every_item_has_review_block(self):
        for item in self.items:
            self.assertIn("required", item["review"])
            self.assertIn("reasons", item["review"])

    def test_core_field_coverage(self):
        for field in ("title", "venue", "year"):
            filled = sum(1 for i in self.items if i["fields"][field])
            with self.subTest(field=field):
                self.assertEqual(filled, 320)

    # ---------- 黄金样本 ----------
    def test_normal_journal_entry(self):
        """p13 blk14：跨行断词 + accepted（无卷期页）。"""
        item = self.get(13, 14)
        fields = item["fields"]

        self.assertEqual(fields["title"],
                         "Torque-sensorless physical human-robot interaction in compliant robotic joints")
        self.assertEqual(fields["venue"], "IEEE Robotics and Automation Letters")
        self.assertEqual(fields["year"], 2026)
        self.assertEqual(fields["venue_type"], "journal")
        self.assertIsNone(fields["volume"])
        self.assertEqual(fields["note"], "accepted")
        self.assertEqual([a["name"] for a in fields["authors"]],
                         ["Zhenghua Ma", "Long Cheng", "Zhongyi Li", "Xinyu Wu", "Weihai Chen"])

    def test_in_press_with_doi(self):
        """p13 blk15：in press + DOI。"""
        item = self.get(13, 15)
        fields = item["fields"]
        self.assertEqual(fields["doi"], "10.1109/TII.2026.3749278")
        self.assertEqual(fields["note"], "in press")
        self.assertEqual(fields["year"], 2026)

    def test_conference_with_award(self):
        """p24 blk2：会议 + Best Paper Award + Real-time 保留连字符。"""
        item = self.get(24, 2)
        fields = item["fields"]

        self.assertEqual(fields["venue_type"], "conference")
        self.assertIn("Real-time Computing and Robotics", fields["venue"])
        self.assertNotIn("Ålesund", fields["venue"])          # 地点被剥掉
        self.assertEqual(fields["note"], "Best Paper Award")
        self.assertEqual(fields["year"], 2024)
        self.assertEqual(len(fields["authors"]), 7)

    def test_edited_book_without_quotes(self):
        """p13 blk2：编著书没有引号，标题从 "(Eds)" 后面推断，且必须标记待确认。"""
        item = self.get(13, 2)
        fields = item["fields"]

        self.assertEqual(fields["title"], "Neural Information Processing")
        self.assertEqual(fields["venue"], "Springer Lecture Notes in Computer Science")
        self.assertEqual(fields["volume"], "11301-11307")
        self.assertEqual(fields["venue_type"], "edited_book")

        # 推断标题不能算"完全成功"：必须带 title_source 与 review 标记
        self.assertEqual(item["parse_status"], "partial")
        self.assertEqual(item["title_source"], "eds_inferred")
        self.assertTrue(item["review"]["required"])
        self.assertIn("title_inferred_from_eds", item["review"]["reasons"])
        self.assertTrue(item["review"]["evidence"].startswith("(Eds) 之后原文："))
        self.assertIn("no_quoted_title", item["warnings"])

    def test_doi_in_parentheses(self):
        """p28 blk8：DOI 写在句末括号里，要提到 doi 字段，且不能带右括号。"""
        item = self.get(28, 8)
        self.assertEqual(item["fields"]["doi"], "10.1109/MFI.2014.6997721")
        self.assertIsNone(item["fields"]["note"])   # 括号里只有 DOI，没有别的信息
        # 但括号原文必须完整保留，不能因为抽走 DOI 就丢
        self.assertEqual(item["fields"]["note_raw"], "DOI: 10.1109/MFI.2014.6997721")

    def test_fake_number_absorbed(self):
        """p27 blk15：228. 是页码续行，必须并入第 75 条。"""
        item = self.get(27, 15)
        fields = item["fields"]

        self.assertEqual(item["number"], 75)
        self.assertEqual(len(item["lines"]), 3)
        self.assertEqual(fields["pages"], "223–228")
        self.assertEqual(fields["note"], "Best Paper Award")
        self.assertEqual(fields["year"], 2016)

    def test_loose_closing_quote(self):
        """p22 blk13：收尾引号打成 ’（U+2019），仍要能切出标题。"""
        item = self.get(22, 13)
        self.assertTrue(item["fields"]["title"].startswith(
            "Application of the redundant servomotor approach"))
        self.assertEqual(item["fields"]["venue"], "Mechanism and Machine Theory")

    # ---------- 通用规则 ----------
    def test_year_is_the_last_one(self):
        """会议名里常带年份（The 2024 IEEE ...），出版年应取最后一个。"""
        item = self.get(24, 2)
        self.assertEqual(item["fields"]["year"], 2024)

    def test_author_with_initials_not_split(self):
        """Andrew C.S. Leung 里的点不能被当分隔符。"""
        item = self.get(13, 2)
        names = [a["name"] for a in item["fields"]["authors"]]
        self.assertIn("Andrew C.S. Leung", names)

    def test_self_always_flagged(self):
        for item in self.items:
            self.assertTrue(any(a["is_self"] for a in item["fields"]["authors"]),
                            item["item_id"])

    def test_self_bold_detection(self):
        """本人姓名在 PDF 里是加粗的，应能通过 span 判断出来。"""
        missing = [i["item_id"] for i in self.items
                   if not any(a.get("bold") for a in i["fields"]["authors"])]
        self.assertEqual(missing, [])

    def test_hyphen_decisions_applied(self):
        """13 条判定已固化：7 条合并、6 条保留；不再有待复核项。"""
        decisions = self.doc["hyphen_decisions"]
        self.assertEqual(len(decisions), 13)
        self.assertEqual(self.doc["hyphen_review"], [])

        merged = [d for d in decisions if d["decision"] == "merge"]
        kept = [d for d in decisions if d["decision"] == "keep"]
        self.assertEqual(len(merged), 7)
        self.assertEqual(len(kept), 6)

        by_id = {item["item_id"]: item for item in self.items}
        # 合并的：标题里不该再有断行形态，但 text_raw 必须保留原始连字符（跨行形式）
        for decision in merged:
            item = by_id[decision["item_id"]]
            self.assertNotIn(decision["from"], item["fields"]["title"])
            self.assertIn(f"{decision['left']}-\n{decision['right']}", item["text_raw"])
        # 保留的：标题里仍是连字符形态
        for decision in kept:
            item = by_id[decision["item_id"]]
            self.assertIn(decision["from"], item["fields"]["title"])

    # ---------- 可追溯性 ----------
    def test_every_item_traces_back(self):
        for item in self.items:
            with self.subTest(item=item["item_id"]):
                self.assertIn("start", item["refs"])
                self.assertIn("end", item["refs"])
                self.assertTrue(item["refs"]["pages"])
                self.assertTrue(item["text_raw"])
                self.assertTrue(item["text_normalized"])
                # 规范化文本不能丢字：只允许增删空格、换行、连字符
                def strip(value):
                    return value.replace("\n", "").replace(" ", "").replace("-", "")

                self.assertEqual(strip(item["text_raw"]), strip(item["text_normalized"]))


if __name__ == "__main__":
    unittest.main()
