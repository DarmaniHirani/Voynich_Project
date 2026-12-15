"""Unit tests for v9a cross-register scribal allograph twin discovery."""

import unittest
from pathlib import Path

from src.voynich_allograph_twins import (
    cosine_similarity,
    find_allograph_twins,
    is_edit_distance_one,
)
from src.voynich_null_model import load_ivtff_lines


class TestV9AllographTwins(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))

    def test_edit_distance_one_and_cosine_helpers(self) -> None:
        self.assertTrue(is_edit_distance_one("or", "qor"))
        self.assertTrue(is_edit_distance_one("qor", "or"))
        self.assertTrue(is_edit_distance_one("sy", "ky"))
        self.assertFalse(is_edit_distance_one("or", "or"))
        self.assertFalse(is_edit_distance_one("or", "qdor"))
        self.assertAlmostEqual(cosine_similarity({"a": 2, "b": 0}, {"a": 4, "b": 0}), 1.0)
        self.assertEqual(cosine_similarity({}, {"a": 1}), 0.0)

    def test_find_allograph_twins_deterministic_and_filtered(self) -> None:
        t1 = find_allograph_twins(self.lines, min_stem_freq=8, min_cosine=0.88)
        t2 = find_allograph_twins(self.lines, min_stem_freq=8, min_cosine=0.88)
        self.assertEqual(t1, t2)
        self.assertGreater(len(t1), 0)
        for row in t1:
            self.assertGreaterEqual(row["cosine"], 0.88)
            self.assertLessEqual(row["cosine"], 1.0)
            self.assertGreaterEqual(row["reg_a_count"], 8)
            self.assertGreaterEqual(row["reg_b_count"], 8)
            self.assertTrue(is_edit_distance_one(row["reg_a_stem"], row["reg_b_stem"]))


if __name__ == "__main__":
    unittest.main()
