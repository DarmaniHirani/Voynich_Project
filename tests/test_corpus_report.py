"""Regression tests for src/run_corpus_report.py."""

import json
import unittest
from pathlib import Path

from src.run_corpus_report import build_report

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"
FVSM_PATH = REPO_ROOT / "data" / "voynich_eva_full.txt"


class TestCorpusReport(unittest.TestCase):
    def test_build_report_five_sections_and_fvsm(self) -> None:
        self.assertTrue(IVTFF_PATH.exists(), f"Missing {IVTFF_PATH}")
        self.assertTrue(FVSM_PATH.exists(), f"Missing {FVSM_PATH}")

        rep = build_report(IVTFF_PATH, FVSM_PATH)
        sections = rep["sections"]
        self.assertIsInstance(sections, dict)
        assert isinstance(sections, dict)

        expected_section_tokens = {
            "HERBAL_F1R_F25V": 3929,
            "BIOLOGICAL_F75R_F84V": 6786,
            "RECIPES_F103R_F116V": 10615,
            "ASTRONOMICAL_F67R_F73V": 657,
            "PHARMACEUTICAL_F88R_F102V": 1812,
        }
        for sec_name, expected_tok in expected_section_tokens.items():
            self.assertIn(sec_name, sections)
            self.assertEqual(sections[sec_name]["tokens"], expected_tok)

        total_ivtff_tokens = sum(int(v["tokens"]) for v in sections.values())
        self.assertEqual(total_ivtff_tokens, 23799)

        p0_prose = rep["p0_prose_grammar"]
        plusp_prose = rep["plusp_prose_grammar"]
        assert isinstance(p0_prose, dict)
        assert isinstance(plusp_prose, dict)
        self.assertEqual(p0_prose["lines"], 94)
        self.assertEqual(p0_prose["total_chunks"], 535)
        self.assertEqual(plusp_prose["lines"], 2345)
        self.assertEqual(plusp_prose["total_chunks"], 12152)

        fvsm = rep["fvsm"]
        assert isinstance(fvsm, dict)
        self.assertEqual(fvsm["aligned_lines"], 44)
        self.assertEqual(fvsm["total_input_entries"], 44)
        self.assertEqual(fvsm["aligned_tokens"], 176)


if __name__ == "__main__":
    unittest.main()


class TestCorpusReportSpanLengths(unittest.TestCase):
    def test_report_includes_span_lengths_by_section(self) -> None:
        rep = build_report(IVTFF_PATH, FVSM_PATH)
        span_map = rep["span_lengths_by_section"]
        assert isinstance(span_map, dict)

        recipes_other = span_map["RECIPES_F103R_F116V"]["OTHER_RUN"]
        bio_core = span_map["BIOLOGICAL_F75R_F84V"]["CORE_RUN"]
        self.assertEqual(recipes_other["total"], 2871)
        self.assertEqual(recipes_other["len_3_plus"], 658)
        self.assertEqual(recipes_other["max_length"], 10)
        self.assertEqual(bio_core["total"], 1609)
        self.assertEqual(bio_core["len_3_plus"], 370)
        self.assertEqual(bio_core["max_length"], 11)


class TestCorpusReportJsonExport(unittest.TestCase):
    def test_json_serialization_normalizes_tuple_keys(self) -> None:
        import json
        import tempfile

        from src.run_corpus_report import _json_ready, build_report

        rep = build_report(IVTFF_PATH, FVSM_PATH)
        payload = json.dumps(_json_ready(rep))
        parsed = json.loads(payload)
        self.assertIn("placements", parsed)
        self.assertIn("PROSE", parsed["placements"])
        self.assertIn("bigrams", parsed["placements"]["PROSE"])

        with tempfile.TemporaryDirectory() as tmpdir:
            out_file = Path(tmpdir) / "snapshot.json"
            out_file.write_text(json.dumps(_json_ready(rep), indent=2) + "\n", encoding="utf-8")
            self.assertTrue(out_file.exists())
            self.assertGreater(out_file.stat().st_size, 0)


class TestCorpusReportV2Integration(unittest.TestCase):
    def test_build_report_with_v2_flag_and_json_export(self) -> None:
        import json
        from src.run_corpus_report import _json_ready, build_report

        rep = build_report(IVTFF_PATH, FVSM_PATH, include_v2=True, v2_permutations=5, seed=42)
        self.assertIn("v2", rep)
        v2 = rep["v2"]
        assert isinstance(v2, dict)
        self.assertIn("null_model", v2)
        self.assertIn("content_other_clusters", v2)
        self.assertIn("heldout_eval", v2)

        serialized = json.loads(json.dumps(_json_ready(rep)))
        self.assertIn("v2", serialized)


class TestCorpusReportV6Integration(unittest.TestCase):
    def test_build_report_with_v6_flag_and_json_export(self) -> None:
        from src.run_corpus_report import _json_ready

        rep = build_report(
            IVTFF_PATH,
            FVSM_PATH,
            include_v6=True,
        )
        self.assertIn("v6", rep)
        v6_sec = rep["v6"]
        assert isinstance(v6_sec, dict)
        self.assertEqual(v6_sec["zodiac_sequence"]["folio_count"], 26)
        self.assertEqual(v6_sec["herbal_p0_links"]["reappearing_stem_count"], 15)
        encoded = json.dumps(_json_ready(rep))
        self.assertIn("zodiac_sequence", encoded)
