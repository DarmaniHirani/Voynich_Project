"""Unit tests for v7 Pharma and Recipe co-occurrence of linked Herbal @P0 stems."""

import unittest
from pathlib import Path

from src.voynich_cooccurrence import build_pharma_recipe_cooccurrence
from src.voynich_null_model import load_ivtff_lines

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"


class TestV7Cooccurrence(unittest.TestCase):
    def test_linked_herbal_p0_cooccurrence_across_pharma_and_recipes(self) -> None:
        self.assertTrue(IVTFF_PATH.exists(), f"Missing {IVTFF_PATH}")
        lines = load_ivtff_lines(IVTFF_PATH)
        summary = build_pharma_recipe_cooccurrence(lines, scope="folio")

        self.assertEqual(summary["linked_herbal_p0_stem_count"], 15)
        self.assertGreater(summary["active_units_count"], 0)
        self.assertGreater(summary["pair_edge_count"], 0)
        self.assertEqual(len(summary["stem_profiles"]), 15)
        for edge in summary["cooccurrence_pairs"]:
            self.assertIn(
                edge["section"],
                {"PHARMACEUTICAL_F88R_F102V", "RECIPES_F103R_F116V"},
            )
            self.assertGreaterEqual(edge["cooccurrence_count"], 1)


if __name__ == "__main__":
    unittest.main()
