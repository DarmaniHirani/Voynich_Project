"""Unit tests for src/voynich_heldout_eval.py."""

import unittest
from pathlib import Path

from src.voynich_heldout_eval import evaluate_heldout_folios, split_folios_stratified
from src.voynich_null_model import load_ivtff_lines

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"


class TestV2HeldoutEval(unittest.TestCase):
    def test_stratified_split_is_disjoint_and_reproducible(self) -> None:
        lines = load_ivtff_lines(IVTFF_PATH)
        tr1, te1 = split_folios_stratified(lines, test_fraction=0.20, seed=42)
        tr2, te2 = split_folios_stratified(lines, test_fraction=0.20, seed=42)

        self.assertEqual(tr1, tr2)
        self.assertEqual(te1, te2)
        self.assertTrue(tr1.isdisjoint(te1))
        self.assertGreater(len(tr1), 0)
        self.assertGreater(len(te1), 0)

    def test_evaluate_heldout_folios_metrics_range(self) -> None:
        lines = load_ivtff_lines(IVTFF_PATH)
        res = evaluate_heldout_folios(lines, test_fraction=0.20, seed=42)

        self.assertGreater(res["heldout_tokens"], 1000)
        nc = res["next_class"]
        ms = res["masked_suffix"]
        assert isinstance(nc, dict) and isinstance(ms, dict)

        for metric_dict in (nc, ms):
            self.assertGreater(metric_dict["accuracy"], 0.0)
            self.assertLessEqual(metric_dict["accuracy"], 1.0)
            self.assertGreater(metric_dict["perplexity"], 1.0)


    def test_k5_to_k4_backoff_improves_over_k4_only(self) -> None:
        lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
        k4_only = evaluate_heldout_folios(lines, test_fraction=0.20, seed=42, min_k5_support=999999)
        backoff_3 = evaluate_heldout_folios(lines, test_fraction=0.20, seed=42, min_k5_support=3)
        self.assertGreater(backoff_3["masked_suffix"]["accuracy"], k4_only["masked_suffix"]["accuracy"])
        self.assertLess(backoff_3["masked_suffix"]["perplexity"], k4_only["masked_suffix"]["perplexity"])
        self.assertGreater(backoff_3["masked_suffix"]["k5_backoff_used"], 0)

if __name__ == "__main__":
    unittest.main()
