"""Unit tests for v6 folio-specific entity and illustration-anchor extractor."""

from __future__ import annotations

import unittest
from pathlib import Path

from src.voynich_folio_anchors import extract_folio_anchors
from src.voynich_null_model import load_ivtff_lines

CORPUS_PATH = Path("data/ZL_ivtff_2b.txt")


class TestV6FolioAnchors(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.lines = load_ivtff_lines(CORPUS_PATH)

    def test_herbal_strict_df_and_unrestricted_anchor_contrast(self) -> None:
        strict_res = extract_folio_anchors(self.lines, max_df=3)
        self.assertGreater(strict_res["n_folios"], 0)
        self.assertGreater(strict_res["unique_stems"], 0)
        herbal_folios = strict_res["by_section"].get("HERBAL_F1R_F25V", {})
        self.assertGreater(len(herbal_folios), 0)

        unrestricted_res = extract_folio_anchors(
            self.lines,
            max_df=None,
            require_anchor_or_min_count=0,
        )
        for sec in ("PHARMACEUTICAL_F88R_F102V", "ASTRONOMICAL_F67R_F73V"):
            sec_folios = unrestricted_res["by_section"].get(sec, {})
            self.assertGreater(len(sec_folios), 0)


if __name__ == "__main__":
    unittest.main()
