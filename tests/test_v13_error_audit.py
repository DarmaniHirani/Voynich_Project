from pathlib import Path
import unittest

from src.voynich_error_audit import audit_v11_errors
from src.voynich_null_model import load_ivtff_lines


class TestV13ErrorAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
        cls.res = audit_v11_errors(cls.lines, seed=42)

    def test_slot_summary_totals_and_boundaries(self) -> None:
        self.assertEqual(self.res["total_tokens"], 7471)
        self.assertEqual(self.res["total_errors"], 3185)
        slots = self.res["slot_summary"]
        for s in ("P0_INIT", "LINE_INIT", "MEDIAL", "LINE_FINAL"):
            self.assertIn(s, slots)
            self.assertEqual(slots[s]["correct"] + slots[s]["errors"], slots[s]["total"])
        self.assertGreater(slots["LINE_FINAL"]["accuracy"], slots["MEDIAL"]["accuracy"])
        self.assertGreater(slots["MEDIAL"]["accuracy"], slots["P0_INIT"]["accuracy"])

    def test_top_error_folios_non_empty(self) -> None:
        top_f = self.res["top_error_folios"]
        self.assertEqual(len(top_f), 10)
        self.assertEqual(top_f[0]["folio"], "f114r")


if __name__ == "__main__":
    unittest.main()
