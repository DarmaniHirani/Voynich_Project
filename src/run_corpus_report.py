"""Reproducible read-only CLI report across IVTFF sections, placements, and FVSM entries."""

from __future__ import annotations

from src.voynich_context_clusters import cluster_content_other
from src.voynich_heldout_eval import evaluate_heldout_folios
from src.voynich_null_model import load_ivtff_lines
from src.voynich_line_boundary_grammar import analyze_line_boundary_polarity
from src.voynich_position_suffix_model import evaluate_position_aware_backoff
from src.voynich_folio_inspector import format_folio_inspection, inspect_folio_lines
from src.voynich_paradigm_clusters import evaluate_paradigm_backoff
from src.voynich_null_model import load_ivtff_lines, run_within_line_permutation_null

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from src.voynich_syntax_parser import (
    chunk_tokens,
    classify_ivtff_placement,
    summarize_affix_harmony,
    summarize_chunk_grammar,
    summarize_span_lengths,
)
from src.voynich_v1_classifier import (
    assign_v1_section,
    classify_tokens,
    folio_to_index,
    tokenize_clean_words,
)

LOCUS_RE = re.compile(r"^\s*<([^.>]+)\.[^,>]*([,][^>]*)?>\s*(.+)$")
INPUT_RE = re.compile(r"^\s*Line\s+(\d+)\s+Input\s*:\s*(.+)$", re.IGNORECASE)
SYNTAX_RE = re.compile(r"^\s*Line\s+(\d+)\s+Syntax\s*:\s*(.+)$", re.IGNORECASE)


from src.voynich_anchor_alignment import (
    analyze_zodiac_sequence_continuity,
    link_herbal_p0_to_pharma_and_recipes,
)
from src.voynich_allograph_twins import find_allograph_twins


def _section_for_folio(folio: str) -> str | None:
    sec = assign_v1_section(folio)
    if sec:
        return sec
    idx = folio_to_index(folio)
    if idx is None:
        return None
    lo_a, hi_a = folio_to_index("f67r"), folio_to_index("f73v")
    lo_p, hi_p = folio_to_index("f88r"), folio_to_index("f102v")
    if lo_a is not None and hi_a is not None and lo_a <= idx <= hi_a:
        return "ASTRONOMICAL_F67R_F73V"
    if lo_p is not None and hi_p is not None and lo_p <= idx <= hi_p:
        return "PHARMACEUTICAL_F88R_F102V"
    return None


def build_report(
    ivtff_path: Path,
    fvsm_path: Path,
    include_v2: bool = False,
    include_v3: bool = False,
    v2_permutations: int = 100,
    seed: int = 42,
    include_v6: bool = False,
    include_v9: bool = False,
    include_v10: bool = False,
    include_v11: bool = False,
    folio: str | None = None,
    folio_max_lines: int | None = None,
) -> dict[str, object]:
    sections = [
        "HERBAL_F1R_F25V",
        "BIOLOGICAL_F75R_F84V",
        "RECIPES_F103R_F116V",
        "ASTRONOMICAL_F67R_F73V",
        "PHARMACEUTICAL_F88R_F102V",
    ]
    sec_toks: dict[str, Counter[str]] = {s: Counter() for s in sections}
    sec_lines: Counter[str] = Counter()

    placement_seqs: dict[str, list] = {"PROSE": [], "LABEL": [], "OTHER": []}
    p0_seqs: list = []
    plusp_seqs: list = []
    core_prose_by_sec: dict[str, list] = {
        "HERBAL_F1R_F25V": [],
        "BIOLOGICAL_F75R_F84V": [],
        "RECIPES_F103R_F116V": [],
    }

    for ln in ivtff_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln or ln.startswith("#"):
            continue
        m = LOCUS_RE.match(ln)
        if not m:
            continue
        folio, placement_raw, body = m.group(1), m.group(2) or "", m.group(3)
        sec = _section_for_folio(folio)
        if sec is None:
            continue
        toks = tokenize_clean_words(body, min_len=2)
        if not toks:
            continue

        sec_lines[sec] += 1
        sec_toks[sec].update(classify_tokens(toks))

        p_kind = classify_ivtff_placement(placement_raw)
        is_p0 = ("@P0" in placement_raw.upper()) or (",P0" in placement_raw.upper())
        is_plusp = "+P" in placement_raw.upper()

        chunks = chunk_tokens(toks, mark_slot0=is_p0)
        placement_seqs[p_kind].append(chunks)
        if is_p0 and assign_v1_section(folio) is not None:
            p0_seqs.append(chunks)
        elif is_plusp and assign_v1_section(folio) is not None:
            plusp_seqs.append(chunks)

        if sec in core_prose_by_sec and p_kind == "PROSE":
            core_prose_by_sec[sec].append(chunks)

    fvsm_aligned = 0
    fvsm_total_entries = 0
    fvsm_tok_counts: Counter[str] = Counter()
    last_entry: dict[str, object] | None = None

    for ln in fvsm_path.read_text(encoding="utf-8", errors="replace").splitlines():
        mi = INPUT_RE.match(ln)
        if mi:
            toks = tokenize_clean_words(mi.group(2), min_len=2)
            last_entry = {"tokens": toks, "syntax": ""}
            fvsm_total_entries += 1
            continue
        ms = SYNTAX_RE.match(ln)
        if ms and last_entry is not None and not last_entry["syntax"]:
            last_entry["syntax"] = ms.group(2).strip()
            toks_list: list[str] = last_entry["tokens"]  # type: ignore[assignment]
            chunks_arrow = [c.strip() for c in str(last_entry["syntax"]).split("→") if c.strip()]
            if len(chunks_arrow) == len(toks_list):
                fvsm_aligned += 1
                fvsm_tok_counts.update(classify_tokens(toks_list))

    section_summary = {
        s: {
            "lines": sec_lines[s],
            "tokens": sum(sec_toks[s].values()),
            "v1_classes": dict(sec_toks[s]),
        }
        for s in sections
    }

    span_lengths_by_sec = {
        s: {
            ctype: summarize_span_lengths(seqs, ctype)
            for ctype in ("OTHER_RUN", "CORE_RUN", "LINKER_RUN")
        }
        for s, seqs in core_prose_by_sec.items()
    }
    harmony_by_sec = {
        s: {
            ctype: summarize_affix_harmony(seqs, ctype, min_length=3)
            for ctype in ("OTHER_RUN", "CORE_RUN")
        }
        for s, seqs in core_prose_by_sec.items()
    }

    _report_payload = {
        "sections": section_summary,
        "span_lengths_by_section": span_lengths_by_sec,
        "affix_harmony_by_section": harmony_by_sec,
        "placements": {k: summarize_chunk_grammar(v) for k, v in placement_seqs.items()},
        "p0_prose_grammar": summarize_chunk_grammar(p0_seqs),
        "plusp_prose_grammar": summarize_chunk_grammar(plusp_seqs),
        "fvsm": {
            "aligned_lines": fvsm_aligned,
            "total_input_entries": fvsm_total_entries,
            "aligned_tokens": sum(fvsm_tok_counts.values()),
            "v1_classes": dict(fvsm_tok_counts),
        },
    }
    if include_v2:
        _v2_lines = load_ivtff_lines(ivtff_path)
        _report_payload["v2"] = {
            "null_model": run_within_line_permutation_null(
                _v2_lines, n_permutations=v2_permutations, seed=seed
            ),
            "content_other_clusters": cluster_content_other(_v2_lines),
            "heldout_eval": evaluate_heldout_folios(
                _v2_lines, test_fraction=0.20, seed=seed
            ),
        }
    if include_v3:
        _v3_lines = load_ivtff_lines(ivtff_path)
        _report_payload["v3"] = {
            "paradigm_backoff": evaluate_paradigm_backoff(
                _v3_lines,
                test_fraction=0.20,
                seed=42,
                min_k5_support=3,
                min_kp_support=3,
                alpha=1.0,
            )
        }
    if include_v6:
        _v6_lines = load_ivtff_lines(ivtff_path)
        _report_payload["v6"] = {
            "zodiac_sequence": analyze_zodiac_sequence_continuity(_v6_lines),
            "herbal_p0_links": link_herbal_p0_to_pharma_and_recipes(_v6_lines),
        }
    if include_v9:
        _v9_lines = load_ivtff_lines(ivtff_path)
        _report_payload["v9"] = {
            "allograph_twins": find_allograph_twins(_v9_lines, min_stem_freq=8, min_cosine=0.88),
        }
    if include_v10:
        _v10_lines = load_ivtff_lines(ivtff_path)
        _report_payload["v10"] = analyze_line_boundary_polarity(_v10_lines)
    if include_v11:
        _v11_lines = load_ivtff_lines(ivtff_path)
        _report_payload["v11"] = evaluate_position_aware_backoff(_v11_lines, seed=seed)
    if folio:
        _folio_lines = load_ivtff_lines(ivtff_path)
        _report_payload["folio_inspection"] = inspect_folio_lines(_folio_lines, folio, max_lines=folio_max_lines)

    return _report_payload


def _json_ready(obj: object) -> object:
    if isinstance(obj, dict):
        return {
            (" -> ".join(str(part) for part in k) if isinstance(k, tuple) else str(k)): _json_ready(v)
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [_json_ready(item) for item in obj]
    return obj


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate read-only Voynich structural report.")
    parser.add_argument("--ivtff", type=Path, default=Path("data/ZL_ivtff_2b.txt"))
    parser.add_argument("--fvsm", type=Path, default=Path("data/voynich_eva_full.txt"))
    parser.add_argument("--json", "--json-out", dest="json_out", type=Path, default=None)
    parser.add_argument("--v2", action="store_true", help="Include v2 null, slot, and held-out metrics.")
    parser.add_argument("--v3", action="store_true", help="Include v3 paradigm clustering (k5 -> kp -> k4) held-out backoff metrics.")
    parser.add_argument("--v6", action="store_true", help="Include v6 f67r-f73v zodiac sequence and Herbal @P0 cross-section alignment.")
    parser.add_argument("--v9", action="store_true", help="Include v9 cross-register scribal allograph twins.")
    parser.add_argument("--v10", action="store_true", help="Include v10 line-boundary grammatical polarity.")
    parser.add_argument("--v11", action="store_true", help="Include v11 position-aware suffix prediction.")
    parser.add_argument("--folio", type=str, default=None, help="Inspect a single folio's chunks and boundary slots.")
    parser.add_argument("--folio-max-lines", type=int, default=None, help="Optional line cap when --folio is set.")
    parser.add_argument("--v2-permutations", type=int, default=100, help="Permutations when --v2 is enabled.")
    parser.add_argument("--md-out", type=Path, default=None)
    args = parser.parse_args()

    rep = build_report(
        args.ivtff,
        args.fvsm,
        include_v2=args.v2,
        v2_permutations=args.v2_permutations,
        include_v3=args.v3,
        include_v6=args.v6,
        include_v9=args.v9,
        include_v10=args.v10,
        include_v11=args.v11,
        folio=args.folio,
        folio_max_lines=args.folio_max_lines,
    )
    sec_map: dict[str, dict[str, object]] = rep["sections"]  # type: ignore[assignment]
    fvsm_map: dict[str, object] = rep["fvsm"]  # type: ignore[assignment]
    p0_map: dict[str, object] = rep["p0_prose_grammar"]  # type: ignore[assignment]
    pp_map: dict[str, object] = rep["plusp_prose_grammar"]  # type: ignore[assignment]

    lines_out = ["# Voynich Structural Grammar Report", "", "## Sections"]
    for s_name, s_data in sec_map.items():
        lines_out.append(f"- **{s_name}**: lines={s_data['lines']}, tokens={s_data['tokens']}")
    lines_out.extend(
        [
            "",
            "## Prose Grammar (@P0 vs. +P)",
            f"- **@P0**: lines={p0_map['lines']}, chunks={p0_map['total_chunks']}, CORE<->OTHER rate={float(p0_map['core_other_alternation_rate']):.3f}",
            f"- **+P**: lines={pp_map['lines']}, chunks={pp_map['total_chunks']}, CORE<->OTHER rate={float(pp_map['core_other_alternation_rate']):.3f}",
            "",
            "## FVSM Alignment",
            f"- **→ aligned lines**: {fvsm_map['aligned_lines']} / {fvsm_map['total_input_entries']} ({fvsm_map['aligned_tokens']} tokens)",
        ]
    )
    md_text = "\n".join(lines_out) + "\n"
    print(md_text, end="")

    if "v9" in rep:
        v9_sec = rep["v9"]
        assert isinstance(v9_sec, dict)
        twins = v9_sec.get("allograph_twins", [])
        assert isinstance(twins, list)
        print(f"\n## v9 Cross-Register Scribal Allograph Twins (count={len(twins)})")
        for row in twins[:12]:
            print(
                f"- **cos={float(row['cosine']):.4f}**: `{row['reg_a_stem']}` (n={row['reg_a_count']}) "
                f"<--> `{row['reg_b_stem']}` (n={row['reg_b_count']})"
            )

    if "v10" in rep:
        v10_sec = rep["v10"]
        assert isinstance(v10_sec, dict)
        ratios = v10_sec.get("polarity_ratios", {})
        totals = v10_sec.get("slot_totals", {})
        print("\n## v10 Line-Boundary Grammatical Polarity")
        print(f"- **slot_totals**: {totals}")
        print(f"- **polarity_ratios**: {ratios}")

    if "v11" in rep:
        v11_sec = rep["v11"]
        assert isinstance(v11_sec, dict)
        print("\n## v11 Position-Aware Suffix Prediction")
        print(
            f"- **accuracy**: {v11_sec.get('accuracy')} "
            f"(baseline={v11_sec.get('baseline_accuracy')}, "
            f"delta={v11_sec.get('delta_accuracy')}, "
            f"ppl={v11_sec.get('perplexity')})"
        )

    if "folio_inspection" in rep:
        f_sec = rep["folio_inspection"]
        assert isinstance(f_sec, dict)
        print("\n" + format_folio_inspection(f_sec))

    if "v2" in rep:
        v2_sec = rep["v2"]
        assert isinstance(v2_sec, dict)
        print("\n## v2 Structural Verification")
        for m_name, m_stats in v2_sec["null_model"]["metrics"].items():
            print(
                f"- **null:{m_name}**: obs={m_stats['observed']:.4f}, "
                f"null={m_stats['null_mean']:.4f}+/-{m_stats['null_sd']:.4f}, "
                f"z={m_stats['z_score']:+.2f}, p={m_stats['p_empirical']:.4g}"
            )
        nc = v2_sec["heldout_eval"]["next_class"]
        ms = v2_sec["heldout_eval"]["masked_suffix"]
        print(
            f"- **heldout_80_20**: next_class_acc={nc['accuracy']:.3f} (ppl={nc['perplexity']:.2f}), "
            f"masked_suffix_acc={ms['accuracy']:.3f} (ppl={ms['perplexity']:.2f})"
        )

    if "v6" in rep:
        v6_sec = rep["v6"]
        assert isinstance(v6_sec, dict)
        z_seq = v6_sec["zodiac_sequence"]
        h_lnk = v6_sec["herbal_p0_links"]
        assert isinstance(z_seq, dict) and isinstance(h_lnk, dict)
        print("\n## v6 Anchor Alignment")
        print(
            f"- **zodiac_f67r_f73v**: folios={z_seq['folio_count']}, "
            f"transitions={len(z_seq['adjacent_transitions'])}, "
            f"repeated_stems={len(z_seq['repeated_stems'])}"
        )
        print(
            f"- **herbal_p0_links**: herbal_p0_stems={h_lnk['herbal_p0_stem_count']}, "
            f"reappearing={h_lnk['reappearing_stem_count']}, "
            f"unlinked={len(h_lnk['unlinked_stems'])}"
        )

    if args.json_out is not None:
        args.json_out.write_text(json.dumps(_json_ready(rep), indent=2) + "\n", encoding="utf-8")
    if args.md_out is not None:
        args.md_out.write_text(md_text, encoding="utf-8")


if __name__ == "__main__":
    main()
