"""批量导入（PDF → 表格 → additions）的测试。

覆盖三件最容易出错的事：
    1. 编号前的封面内容不能被当成一条论文
    2. 重复条目要跳过（按年份+标题）
    3. 导入默认是 draft，构建时不上线

运行：python -m unittest tests.test_bulk -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import bulk  # noqa: E402


def page(lines: list[str], page_no: int = 1) -> dict:
    """造一个最小页面结构：一行一个 span。"""
    return {
        "page": page_no,
        "blocks": [
            {
                "block": 0,
                "lines": [{"spans": [{"text": line}]} for line in lines],
            }
        ],
    }


class TestEntriesFromPages(unittest.TestCase):
    def test_preamble_before_first_number_is_dropped(self):
        pages = [
            page(["Dr. Long Cheng", "Curriculum Vitae", "Basic Information", "1. Paper one", "cont"]),
            page(["2. Paper two", "3. Paper three"]),
        ]
        entries = bulk._entries_from_pages(pages)
        self.assertEqual(len(entries), 3)
        self.assertIn("Paper one", entries[0]["lines"][0])
        self.assertIn("cont", entries[0]["lines"])

    def test_no_numbering_falls_back_to_blocks(self):
        pages = [
            page(["alpha beta"]),
            page(["gamma"]),
        ]
        entries = bulk._entries_from_pages(pages)
        self.assertEqual(len(entries), 2)


class TestMergeRows(unittest.TestCase):
    def base_doc(self):
        return {"publications": [], "text": []}

    def test_new_row_becomes_draft(self):
        rows = [
            {
                "group": "journal",
                "year": "2027",
                "title": "A Paper",
                "venue": "IEEE T-RO",
            }
        ]
        doc, report = bulk.merge_rows(rows, self.base_doc())
        self.assertEqual(report["added"], 1)
        self.assertEqual(doc["publications"][0]["status"], "draft")

    def test_approve_flag_skips_draft(self):
        rows = [{"group": "journal", "year": "2027", "title": "A", "venue": "V"}]
        doc, _ = bulk.merge_rows(rows, self.base_doc(), approve=True)
        self.assertNotEqual(doc["publications"][0].get("status"), "draft")

    def test_duplicate_is_skipped(self):
        rows = [{"group": "journal", "year": "2027", "title": "Same Paper", "venue": "V"}]
        doc, report = bulk.merge_rows(rows, self.base_doc(), skip_keys={bulk._key(rows[0])})
        self.assertEqual(report["duplicate"], 1)
        self.assertEqual(doc["publications"], [])

    def test_missing_fields_are_reported(self):
        rows = [
            {"year": "2027", "title": "", "venue": "V"},
            {"year": "2027", "title": "T", "venue": ""},
            {"year": "abc", "title": "T", "venue": "V"},
        ]
        _, report = bulk.merge_rows(rows, self.base_doc())
        self.assertEqual(len(report["invalid"]), 3)

    def test_text_row(self):
        rows = [{"group": "text", "venue": "awards", "title": "New award"}]
        doc, report = bulk.merge_rows(rows, self.base_doc())
        self.assertEqual(report["added"], 1)
        self.assertEqual(doc["text"][0], {"section": "awards", "value": "New award"})


class TestRoundTrip(unittest.TestCase):
    def test_csv_roundtrip(self):
        rows = [
            {
                "group": "journal",
                "year": "2027",
                "title": "A, B",
                "authors": "X; Y",
                "venue": "V",
                "volume": "",
                "issue": "",
                "pages": "",
                "doi": "",
                "note": "",
                "status": "draft",
            }
        ]
        text = bulk.to_csv_text(rows)
        path = PROJECT_ROOT / ".tmp" / "test-roundtrip.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8-sig")
        try:
            back = bulk.read_csv(path)
            self.assertEqual(len(back), 1)
            self.assertEqual(back[0]["title"], "A, B")
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
