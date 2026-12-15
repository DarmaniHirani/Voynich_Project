"""Regression tests for src/voynich_v1_classifier.py."""

import re
import unittest
from collections import Counter
from pathlib import Path

from src.voynich_v1_classifier import (
    assign_v1_section,
    classify_tokens,
    classify_v1_stem,
    to_v1_class,
    tokenize_clean_words,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"
FVSM_PATH = REPO_ROOT / "data" / "voynich_eva_full.txt"

LOCUS_RE = re.compile(r"^\s*<([^.>]+)\.[^,>]*([,][^>]*)?>\s*(.+)$")
INPUT_RE = re.compile(r"^\s*Line\s+\d+\s+Input\s*:\s*(.+)$", re.IGNORECASE)


class TestVoynichV1Classifier(unittest.TestCase):
    def test_standalone_bare_afx_edge_cases(self) -> None:
        # 'psoiin' contains 'oiin', not a standalone BARE_AFX form
        self.assertEqual(classify_v1_stem("psoiin"), "STEM_UNKNOWN")
        self.assertEqual(to_v1_class("psoiin"), "CONTENT_OTHER")
        # Exact standalone bare affix forms match BARE_AFX
        for bare in ("ol", "or", "dy", "aiin", "al"):
            self.assertEqual(classify_v1_stem(bare), "BARE_AFX")
            self.assertEqual(to_v1_class(bare), "BARE_AFX")

    def test_da_family_word_initial_rule(self) -> None:
        self.assertEqual(to_v1_class("daiin"), "DA_FAMILY")
        self.assertEqual(to_v1_class("dair"), "DA_FAMILY")
        # 'chydaiin' does not start with 'da' and has no da- stem after suffix trim
        self.assertEqual(to_v1_class("chydaiin"), "CONTENT_OTHER")

    def test_fvsm_44_input_lines_176_tokens(self) -> None:
        self.assertTrue(FVSM_PATH.exists(), f"Missing {FVSM_PATH}")
        counts: Counter[str] = Counter()
        total = 0
        for ln in FVSM_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            m = INPUT_RE.match(ln)
            if m:
                toks = tokenize_clean_words(m.group(1), min_len=2)
                total += len(toks)
                counts.update(classify_tokens(toks))

        self.assertEqual(total, 176)
        self.assertEqual(
            dict(counts),
            {
                "CONTENT_OTHER": 43,
                "PFX_QO": 42,
                "CH_SH_ROOT": 39,
                "DA_FAMILY": 31,
                "GALLOWS_CLUSTER": 21,
            },
        )

    def test_ivtff_three_sections_21330_tokens(self) -> None:
        self.assertTrue(IVTFF_PATH.exists(), f"Missing {IVTFF_PATH}")
        sec_counts: dict[str, Counter[str]] = {
            "HERBAL_F1R_F25V": Counter(),
            "BIOLOGICAL_F75R_F84V": Counter(),
            "RECIPES_F103R_F116V": Counter(),
        }
        for ln in IVTFF_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ln or ln.startswith("#"):
                continue
            m = LOCUS_RE.match(ln)
            if not m:
                continue
            sec = assign_v1_section(m.group(1))
            if sec:
                toks = tokenize_clean_words(m.group(3), min_len=2)
                sec_counts[sec].update(classify_tokens(toks))

        self.assertEqual(sum(sec_counts["HERBAL_F1R_F25V"].values()), 3929)
        self.assertEqual(sum(sec_counts["BIOLOGICAL_F75R_F84V"].values()), 6786)
        self.assertEqual(sum(sec_counts["RECIPES_F103R_F116V"].values()), 10615)
        grand_total = sum(sum(c.values()) for c in sec_counts.values())
        self.assertEqual(grand_total, 21330)


if __name__ == "__main__":
    unittest.main()
