"""Unit tests for src/voynich_syntax_parser.py."""

import re
import unittest
from collections import Counter
from pathlib import Path

from src.voynich_syntax_parser import chunk_tokens
from src.voynich_v1_classifier import assign_v1_section, tokenize_clean_words

REPO_ROOT = Path(__file__).resolve().parents[1]
IVTFF_PATH = REPO_ROOT / "data" / "ZL_ivtff_2b.txt"
LOCUS_RE = re.compile(r"^\s*<([^.>]+)\.[^,>]*([,][^>]*)?>\s*(.+)$")


class TestVoynichSyntaxParser(unittest.TestCase):
    def test_empty_and_span_continuity(self) -> None:
        self.assertEqual(chunk_tokens([]), [])

        toks = ["tsheos", "qopal", "chol", "cthol", "daimg", "fachys", "ykal", "ol", "daiin"]
        chunks = chunk_tokens(toks, mark_slot0=True)

        # Verify contiguous index coverage [0:len(toks)] with no gaps or overlaps
        cursor = 0
        for ch in chunks:
            self.assertEqual(ch.start_idx, cursor)
            self.assertEqual(ch.end_idx, cursor + ch.length)
            self.assertEqual(list(ch.tokens), toks[ch.start_idx : ch.end_idx])
            cursor = ch.end_idx
        self.assertEqual(cursor, len(toks))

        self.assertEqual(
            [(c.chunk_type, c.length, c.tokens) for c in chunks],
            [
                ("SLOT0_HEAD", 1, ("tsheos",)),
                ("CORE_RUN", 3, ("qopal", "chol", "cthol")),
                ("LINKER_RUN", 1, ("daimg",)),
                ("OTHER_RUN", 2, ("fachys", "ykal")),
                ("LINKER_RUN", 2, ("ol", "daiin")),
            ],
        )

    def test_p0_94_lines_535_chunks_benchmark(self) -> None:
        self.assertTrue(IVTFF_PATH.exists(), f"Missing {IVTFF_PATH}")
        p0_line_count = 0
        chunk_lengths: list[int] = []
        type_counts: Counter[str] = Counter()

        for ln in IVTFF_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ln or ln.startswith("#"):
                continue
            m = LOCUS_RE.match(ln)
            if not m:
                continue
            folio, placement, body = m.group(1), (m.group(2) or "").upper(), m.group(3)
            if assign_v1_section(folio) is None:
                continue
            if ("@P0" in placement) or (",P0" in placement):
                toks = tokenize_clean_words(body, min_len=2)
                if toks:
                    p0_line_count += 1
                    chunks = chunk_tokens(toks, mark_slot0=True)
                    chunk_lengths.append(len(chunks))
                    for ch in chunks:
                        type_counts[ch.chunk_type] += 1

        self.assertEqual(p0_line_count, 94)
        self.assertEqual(sum(type_counts.values()), 535)
        self.assertEqual(min(chunk_lengths), 3)
        self.assertEqual(sorted(chunk_lengths)[len(chunk_lengths) // 2], 6)
        self.assertEqual(max(chunk_lengths), 10)
        self.assertEqual(
            dict(type_counts),
            {
                "SLOT0_HEAD": 41,
                "CORE_RUN": 177,
                "LINKER_RUN": 77,
                "OTHER_RUN": 187,
                "SLOT0_SINGLETON": 53,
            },
        )


if __name__ == "__main__":
    unittest.main()


class TestVoynichSyntaxPlacementAndGrammar(unittest.TestCase):
    def test_classify_ivtff_placement(self) -> None:
        from src.voynich_syntax_parser import classify_ivtff_placement

        self.assertEqual(classify_ivtff_placement(",@P0"), "PROSE")
        self.assertEqual(classify_ivtff_placement(",+P"), "PROSE")
        self.assertEqual(classify_ivtff_placement(",@L"), "LABEL")
        self.assertEqual(classify_ivtff_placement(",@R"), "LABEL")
        self.assertEqual(classify_ivtff_placement(",@Z"), "OTHER")
        self.assertEqual(classify_ivtff_placement(None), "OTHER")

    def test_summarize_chunk_grammar_on_p0_and_f88r_prose(self) -> None:
        from src.voynich_syntax_parser import classify_ivtff_placement, summarize_chunk_grammar
        from src.voynich_v1_classifier import folio_to_index

        p0_seqs = []
        f88_prose_seqs = []
        lo88, hi88 = folio_to_index("f88r"), folio_to_index("f102v")

        for ln in IVTFF_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ln or ln.startswith("#"):
                continue
            m = LOCUS_RE.match(ln)
            if not m:
                continue
            folio, placement_raw, body = m.group(1), m.group(2) or "", m.group(3)
            placement_up = placement_raw.upper()
            toks = tokenize_clean_words(body, min_len=2)
            if not toks:
                continue

            if assign_v1_section(folio) is not None and (
                "@P0" in placement_up or ",P0" in placement_up
            ):
                p0_seqs.append(chunk_tokens(toks, mark_slot0=True))

            idx = folio_to_index(folio)
            if (
                idx is not None
                and lo88 is not None
                and hi88 is not None
                and lo88 <= idx <= hi88
                and classify_ivtff_placement(placement_raw) == "PROSE"
            ):
                f88_prose_seqs.append(chunk_tokens(toks, mark_slot0=False))

        p0_sum = summarize_chunk_grammar(p0_seqs)
        self.assertEqual(p0_sum["lines"], 94)
        self.assertEqual(p0_sum["total_chunks"], 535)
        self.assertEqual(sum(p0_sum["bigrams"].values()), 441)
        self.assertEqual(sum(p0_sum["trigrams"].values()), 347)
        self.assertEqual(p0_sum["core_other_alternation_count"], 222)

        f88_sum = summarize_chunk_grammar(f88_prose_seqs)
        self.assertEqual(f88_sum["lines"], 198)


class TestVoynichSyntaxSpanLengths(unittest.TestCase):
    def test_summarize_span_lengths_linker_in_core_prose(self) -> None:
        from src.voynich_syntax_parser import classify_ivtff_placement, summarize_span_lengths

        core_prose_seqs = []
        for ln in IVTFF_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ln or ln.startswith("#"):
                continue
            m = LOCUS_RE.match(ln)
            if not m:
                continue
            folio, placement_raw, body = m.group(1), m.group(2) or "", m.group(3)
            if assign_v1_section(folio) is None:
                continue
            if classify_ivtff_placement(placement_raw) != "PROSE":
                continue
            toks = tokenize_clean_words(body, min_len=2)
            if toks:
                core_prose_seqs.append(chunk_tokens(toks, mark_slot0=False))

        linker_sum = summarize_span_lengths(core_prose_seqs, "LINKER_RUN")
        self.assertEqual(linker_sum["total"], 1973)
        self.assertEqual(linker_sum["len_1"], 1764)
        self.assertEqual(linker_sum["len_2"], 187)
        self.assertEqual(linker_sum["len_3_plus"], 22)
        self.assertEqual(linker_sum["max_length"], 4)


class TestVoynichSyntaxAffixHarmony(unittest.TestCase):
    def test_summarize_affix_harmony_biological_core_and_recipes_other(self) -> None:
        from src.voynich_syntax_parser import classify_ivtff_placement, summarize_affix_harmony

        by_sec: dict[str, list] = {"BIOLOGICAL_F75R_F84V": [], "RECIPES_F103R_F116V": []}
        for ln in IVTFF_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            if not ln or ln.startswith("#"):
                continue
            m = LOCUS_RE.match(ln)
            if not m:
                continue
            folio, placement_raw, body = m.group(1), m.group(2) or "", m.group(3)
            sec = assign_v1_section(folio)
            if sec not in by_sec or classify_ivtff_placement(placement_raw) != "PROSE":
                continue
            toks = tokenize_clean_words(body, min_len=2)
            if toks:
                by_sec[sec].append(chunk_tokens(toks, mark_slot0=False))

        bio_core = summarize_affix_harmony(by_sec["BIOLOGICAL_F75R_F84V"], "CORE_RUN", min_length=3)
        rec_other = summarize_affix_harmony(by_sec["RECIPES_F103R_F116V"], "OTHER_RUN", min_length=3)

        self.assertEqual(bio_core["spans"], 370)
        self.assertEqual(bio_core["adjacent_pairs"], 1121)
        self.assertEqual(bio_core["same_prefix_adjacent"], 325)
        self.assertEqual(bio_core["same_suffix_adjacent"], 209)

        self.assertEqual(rec_other["spans"], 658)
        self.assertEqual(rec_other["adjacent_pairs"], 1878)
        self.assertEqual(rec_other["same_prefix_adjacent"], 151)
        self.assertEqual(rec_other["same_suffix_adjacent"], 147)
