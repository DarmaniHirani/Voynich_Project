from pathlib import Path
import unittest

from src.voynich_null_model import load_ivtff_lines
from src.voynich_line_boundary_grammar import analyze_line_boundary_polarity


class TestV10LineBoundaryGrammar(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
        cls.res = analyze_line_boundary_polarity(cls.lines)

    def test_slot_totals_and_p0_gallows_enrichment(self) -> None:
        self.assertGreater(self.res["slot_totals"]["P0_INIT"], 200)
        self.assertGreater(self.res["slot_totals"]["LINE_FINAL"], 4000)
        self.assertGreater(self.res["polarity_ratios"]["p0_vs_medial_p_onset"], 40.0)

    def test_line_final_qo_suppression_and_chunk_closure(self) -> None:
        self.assertLess(self.res["polarity_ratios"]["final_vs_medial_qo_onset"], 0.70)
        self.assertGreater(
            self.res["ending_rates"]["LINE_FINAL"].get("-dy", 0.0),
            self.res["ending_rates"]["MEDIAL"].get("-dy", 0.0),
        )
        medial_core = self.res["chunk_rates"]["MEDIAL"].get("CORE_RUN", 0.0)
        final_core = self.res["chunk_rates"]["LINE_FINAL"].get("CORE_RUN", 0.0)
        self.assertGreater(medial_core, final_core)


if __name__ == "__main__":
    unittest.main()
