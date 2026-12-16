from pathlib import Path
import unittest

from src.voynich_null_model import load_ivtff_lines
from src.voynich_position_suffix_model import (
    classify_line_slot,
    evaluate_position_aware_backoff,
)


class TestV11PositionSuffixModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
        cls.res = evaluate_position_aware_backoff(cls.lines, seed=42)

    def test_line_slot_classification(self) -> None:
        self.assertEqual(classify_line_slot(0, 5, True), "P0_INIT")
        self.assertEqual(classify_line_slot(0, 5, False), "LINE_INIT")
        self.assertEqual(classify_line_slot(2, 5, True), "MEDIAL")
        self.assertEqual(classify_line_slot(4, 5, True), "LINE_FINAL")

    def test_position_aware_backoff_runs_and_reports_delta(self) -> None:
        self.assertGreater(self.res["test_tokens"], 5000)
        self.assertGreater(self.res["accuracy"], 0.45)
        self.assertIn("delta_accuracy", self.res)
        self.assertEqual(
            sum(self.res["backoff_counts"].values()),
            self.res["test_tokens"],
        )


if __name__ == "__main__":
    unittest.main()
