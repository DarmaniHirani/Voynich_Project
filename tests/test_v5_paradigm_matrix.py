"""Unit tests for v5 multi-ending paradigm contingency matrix."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.voynich_null_model import load_ivtff_lines
from src.voynich_paradigm_matrix import build_paradigm_matrix

CORPUS_PATH = Path("data/ZL_ivtff_2b.txt")


class TestV5ParadigmMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(CORPUS_PATH)

    def test_top25_multi_ending_stems_and_cross_slot_stems(self) -> None:
        top25 = build_paradigm_matrix(
            self.lines,
            min_occurrences=10,
            min_distinct_endings=3,
            top_n=25,
            require_both_slots=False,
        )
        self.assertEqual(len(top25["selected_stems"]), 25)
        self.assertEqual(top25["selected_stems"][0], "ch")
        self.assertEqual(top25["matrix"]["ch"]["total"], 1679)
        self.assertGreater(top25["matrix"]["ch"]["OTHER_RUN"].get("-dy", 0), 0)
        self.assertGreater(top25["matrix"]["ch"]["CORE_RUN"].get("-edy", 0), 0)

        cross = build_paradigm_matrix(
            self.lines,
            min_occurrences=10,
            min_distinct_endings=3,
            top_n=0,
            require_both_slots=True,
        )
        self.assertEqual(cross["qualified_stem_count"], 55)
        for stem in cross["selected_stems"]:
            entry = cross["matrix"][stem]
            self.assertGreater(sum(entry["OTHER_RUN"].values()), 0)
            self.assertGreater(sum(entry["CORE_RUN"].values()), 0)


if __name__ == "__main__":
    unittest.main()
