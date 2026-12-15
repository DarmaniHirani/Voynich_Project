"""Unit tests for v7 Zodiac & Astronomical label-to-prose linker."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.voynich_null_model import load_ivtff_lines
from src.voynich_zodiac_anchors import link_zodiac_labels_to_prose

CORPUS_PATH = Path("data/ZL_ivtff_2b.txt")


class TestV7ZodiacAnchors(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(CORPUS_PATH)

    def test_zodiac_label_stems_link_to_prose_sections_and_slots(self) -> None:
        res = link_zodiac_labels_to_prose(self.lines, top_n=25)
        self.assertEqual(res["astro_label_stem_count"], 516)
        self.assertEqual(res["linked_prose_stem_count"], 258)
        self.assertEqual(len(res["links"]), 25)

        top_item = res["links"][0]
        self.assertEqual(top_item["stem"], "ch")
        self.assertEqual(top_item["prose_count"], 989)
        self.assertIn("CORE_RUN", top_item["prose_slots"])
        self.assertIn("OTHER_RUN", top_item["prose_slots"])


if __name__ == "__main__":
    unittest.main()
