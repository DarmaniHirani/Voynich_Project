from pathlib import Path
import unittest

from src.voynich_folio_inspector import format_folio_inspection, inspect_folio_lines
from src.voynich_null_model import load_ivtff_lines


class TestV12FolioInspector(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))

    def test_inspect_f20v_and_f106v(self) -> None:
        r20 = inspect_folio_lines(self.lines, "f20v", max_lines=5)
        self.assertTrue(r20["found"])
        self.assertEqual(r20["folio"], "f20v")
        self.assertEqual(r20["total_lines"], 11)
        self.assertEqual(r20["inspected_line_count"], 5)

        r106 = inspect_folio_lines(self.lines, "f106v", max_lines=5)
        self.assertTrue(r106["found"])
        self.assertEqual(r106["folio"], "f106v")
        self.assertEqual(r106["total_lines"], 47)
        self.assertEqual(r106["inspected_line_count"], 5)

    def test_format_folio_inspection_includes_slots_and_chunks(self) -> None:
        r20 = inspect_folio_lines(self.lines, "f20v", max_lines=2)
        rendered = format_folio_inspection(r20)
        self.assertIn("=== Folio f20v", rendered)
        self.assertIn("SLOT0_HEAD", rendered)
        self.assertIn("P0_INIT", rendered)
        self.assertIn("LINE_FINAL", rendered)


if __name__ == "__main__":
    unittest.main()

    def test_build_report_with_folio_flag(self) -> None:
        from src.run_corpus_report import build_report

        rep = build_report(
            ivtff_path=Path("data/ZL_ivtff_2b.txt"),
            folio="f20v",
            folio_max_lines=3,
        )
        self.assertIn("folio_inspection", rep)
        f_sec = rep["folio_inspection"]
        assert isinstance(f_sec, dict)
        self.assertEqual(f_sec["folio"], "f20v")
        self.assertEqual(f_sec["inspected_line_count"], 3)
