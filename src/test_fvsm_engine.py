"""
Unit Test Suite for FVSM Master Codex Engine & Full Decipherer
Validates shorthand decipherment, suffix expansion, and batch codex processing.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fvsm_codex_batch_engine import MasterVoynichCodexEngine
from fvsm_full_decipherer import VoynichCodexDecipherer


class TestFVSMEngine(unittest.TestCase):
    def setUp(self):
        self.lexicon = {
            "p_cross": {
                "expansion": "per",
                "ambiguous": False,
                "apply_suffix": True,
                "suffix_variants": ["ibus"],
            },
            "non_tilde": {
                "expansion": "non",
                "ambiguous": False,
                "apply_suffix": False,
            },
        }
        self.engine = MasterVoynichCodexEngine(token_dictionary=self.lexicon)
        self.decipherer = VoynichCodexDecipherer(token_dictionary=self.lexicon)

    def test_decipher_token_stream(self):
        tokens = ["p_cross", "non_tilde"]
        decoded = self.decipherer.decipher_token_stream(tokens)
        self.assertIsInstance(decoded, str)
        self.assertGreater(len(decoded.strip()), 0)

    def test_process_codex_batch(self):
        folios = {"folio_1r": [["p_cross", "non_tilde"]]}
        quire_map = {"folio_1r": 1}
        report = self.engine.process_codex(folios, quire_map)
        self.assertIn("folio_1r", report)
        self.assertEqual(report["folio_1r"]["quire_id"], 1)


if __name__ == "__main__":
    unittest.main()
