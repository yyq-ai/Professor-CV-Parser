"""uid 稳定性测试（跨版本不变的主键）。

背景：
    id 由"年份 + 标题"派生，导师改一次标题，id 就变，后台的修改会失联。
    uid 是登记簿分配的序号，靠"指纹 → 标题相似度"匹配来跨版本保持。

运行：python -m unittest tests.test_uid -v
"""

import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser.ids import IdRegistry, fingerprint  # noqa: E402


class TestUidStability(unittest.TestCase):
    def setUp(self):
        self.reg = IdRegistry()

    def test_case_change_keeps_uid(self):
        """只改大小写/标点 —— 同一条记录，uid 不能变。"""
        fp1 = fingerprint({"year": 2018, "title": "Neural Information Processing"})
        uid1 = self.reg.uid_for(fp1, prefix="pub", year=2018, title="Neural Information Processing")

        fp2 = fingerprint({"year": 2018, "title": "NEURAL INFORMATION PROCESSING"})
        uid2 = self.reg.uid_for(fp2, prefix="pub", year=2018, title="NEURAL INFORMATION PROCESSING")

        self.assertEqual(uid1, uid2)

    def test_exact_fingerprint_reuses_uid(self):
        fp = fingerprint({"doi": "10.1000/xyz", "year": 2020, "title": "Some Paper"})
        uid1 = self.reg.uid_for(fp, prefix="pub", year=2020, title="Some Paper", doi="10.1000/xyz")
        uid2 = self.reg.uid_for(fp, prefix="pub", year=2020, title="Some Paper", doi="10.1000/xyz")
        self.assertEqual(uid1, uid2)

    def test_unrelated_title_gets_new_uid(self):
        """完全不同的论文，即使同年同栏目，也不能合并。"""
        fp1 = fingerprint({"year": 2018, "title": "Neural Information Processing"})
        uid1 = self.reg.uid_for(fp1, prefix="pub", year=2018, title="Neural Information Processing")

        fp2 = fingerprint({"year": 2018, "title": "A Completely Different Paper About Robotics"})
        uid2 = self.reg.uid_for(fp2, prefix="pub", year=2018,
                                title="A Completely Different Paper About Robotics")

        self.assertNotEqual(uid1, uid2)

    def test_different_year_never_merges(self):
        """标题一模一样但年份不同 —— 视为两条，不跨年合并。"""
        fp1 = fingerprint({"year": 2018, "title": "Rehabilitation Robot Control"})
        uid1 = self.reg.uid_for(fp1, prefix="pub", year=2018, title="Rehabilitation Robot Control")
        fp2 = fingerprint({"year": 2019, "title": "Rehabilitation Robot Control"})
        uid2 = self.reg.uid_for(fp2, prefix="pub", year=2019, title="Rehabilitation Robot Control")
        self.assertNotEqual(uid1, uid2)

    def test_uids_are_unique_per_prefix(self):
        for i in range(20):
            self.reg.uid_for(f"fp{i}", prefix="pub", year=2020, title=f"Paper number {i}")
        self.assertEqual(len(self.reg.uids), 20)

    def test_roundtrip_through_json(self):
        """保存 → 重新加载后，uid 映射仍然有效。"""
        import json

        fp = fingerprint({"year": 2021, "title": "Dexterous Hand Design"})
        uid = self.reg.uid_for(fp, prefix="pub", year=2021, title="Dexterous Hand Design")

        # 不用 tempfile：沙箱不允许删除系统临时目录，会 PermissionError
        path = PROJECT_ROOT / ".tmp" / "uid-registry-test.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.reg.save(path)
            reloaded = IdRegistry.load(path)
            again = reloaded.uid_for(fp, prefix="pub", year=2021, title="Dexterous Hand Design")
            self.assertEqual(uid, again)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema"], 2)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
