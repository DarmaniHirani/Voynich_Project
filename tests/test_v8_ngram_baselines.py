"""Unit tests for v8 character and subword n-gram baseline suite."""

import unittest
from pathlib import Path

from src.voynich_ngram_baselines import evaluate_ngram_baselines
from src.voynich_null_model import load_ivtff_lines


class TestV8NgramBaselines(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))

    def test_baselines_are_deterministic_and_bounded(self) -> None:
        r1 = evaluate_ngram_baselines(self.lines, test_fraction=0.2, seed=42)
        r2 = evaluate_ngram_baselines(self.lines, test_fraction=0.2, seed=42)
        self.assertEqual(r1["char_ngram_baseline"], r2["char_ngram_baseline"])
        self.assertEqual(r1["subword_ngram_baseline"], r2["subword_ngram_baseline"])
        for key in ("char_ngram_baseline", "subword_ngram_baseline"):
            tokens_scored = r1[key]["test_tokens"]
            acc = r1[key]["accuracy"]
            ppl = r1[key]["perplexity"]
            self.assertEqual(tokens_scored, r1["heldout_reference"]["heldout_tokens"])
            self.assertGreater(tokens_scored, 0)
            self.assertGreaterEqual(acc, 0.0)
            self.assertLessEqual(acc, 1.0)
            self.assertGreater(ppl, 0.0)


if __name__ == "__main__":
    unittest.main()
