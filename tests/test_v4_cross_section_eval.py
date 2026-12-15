"""Unit tests for v4 cross-section paradigm transfer evaluation."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.voynich_cross_section_eval import evaluate_cross_section_transfer
from src.voynich_null_model import load_ivtff_lines

CORPUS_PATH = Path("data/ZL_ivtff_2b.txt")


class TestV4CrossSectionEval(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(CORPUS_PATH)

    def test_cross_section_transfer_beats_k4_and_v2_on_pharma_and_recipes(self) -> None:
        res = evaluate_cross_section_transfer(self.lines, shuffle_seed=None)
        self.assertEqual(res["train_tokens"], 3929)
        self.assertEqual(res["paradigm_stem_count"], 996)
        self.assertEqual(res["vocab_size"], 10)

        pharma = res["targets"]["pharma_f88r_f102v"]
        self.assertEqual(pharma["k4_only"]["n"], 3658)
        self.assertAlmostEqual(pharma["k4_only"]["accuracy"], 0.2777, places=4)
        self.assertAlmostEqual(pharma["v2_k5_k4"]["accuracy"], 0.3002, places=4)
        self.assertAlmostEqual(pharma["v3_k5_kp_k4"]["accuracy"], 0.3898, places=4)
        self.assertAlmostEqual(pharma["v3_k5_kp_k4"]["perplexity"], 6.5717, places=4)
        self.assertGreater(pharma["v3_k5_kp_k4"]["accuracy"], pharma["k4_only"]["accuracy"])
        self.assertGreater(pharma["v3_k5_kp_k4"]["accuracy"], pharma["v2_k5_k4"]["accuracy"])

        recipes = res["targets"]["recipes_f103r_f116v"]
        self.assertEqual(recipes["k4_only"]["n"], 10615)
        self.assertAlmostEqual(recipes["k4_only"]["accuracy"], 0.2317, places=4)
        self.assertAlmostEqual(recipes["v2_k5_k4"]["accuracy"], 0.2528, places=4)
        self.assertAlmostEqual(recipes["v3_k5_kp_k4"]["accuracy"], 0.3396, places=4)
        self.assertAlmostEqual(recipes["v3_k5_kp_k4"]["perplexity"], 8.0619, places=4)
        self.assertGreater(recipes["v3_k5_kp_k4"]["accuracy"], recipes["k4_only"]["accuracy"])
        self.assertGreater(recipes["v3_k5_kp_k4"]["accuracy"], recipes["v2_k5_k4"]["accuracy"])

    def test_shuffled_paradigm_ablation_reduces_transfer_accuracy(self) -> None:
        real_res = evaluate_cross_section_transfer(self.lines, shuffle_seed=None)
        shuf_res = evaluate_cross_section_transfer(self.lines, shuffle_seed=42)

        for bucket in ("pharma_f88r_f102v", "recipes_f103r_f116v"):
            real_acc = real_res["targets"][bucket]["v3_k5_kp_k4"]["accuracy"]
            shuf_acc = shuf_res["targets"][bucket]["v3_k5_kp_k4"]["accuracy"]
            self.assertGreater(real_acc, shuf_acc)


if __name__ == "__main__":
    unittest.main()
