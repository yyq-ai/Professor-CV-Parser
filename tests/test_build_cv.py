"""Phase 4 的测试：ID 稳定性、人工覆盖、cv.json 构建、校验。

分四组：
    TestIds         纯单元：指纹、slug、注册表（不碰 PDF）
    TestOverrides   纯单元：字段级覆盖 / 删除 / 确认 / 未匹配
    TestBuildReal   端到端：跑完整流水线，断言 cv.json 的结构与统计
    TestValidate    校验器：正常通过、故意造错能报出来

运行：python -m unittest tests.test_build_cv -v
"""

import copy
import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import (  # noqa: E402
    build_cv,
    ids,
    items as items_builder,
    overrides as overrides_mod,
    pdf_reader,
    sections as sections_builder,
    validate_cv,
)
from cvparser.config import INPUT_PDF  # noqa: E402


# ---------------- 单元：ID ----------------

class TestIds(unittest.TestCase):
    def test_slugify_cuts_at_word_boundary(self):
        slug = ids.slugify("Torque-sensorless physical human-robot interaction in compliant joints", 40)
        self.assertLessEqual(len(slug), 40)
        self.assertFalse(slug.endswith("-"))
        self.assertIn("torque", slug)

    def test_fingerprint_prefers_doi(self):
        fp = ids.fingerprint({"doi": "10.1109/TII.2026.1", "year": 2026, "title": "X"})
        self.assertEqual(fp, "doi:10.1109/tii.2026.1")

    def test_fingerprint_falls_back_to_year_title(self):
        fp = ids.fingerprint({"doi": None, "year": 2026, "title": "Some Paper"})
        self.assertEqual(fp, "title:2026:some-paper")

    def test_assign_is_stable(self):
        registry = ids.IdRegistry()
        fingerprint = "title:2026:some-paper"
        proposed = ids.build_id("pub", {"year": 2026, "title": "Some Paper"})

        first, new1 = registry.assign(fingerprint, proposed)
        second, new2 = registry.assign(fingerprint, proposed)

        self.assertEqual(first, second)
        self.assertTrue(new1)
        self.assertFalse(new2, "同一个指纹第二次分配不应产生新记录")

    def test_collision_gets_suffix(self):
        registry = ids.IdRegistry()
        proposed = "pub:2026:same-title"
        a, _ = registry.assign("fp-a", proposed)
        b, _ = registry.assign("fp-b", proposed)
        self.assertEqual(a, "pub:2026:same-title")
        self.assertEqual(b, "pub:2026:same-title-2")

    def test_orphaned(self):
        registry = ids.IdRegistry()
        registry.assign("fp-a", "pub:2026:a")
        registry.assign("fp-b", "pub:2026:b")
        orphans = registry.orphaned({"fp-a"})
        self.assertEqual([o["id"] for o in orphans], ["pub:2026:b"])


# ---------------- 单元：覆盖 ----------------

class TestOverrides(unittest.TestCase):
    def make_item(self):
        return {"id": "pub:2026:x", "review": {"status": "inferred", "reasons": ["a"]},
                "data": {"title": "Old"}, "source": {"refs": [{}], "raw_text": "raw"}}

    def test_set_dotted_path(self):
        item = self.make_item()
        overrides_mod.apply_to_item(item, {"set": {"data.title": "New"}})
        self.assertEqual(item["data"]["title"], "New")

    def test_unset_sets_null(self):
        item = self.make_item()
        overrides_mod.apply_to_item(item, {"unset": ["data.title"]})
        self.assertIsNone(item["data"]["title"])

    def test_confirm_clears_review(self):
        item = self.make_item()
        overrides_mod.apply_to_item(item, {"confirm": True})
        self.assertEqual(item["review"]["status"], "ok")
        self.assertEqual(item["review"]["reasons"], [])
        self.assertTrue(item["review"]["confirmed"])

    def test_delete_removes_and_updates_count(self):
        collections = [{"key": "work", "items": [self.make_item()], "item_count": 1}]
        collections, _profile, report = overrides_mod.apply(
            collections, {}, {"overrides": {"pub:2026:x": {"delete": True}}})
        self.assertEqual(collections[0]["items"], [])
        self.assertEqual(collections[0]["item_count"], 0)
        self.assertEqual(report["deleted"][0]["id"], "pub:2026:x")

    def test_unapplied_reported(self):
        collections, _profile, report = overrides_mod.apply(
            collections=[], profile={},
            table={"overrides": {"nope": {"set": {"x": 1}}}})
        self.assertEqual(report["unapplied"][0]["reason"], "id_not_found")


# ---------------- 端到端 ----------------

class TestBuildReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = pdf_reader.extract_document(INPUT_PDF)
        sections_doc = sections_builder.build_sections(raw)
        items_doc = items_builder.build_items(sections_doc, raw)
        cls.sections_doc = sections_doc
        cls.items_doc = items_doc
        cls.registry = ids.IdRegistry()
        cls.cv, cls.report = build_cv.build(sections_doc, items_doc, cls.registry,
                                            overrides_mod.empty())
        cls.publications = next(c for c in cls.cv["collections"] if c["key"] == "publications")

    def test_collections(self):
        keys = [c["key"] for c in self.cv["collections"]]
        self.assertEqual(keys, ["work", "education", "research_interests", "publications"])
        self.assertNotIn("basic_info", keys)      # 折进 profile

    def test_totals(self):
        stats = self.cv["stats"]
        self.assertEqual(stats["items"], 340)
        self.assertEqual(stats["by_collection"],
                         {"work": 13, "education": 2, "research_interests": 5, "publications": 320})
        self.assertEqual(stats["raw_sections"], 7)
        self.assertEqual(stats["raw_blocks"], 408)

    def test_raw_sections_shape(self):
        keys = [s["key"] for s in self.cv["raw_sections"]]
        self.assertEqual(keys, ["professional_activities", "projects", "teaching",
                                "awards", "students", "patents", "references"])
        block = self.cv["raw_sections"][0]["blocks"][0]
        self.assertTrue(block["id"].startswith("raw:"))
        self.assertRegex(block["id"], r":p\d+-b\d+$")   # 位置标识符：页码+块号
        self.assertTrue(block["raw_text"])
        self.assertIsNotNone(block["page"])
        self.assertIsNotNone(block["block"])
        self.assertEqual(len(block["lines"]), 2)

    def test_publication_groups(self):
        groups = self.publications["groups"]
        self.assertEqual(sum(g["count"] for g in groups), 320)
        counts = {g["key"]: g["count"] for g in groups}
        self.assertEqual(counts, {"edited_book": 2, "book_chapter": 1, "editorial": 6,
                                  "journal": 188, "conference": 116, "chinese_journal": 7})

    def test_publication_item_shape(self):
        item = self.publications["items"][9]
        self.assertTrue(item["id"].startswith("pub:"))
        self.assertEqual(item["group"], "journal")
        self.assertEqual(item["data"]["year"], 2026)
        self.assertTrue(item["source"]["raw_text"])
        self.assertEqual(item["source"]["refs"][0]["page"], 13)
        self.assertIn("authors", item["data"])
        self.assertTrue(any(a["is_self"] for a in item["data"]["authors"]))

    def test_profile(self):
        profile = self.cv["profile"]
        contact = profile["contact"]
        self.assertEqual(profile["title"], "Distinguished Professor")
        self.assertEqual(len(profile["affiliations"]), 2)
        self.assertEqual(profile["affiliations"][0]["role"], "Distinguished Professor")
        self.assertEqual(profile["inference"]["title"]["from"], "work")
        self.assertEqual(profile["name"]["display"], "Long Cheng")
        self.assertEqual(profile["name"]["family"], "Cheng")
        self.assertEqual(contact["emails"], ["chenglong@ucas.ac.cn", "long.cheng.1982@gmail.com"])
        self.assertEqual(contact["phones"], ["86-10-82544741", "86-10-88256540"])
        self.assertEqual(contact["fax"], "86-10-82544531")      # 去掉了 "(office)"
        self.assertEqual(contact["orcid"], "0000-0001-7565-8788")
        self.assertIn("scholar.google", contact["scholar"])
        address = contact["address"]
        self.assertEqual(address["room"], "317")
        self.assertEqual(address["building"], "Zonghe Building")
        self.assertEqual(address["postcode"], "100049")
        self.assertTrue(address["raw"].startswith("Room 317"))

    def test_every_item_traceable(self):
        for collection in self.cv["collections"]:
            for item in collection["items"]:
                with self.subTest(item=item["id"]):
                    self.assertTrue(item["source"]["refs"])
                    self.assertTrue(item["source"]["raw_text"])
                    self.assertTrue(item["source"]["pages"])

    def test_work_records(self):
        work = next(c for c in self.cv["collections"] if c["key"] == "work")
        self.assertEqual(len(work["items"]), 13)
        first = work["items"][0]["data"]
        self.assertEqual(first["position"], "Distinguished Professor")
        self.assertEqual(first["organization"], "University of Chinese Academy of Sciences")
        self.assertEqual(first["department"], "School of Artificial Intelligence")
        self.assertEqual(first["location"], "Beijing, China")
        self.assertTrue(first["current"])
        self.assertEqual(first["start"], {"raw": "2025. 10", "year": 2025, "month": 10})

    def test_single_date_semantics(self):
        """单日期条目：end=null 且 current=false，dates_status 明确标 single_date。

        不能理解为"已结束"，也不能推断区间 —— 这是 Schema 里写死的语义。
        """
        work = next(c for c in self.cv["collections"] if c["key"] == "work")
        singles = [i for i in work["items"] if i["data"]["dates_status"] == "single_date"]
        self.assertEqual(len(singles), 3)
        for item in singles:
            self.assertIsNone(item["data"]["end"])
            self.assertFalse(item["data"]["current"])

        open_ended = [i for i in work["items"] if i["data"]["dates_status"] == "open_ended"]
        self.assertEqual(len(open_ended), 2)
        for item in open_ended:
            self.assertTrue(item["data"]["current"])
            self.assertIsNone(item["data"]["end"])

    def test_education_records(self):
        education = next(c for c in self.cv["collections"] if c["key"] == "education")
        self.assertEqual(len(education["items"]), 2)
        phd = education["items"][0]["data"]
        self.assertEqual(phd["degree"], "Ph.D. Degree")
        self.assertEqual(phd["degree_level"], "phd")
        self.assertEqual(phd["major"], "Control Theory and Control Engineering")
        self.assertEqual(phd["institution"], "Institute of Automation, Chinese Academy of Sciences")
        self.assertIn("Prof. Min Tan", phd["advisors"])
        self.assertIn("Graduated with honor", phd["honors"])

    def test_ids_unique(self):
        seen = set()
        for collection in self.cv["collections"]:
            for item in collection["items"]:
                self.assertNotIn(item["id"], seen)
                seen.add(item["id"])
        raw_ids = [b["id"] for s in self.cv["raw_sections"] for b in s["blocks"]]
        self.assertEqual(len(seen), 340)
        self.assertEqual(len(raw_ids), 408)
        self.assertEqual(len(set(raw_ids)), 408)

    def test_idempotent(self):
        registry = ids.IdRegistry()
        first, _ = build_cv.build(self.sections_doc, self.items_doc, registry, overrides_mod.empty())
        registry2 = ids.IdRegistry()
        second, _ = build_cv.build(self.sections_doc, self.items_doc, registry2, overrides_mod.empty())

        a, b = copy.deepcopy(first), copy.deepcopy(second)
        a.pop("generated_at")
        b.pop("generated_at")
        self.assertEqual(json.dumps(a, sort_keys=True, ensure_ascii=False),
                         json.dumps(b, sort_keys=True, ensure_ascii=False))

    def test_validation_clean(self):
        report = validate_cv.validate(self.cv, self.report)
        self.assertTrue(report["ok"], report["errors"])
        codes = {w["code"] for w in report["warnings"]}
        self.assertIn("inferred_titles", codes)


# ---------------- 校验器 ----------------

class TestValidate(unittest.TestCase):
    def base_cv(self):
        return {
            "schema_version": "1.0.0",
            "generated_at": "2026-01-01T00:00:00+08:00",
            "source": {"pdf": {"sha256": "abc", "pages": 1}, "pipeline": {}},
            "profile": {"name": {"display": "X"}, "contact": {"emails": ["a@b.c"], "address": {}}},
            "raw_sections": [],
            "collections": [
                {"key": "publications", "item_count": 1, "groups": [{"key": "journal", "title": "J", "count": 1}],
                 "items": [{"id": "pub:1", "review": {"status": "ok", "reasons": []},
                            "source": {"refs": [{"page": 1}], "raw_text": "x"},
                            "data": {"title": "T", "venue": {"name": "V"}, "year": 2020, "authors": []}}]},
            ],
            "stats": {},
        }

    def test_duplicate_id_detected(self):
        cv = self.base_cv()
        dup = copy.deepcopy(cv["collections"][0]["items"][0])
        cv["collections"][0]["items"].append(dup)
        cv["collections"][0]["item_count"] = 2
        cv["collections"][0]["groups"][0]["count"] = 2
        report = validate_cv.validate(cv)
        self.assertFalse(report["ok"])
        self.assertIn("duplicate_id", [e["code"] for e in report["errors"]])

    def test_missing_raw_text_detected(self):
        cv = self.base_cv()
        cv["collections"][0]["items"][0]["source"]["raw_text"] = ""
        report = validate_cv.validate(cv)
        self.assertIn("missing_raw_text", [e["code"] for e in report["errors"]])

    def test_dates_status_conflict(self):
        cv = self.base_cv()
        cv["collections"].append({
            "key": "work", "item_count": 1, "items": [{
                "id": "work:2015:x", "review": {"status": "ok", "reasons": []},
                "source": {"refs": [{"page": 1}], "raw_text": "x"},
                "data": {"position": "X", "dates_status": "open_ended",
                         "current": False, "end": None}}]})
        report = validate_cv.validate(cv)
        self.assertIn("dates_status_conflict", [e["code"] for e in report["errors"]])

    def test_invalid_dates_status(self):
        cv = self.base_cv()
        cv["collections"].append({
            "key": "work", "item_count": 1, "items": [{
                "id": "work:2015:y", "review": {"status": "ok", "reasons": []},
                "source": {"refs": [{"page": 1}], "raw_text": "x"},
                "data": {"position": "Y", "dates_status": "forever"}}]})
        report = validate_cv.validate(cv)
        self.assertIn("invalid_dates_status", [e["code"] for e in report["errors"]])

    def test_count_mismatch_detected(self):
        cv = self.base_cv()
        cv["collections"][0]["item_count"] = 5
        report = validate_cv.validate(cv)
        self.assertIn("item_count_mismatch", [e["code"] for e in report["errors"]])


# ---------------- 同名冲突 ----------------

class TestDuplicateTitleConflict(unittest.TestCase):
    """两篇不同论文标题+年份相同且都没 DOI：必须拆成两个 ID。"""

    def _item(self, raw_text):
        return {
            "number": 1,
            "subsection_id": "S11.4",
            "subsection_title": "Referred Journal Papers",
            "refs": {"start": {"page": 1, "block": 1, "line": 0},
                     "end": {"page": 1, "block": 1, "line": 0}, "pages": [1]},
            "lines": [{"page": 1, "block": 1, "line": 0}],
            "text_raw": raw_text,
            "review": {"required": False, "reasons": [], "evidence": None},
            "fields": {
                "authors": [{"name": "Long Cheng", "is_self": True}],
                "title": "Same Title", "title_source": "quoted",
                "venue": "Some Journal", "venue_type": "journal",
                "volume": None, "issue": None, "pages": None, "article_no": None,
                "year": 2026, "doi": None, "note": None,
            },
        }

    def test_conflict_creates_two_ids(self):
        sections_doc = {
            "meta": {"source_sha256": "x", "source_pages": 1, "rule_version": "2.0"},
            "sections": [{"section_id": "S11", "title": "Publications", "section_type": "publications",
                          "start_page": 1, "end_page": 1, "content": [], "subsections": []}],
        }
        items_doc = {"meta": {"rule_version": "3.0"},
                     "sections": [{"section_type": "publications",
                                   "items": [self._item("a"), self._item("b")]}]}

        registry = ids.IdRegistry()
        cv, report = build_cv.build(sections_doc, items_doc, registry, overrides_mod.empty())
        publications = cv["collections"][0]

        self.assertEqual(len(publications["items"]), 2)
        self.assertNotEqual(publications["items"][0]["id"], publications["items"][1]["id"])
        self.assertEqual(len(report["id_conflicts"]), 1)


if __name__ == "__main__":
    unittest.main()
