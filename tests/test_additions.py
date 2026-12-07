"""cms/additions.json（手动新增）的转换测试。

规则：缺关键字段的条目跳过、类型非法回落到 journal、uid 形如 manual:0001、
文本条目按栏目分组且 page=0（表示不来自 PDF）。

运行：python -m unittest tests.test_additions -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import additions  # noqa: E402


class TestPublications(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(additions.publications(additions.empty()), [])

    def test_full_record(self):
        doc = {
            "publications": [
                {
                    "group": "journal",
                    "year": "2026",
                    "title": "A New Paper",
                    "authors": "Alice Zhang, Long Cheng",
                    "venue": "IEEE T-RO",
                    "note": "accepted",
                }
            ]
        }
        items = additions.publications(doc)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["uid"], "manual:0001")
        self.assertEqual(item["id"], "pub:manual-1")
        self.assertEqual(item["data"]["year"], 2026)
        self.assertEqual([a["name"] for a in item["data"]["authors"]], ["Alice Zhang", "Long Cheng"])
        self.assertEqual(item["source"]["pages"], [])
        self.assertIn("manual_entry", item["review"]["reasons"])

    def test_missing_required_is_skipped(self):
        doc = {
            "publications": [
                {"year": "2026", "venue": "X"},          # 缺标题
                {"year": "2026", "title": "Y"},          # 缺期刊
                {"title": "Z", "venue": "W"},            # 缺年份
                {"year": "abc", "title": "Q", "venue": "R"},  # 年份不是数字
            ]
        }
        self.assertEqual(additions.publications(doc), [])

    def test_invalid_group_falls_back(self):
        doc = {
            "publications": [
                {"group": "nonsense", "year": "2024", "title": "T", "venue": "V"}
            ]
        }
        self.assertEqual(additions.publications(doc)[0]["group"], "journal")

    def test_order_is_sequential(self):
        doc = {
            "publications": [
                {"year": "2024", "title": "A", "venue": "V"},
                {"year": "2025", "title": "B", "venue": "V"},
            ]
        }
        items = additions.publications(doc, start_order=10)
        self.assertEqual([i["order"] for i in items], [10, 11])
        self.assertEqual([i["uid"] for i in items], ["manual:0001", "manual:0002"])


class TestText(unittest.TestCase):
    def test_grouped_by_section(self):
        doc = {
            "text": [
                {"section": "awards", "value": "New award"},
                {"section": "awards", "value": "Another award"},
                {"section": "projects", "value": "New project"},
            ]
        }
        grouped = additions.raw_blocks(doc)
        self.assertEqual(list(grouped), ["awards", "projects"])
        self.assertEqual(len(grouped["awards"]), 2)
        self.assertEqual(grouped["awards"][0]["page"], 0)
        self.assertTrue(grouped["awards"][0]["id"].startswith("raw:awards:manual-"))

    def test_blank_rows_ignored(self):
        doc = {"text": [{"section": "", "value": "x"}, {"section": "awards", "value": "  "}]}
        self.assertEqual(additions.raw_blocks(doc), {})


if __name__ == "__main__":
    unittest.main()
