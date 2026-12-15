"""Unit tests for src/voynich_context_clusters.py."""

import unittest
from pathlib import Path

from src.voynich_context_clusters import cluster_content_other, surface_ending_bucket
from src.voynich_null_model import load_ivtff_lines

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"


class TestV2ContextClusters(unittest.TestCase):
    def test_surface_ending_bucket_preserves_variants(self) -> None:
        self.assertEqual(surface_ending_bucket("shedy"), "-edy")
        self.assertEqual(surface_ending_bucket("shody"), "-dy")
        self.assertEqual(surface_ending_bucket("qokaiin"), "-aiin")
        self.assertEqual(surface_ending_bucket("qokiin"), "-iin")

    def test_cluster_content_other_counts_and_slots(self) -> None:
        lines = load_ivtff_lines(IVTFF_PATH)
        res = cluster_content_other(lines)

        self.assertGreater(res["distinct_content_other_types"], 500)
        self.assertGreater(res["total_content_other_tokens"], 5000)

        slots = res["slots"]
        assert isinstance(slots, dict)
        expected_slots = {
            "LABEL_DOMINANT",
            "P0_INITIAL",
            "POST_LINKER_PROSE",
            "LONG_OTHER_RUN_PROSE",
            "GENERAL_CONTENT_OTHER",
        }
        self.assertEqual(set(slots.keys()), expected_slots)

        summed_tokens = sum(int(info["total_occurrences"]) for info in slots.values())
        self.assertEqual(summed_tokens, res["total_content_other_tokens"])


if __name__ == "__main__":
    unittest.main()
