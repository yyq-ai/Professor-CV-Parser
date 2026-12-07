"""profile 加载与兜底行为的测试。

profile 是"这份 CV 的专属配置"。它一旦读错，整条解析链的路都会走错，
所以这里专门测：默认值合并、必填校验、错误提示。

运行：python -m unittest tests.test_profile -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import profile as profile_mod  # noqa: E402


class TestProfile(unittest.TestCase):
    def test_loads_long_cheng(self):
        p = profile_mod.load("long-cheng")
        self.assertEqual(p.self_name, "Long Cheng")
        self.assertEqual(len(p.expected_sections), 12)
        self.assertEqual(p.expected_sections[0], ("Basic Information", "basic_info"))

    def test_hyphen_keys_become_tuples(self):
        """JSON 里是 "am|plification"，加载后要变回元组，供解析器直接用。"""
        p = profile_mod.load("long-cheng")
        self.assertIn(("am", "plification"), p.hyphen_decisions)
        self.assertEqual(p.hyphen_decisions[("series", "parallel")], "keep")

    def test_missing_profile_lists_options(self):
        with self.assertRaises(profile_mod.ProfileError) as ctx:
            profile_mod.load("does-not-exist")
        self.assertIn("long-cheng", str(ctx.exception))

    def test_defaults_fill_missing_keys(self):
        """只写必填字段（pdf）也应该能加载，其余走默认值。"""
        merged = profile_mod._merge(
            profile_mod.DEFAULTS,
            {"id": "minimal", "pdf": "input/x.pdf"},
        )
        p = profile_mod.Profile(merged, PROJECT_ROOT / "profiles" / "minimal.json")
        self.assertEqual(p.output_dir, "output")
        self.assertEqual(p.layout["header_min_size"], 15.0)
        self.assertEqual(p.expected_sections, [])

    def test_pdf_is_required(self):
        (PROJECT_ROOT / "profiles").mkdir(exist_ok=True)
        tmp = PROJECT_ROOT / "profiles" / "_tmp_no_pdf.json"
        tmp.write_text('{"id": "_tmp_no_pdf"}', encoding="utf-8")
        try:
            with self.assertRaises(profile_mod.ProfileError) as ctx:
                profile_mod.load("_tmp_no_pdf")
            self.assertIn("pdf", str(ctx.exception))
        finally:
            tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
