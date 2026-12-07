"""cms/edits.json → 覆盖表 的转换测试。

后台（Pages CMS）写的是列表结构，解析器需要把它变成"按 uid 的字段覆盖"。
这里测四件事：空值不覆盖、年份转数字、隐藏/确认、与 overrides.json 合并。

运行：python -m unittest tests.test_edits -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import overrides  # noqa: E402


class TestFromEdits(unittest.TestCase):
    def test_empty_edits(self):
        self.assertEqual(overrides.from_edits({"edits": []})["overrides"], {})

    def test_blank_fields_are_ignored(self):
        """后台留空的字段不能把原文清掉。"""
        table = overrides.from_edits(
            {"edits": [{"uid": "pub:0001", "title": "", "note": "   "}]}
        )
        self.assertEqual(table["overrides"], {})

    def test_title_and_venue_paths(self):
        table = overrides.from_edits(
            {"edits": [{"uid": "pub:0001", "title": "New Title", "venue": "Automatica"}]}
        )
        sets = table["overrides"]["pub:0001"]["set"]
        self.assertEqual(sets["data.title"], "New Title")
        self.assertEqual(sets["data.venue.name"], "Automatica")

    def test_year_becomes_int(self):
        table = overrides.from_edits({"edits": [{"uid": "pub:0001", "year": "2024"}]})
        self.assertEqual(table["overrides"]["pub:0001"]["set"]["data.year"], 2024)

    def test_hidden_maps_to_delete(self):
        table = overrides.from_edits({"edits": [{"uid": "pub:0001", "hidden": True}]})
        self.assertTrue(table["overrides"]["pub:0001"]["delete"])

    def test_confirm_flag(self):
        table = overrides.from_edits({"edits": [{"uid": "pub:0001", "confirm": True}]})
        self.assertTrue(table["overrides"]["pub:0001"]["confirm"])

    def test_uid_is_required(self):
        table = overrides.from_edits({"edits": [{"title": "No uid"}, {"uid": "  ", "title": "x"}]})
        self.assertEqual(table["overrides"], {})

    def test_merge_keeps_both_sources(self):
        base = {"schema": 1, "overrides": {"pub:0001": {"confirm": True}}}
        extra = overrides.from_edits({"edits": [{"uid": "pub:0001", "title": "From CMS"}]})
        merged = overrides.merge(base, extra)
        entry = merged["overrides"]["pub:0001"]
        self.assertTrue(entry["confirm"])
        self.assertEqual(entry["set"]["data.title"], "From CMS")


if __name__ == "__main__":
    unittest.main()
