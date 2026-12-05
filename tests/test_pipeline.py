"""Phase 4 收尾的测试：一键构建、解析报告、待确认清单、校验增强。

运行：python -m unittest tests.test_pipeline -v
"""

import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cvparser import (  # noqa: E402
    build_cv,
    cli,
    ids,
    items as items_builder,
    overrides as overrides_mod,
    parse_report,
    pdf_reader,
    review_needed,
    sections as sections_builder,
    validate_cv,
)
from cvparser.config import CV_JSON, INPUT_PDF, PARSE_REPORT, REVIEW_NEEDED  # noqa: E402


def _build_cv():
    raw = pdf_reader.extract_document(INPUT_PDF)
    sections_doc = sections_builder.build_sections(raw)
    items_doc = items_builder.build_items(sections_doc, raw)
    registry = ids.IdRegistry()
    cv, report = build_cv.build(sections_doc, items_doc, registry, overrides_mod.empty())
    return cv, report


class TestBuildCommand(unittest.TestCase):
    """一条命令跑完整条流水线。"""

    def test_build_runs_and_writes_artifacts(self):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cli.main(["build"])

        self.assertEqual(code, 0, buffer.getvalue())
        for path in (CV_JSON, PARSE_REPORT, REVIEW_NEEDED):
            self.assertTrue(path.exists(), f"缺少产物 {path}")

    def test_build_is_idempotent(self):
        """连跑两次，cv.json 除时间戳外应完全一致。"""
        def stable() -> str:
            data = json.loads(CV_JSON.read_text(encoding="utf-8"))
            data.pop("generated_at")
            return json.dumps(data, sort_keys=True, ensure_ascii=False)

        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(["build"])
            first = stable()
            cli.main(["build"])
            second = stable()
        self.assertEqual(first, second)


class TestParseReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv, report = _build_cv()
        cls.cv, cls.report = cv, report
        cls.parsed = parse_report.build(cv)

    def test_totals(self):
        totals = self.parsed["totals"]
        self.assertEqual(totals["items"], 340)
        self.assertEqual(totals["raw_blocks"], 408)
        self.assertEqual(totals["review_pending"], 2)

    def test_collection_sections(self):
        keys = [c["key"] for c in self.parsed["collections"]]
        self.assertEqual(keys, ["work", "education", "research_interests", "publications"])

    def test_field_rates(self):
        work = next(c for c in self.parsed["collections"] if c["key"] == "work")
        rates = {f["name"]: f for f in work["fields"]}
        self.assertEqual(rates["position"]["filled"], 13)
        self.assertEqual(rates["position"]["rate"], 1.0)
        self.assertEqual(rates["department"]["filled"], 12)     # 助理教授那条原文没部门
        self.assertEqual(rates["description"]["filled"], 0)     # 本 CV 无描述

    def test_education_complete(self):
        education = next(c for c in self.parsed["collections"] if c["key"] == "education")
        for field in education["fields"]:
            self.assertEqual(field["filled"], 2, field["name"])

    def test_publications_stats(self):
        stats = self.parsed["publications_stats"]
        self.assertEqual(sum(stats["by_group"].values()), 320)
        self.assertEqual(stats["by_group"]["journal"], 188)
        self.assertEqual(stats["by_group"]["conference"], 116)
        self.assertEqual(len(stats["by_year"]), 21)             # 2006–2026
        self.assertEqual(stats["with_doi"], 11)

    def test_no_duplicates(self):
        for collection in self.parsed["collections"]:
            self.assertEqual(collection["duplicates"], {"doi": [], "title_year": []})


class TestReviewNeeded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv, _ = _build_cv()
        cls.cv = cv
        cls.review = review_needed.build(cv)

    def test_counts(self):
        counts = self.review["counts"]
        self.assertEqual(counts["total"], 2)
        self.assertEqual(counts["by_collection"], {"publications": 2})
        self.assertEqual(counts["unparsed_sections"], 7)
        self.assertEqual(counts["unparsed_blocks"], 408)

    def test_items_have_source(self):
        for item in self.review["items"]:
            self.assertIn("title_inferred_from_eds", item["reasons"])
            self.assertIsNotNone(item["page"])
            self.assertIsNotNone(item["block"])
            self.assertTrue(item["raw_text"])
            self.assertTrue(item["suggested_action"])

    def test_low_confidence_work_flagged(self):
        """置信度 < 0.6 的 work/education 记录必须进清单。"""
        cv = copy.deepcopy(self.cv)
        work = next(c for c in cv["collections"] if c["key"] == "work")
        work["items"][0]["data"]["confidence"] = 0.3
        review = review_needed.build(cv)
        flagged = [i["id"] for i in review["items"] if i["id"] == work["items"][0]["id"]]
        self.assertEqual(len(flagged), 1)


class TestValidatorEnhancements(unittest.TestCase):
    def base_cv(self):
        return {
            "schema_version": "1.1.0",
            "generated_at": "2026-01-01T00:00:00+08:00",
            "source": {"pdf": {"sha256": "abc", "pages": 1}, "pipeline": {}},
            "profile": {"name": {"display": "X"}, "contact": {"emails": ["a@b.c"], "address": {}}},
            "collections": [{
                "key": "publications", "title": "Publications", "item_count": 2,
                "groups": [{"key": "journal", "title": "J", "count": 2}],
                "items": [
                    {"id": "pub:1", "review": {"status": "ok", "reasons": []},
                     "source": {"refs": [{"page": 1}], "raw_text": "a"},
                     "data": {"title": "Same", "year": 2020, "authors": [],
                              "venue": {"name": "V"}}},
                    {"id": "pub:2", "review": {"status": "ok", "reasons": []},
                     "source": {"refs": [{"page": 1}], "raw_text": "b"},
                     "data": {"title": "Same", "year": 2020, "authors": [],
                              "venue": {"name": "V"}}},
                ]}],
            "raw_sections": [],
        }

    def test_duplicate_title_year_warns(self):
        report = validate_cv.validate(self.base_cv())
        self.assertIn("duplicate_title_year", [w["code"] for w in report["warnings"]])

    def test_duplicate_doi_errors(self):
        cv = self.base_cv()
        cv["collections"][0]["items"][0]["data"]["doi"] = "10.1/x"
        cv["collections"][0]["items"][1]["data"]["doi"] = "10.1/X"
        report = validate_cv.validate(cv)
        self.assertFalse(report["ok"])
        self.assertIn("duplicate_doi", [e["code"] for e in report["errors"]])

    def test_invalid_year_type(self):
        cv = self.base_cv()
        cv["collections"][0]["items"][0]["data"]["year"] = "2020"
        report = validate_cv.validate(cv)
        self.assertIn("invalid_type", [e["code"] for e in report["errors"]])

    def test_invalid_authors_type(self):
        cv = self.base_cv()
        cv["collections"][0]["items"][0]["data"]["authors"] = "not-a-list"
        report = validate_cv.validate(cv)
        self.assertIn("invalid_type", [e["code"] for e in report["errors"]])


if __name__ == "__main__":
    unittest.main()
