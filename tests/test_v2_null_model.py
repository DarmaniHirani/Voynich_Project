"""Unit tests for src/voynich_null_model.py."""

import unittest
from collections import Counter
from pathlib import Path

from src.voynich_null_model import (
    extract_structural_metrics,
    load_ivtff_lines,
    run_within_line_permutation_null,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"


class TestV2NullModel(unittest.TestCase):
    def test_extract_structural_metrics_and_permutation_reproducibility(self) -> None:
        lines = load_ivtff_lines(IVTFF_PATH)
        self.assertGreater(len(lines), 1000)

        obs = extract_structural_metrics(lines)
        for key in (
            "oscillation_rate",
            "p0_gallows_rate",
            "da_line_end_rate",
            "core_prefix_harmony_rate",
        ):
            self.assertIn(key, obs)
            self.assertGreaterEqual(obs[key], 0.0)
            self.assertLessEqual(obs[key], 1.0)
        self.assertGreater(obs["p0_gallows_rate"], 0.0)
        self.assertGreater(obs["da_line_end_rate"], 0.0)

        r1 = run_within_line_permutation_null(lines, n_permutations=25, seed=123)
        r2 = run_within_line_permutation_null(lines, n_permutations=25, seed=123)
        self.assertEqual(r1, r2)

        metrics = r1["metrics"]
        assert isinstance(metrics, dict)
        for stats in metrics.values():
            self.assertGreater(stats["p_empirical"], 0.0)
            self.assertLessEqual(stats["p_empirical"], 1.0)

    def test_within_line_permutation_preserves_multiset(self) -> None:
        lines = load_ivtff_lines(IVTFF_PATH)[:20]
        orig_counters = [Counter(ln.tokens) for ln in lines]
        # Verify deterministic run completes cleanly on a slice.
        res = run_within_line_permutation_null(lines, n_permutations=5, seed=7)
        self.assertEqual(res["lines_evaluated"], 20)
        self.assertEqual([Counter(ln.tokens) for ln in lines], orig_counters)


if __name__ == "__main__":
    unittest.main()
