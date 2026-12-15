"""Unit tests for v3 paradigm clustering and k5 -> kp -> k4 backoff."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem, split_folios_stratified
from src.voynich_null_model import load_ivtff_lines
from src.voynich_paradigm_clusters import (
    build_training_paradigm_map,
    evaluate_paradigm_backoff,
)

CORPUS_PATH = Path("data/ZL_ivtff_2b.txt")


class TestV3ParadigmClusters(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(CORPUS_PATH)

    def test_paradigm_map_uses_only_training_folios(self) -> None:
        train_keys, test_keys = split_folios_stratified(
            self.lines, test_fraction=0.20, seed=42
        )
        par_map = build_training_paradigm_map(self.lines, train_keys=train_keys)
        self.assertGreater(len(par_map), 0)
        for label in par_map.values():
            self.assertTrue(label.startswith("PAR_"))

        train_stems: set[str] = set()
        test_only_stems: set[str] = set()
        for ln in self.lines:
            if not ln.tokens:
                continue
            pair = (ln.section if ln.section is not None else "UNSECTIONED", ln.folio)
            for tok in ln.tokens:
                end_b = surface_ending_bucket(tok)
                stem = _extract_surface_stem(tok, end_b)
                if pair in train_keys:
                    train_stems.add(stem)
                elif pair in test_keys:
                    test_only_stems.add(stem)

        leaked_stems = (test_only_stems - train_stems) & set(par_map.keys())
        self.assertEqual(leaked_stems, set())

    def test_k5_to_kp_to_k4_outperforms_k5_to_k4_and_shuffled_control(self) -> None:
        real_res = evaluate_paradigm_backoff(
            self.lines,
            test_fraction=0.20,
            seed=42,
            min_k5_support=3,
            min_kp_support=3,
            alpha=1.0,
            shuffle_seed=None,
        )
        shuf_res = evaluate_paradigm_backoff(
            self.lines,
            test_fraction=0.20,
            seed=42,
            min_k5_support=3,
            min_kp_support=3,
            alpha=1.0,
            shuffle_seed=42,
        )

        self.assertEqual(real_res["n_test_tokens"], 7729)
        self.assertEqual(real_res["k5_used"], 4223)
        self.assertEqual(real_res["kp_used"], 2519)
        self.assertEqual(real_res["k4_used"], 987)
        self.assertAlmostEqual(real_res["accuracy"], 0.5702, places=4)
        self.assertAlmostEqual(real_res["perplexity"], 4.4308, places=4)

        self.assertGreater(real_res["accuracy"], 0.4742)
        self.assertLess(real_res["perplexity"], 5.1990)
        self.assertGreater(real_res["accuracy"], shuf_res["accuracy"])
        self.assertLess(real_res["perplexity"], shuf_res["perplexity"])

    def test_kp_bucket_hits_include_expected_paradigms(self) -> None:
        res = evaluate_paradigm_backoff(
            self.lines,
            test_fraction=0.20,
            seed=42,
            min_k5_support=3,
            min_kp_support=3,
            alpha=1.0,
        )
        hits = res["kp_bucket_hits"]
        self.assertIsInstance(hits, dict)
        self.assertEqual(hits.get("PAR_-y"), 884)
        self.assertEqual(hits.get("PAR_OTHER_ENDING"), 742)
        self.assertEqual(hits.get("PAR_-edy"), 274)
        self.assertEqual(hits.get("PAR_-dy"), 183)
        self.assertEqual(hits.get("PAR_-aiin"), 177)


if __name__ == "__main__":
    unittest.main()
