from pathlib import Path
import unittest

from src.voynich_null_model import load_ivtff_lines
from src.voynich_semantic_clusters import build_distributional_clusters


class TestV14SemanticClusters(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
        cls.res = build_distributional_clusters(cls.lines, num_clusters=4)

    def test_neutral_cluster_ids_and_counts(self) -> None:
        self.assertEqual(self.res["cluster_count"], 4)
        self.assertGreater(self.res["qualifying_stem_count"], 500)
        ids = [c["cluster_id"] for c in self.res["clusters"]]
        self.assertEqual(ids, ["DIST_C0", "DIST_C1", "DIST_C2", "DIST_C3"])

    def test_determinism_and_no_empty_assignments(self) -> None:
        again = build_distributional_clusters(self.lines, num_clusters=4)
        self.assertEqual(self.res["stem_to_cluster"], again["stem_to_cluster"])
        assigned_total = sum(c["stem_count"] for c in self.res["clusters"])
        self.assertEqual(assigned_total, self.res["qualifying_stem_count"])


if __name__ == "__main__":
    unittest.main()
