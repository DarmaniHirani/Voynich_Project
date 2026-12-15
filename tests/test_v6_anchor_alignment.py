"""Unit tests for v6 Zodiac sequence continuity and Herbal @P0 cross-section alignment."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.voynich_anchor_alignment import (
    analyze_zodiac_sequence_continuity,
    link_herbal_p0_to_pharma_and_recipes,
)
from src.voynich_null_model import load_ivtff_lines

CORPUS_PATH = Path("data/ZL_ivtff_2b.txt")


class TestV6AnchorAlignment(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(CORPUS_PATH)

    def test_zodiac_sequence_continuity_f67r_to_f73v(self) -> None:
        res = analyze_zodiac_sequence_continuity(self.lines)
        self.assertEqual(res["folio_count"], 26)
        self.assertEqual(len(res["adjacent_transitions"]), 25)
        self.assertEqual(res["adjacent_transitions"][0]["from_folio"], "f67r1")
        self.assertEqual(res["adjacent_transitions"][0]["to_folio"], "f67r2")
        self.assertGreater(len(res["repeated_stems"]), 0)

    def test_herbal_p0_stems_link_to_pharma_and_recipes(self) -> None:
        res = link_herbal_p0_to_pharma_and_recipes(self.lines, min_stem_len=3)
        self.assertEqual(res["herbal_p0_stem_count"], 36)
        self.assertEqual(res["reappearing_stem_count"], 15)
        self.assertEqual(len(res["unlinked_stems"]), 21)

        top_link = res["links"][0]
        self.assertEqual(top_link["stem"], "pch")
        self.assertEqual(top_link["target_count"], 28)
        self.assertIn("OTHER_RUN", top_link["target_slots"])


if __name__ == "__main__":
    unittest.main()
