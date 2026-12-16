"""v13 read-only error and boundary audit for position-aware suffix prediction."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import (
    _extract_surface_stem,
    _token_chunk_types,
    split_folios_stratified,
)
from src.voynich_null_model import load_ivtff_lines
from src.voynich_paradigm_clusters import _smooth_distribution, build_training_paradigm_map
from src.voynich_position_suffix_model import classify_line_slot
from src.voynich_v1_classifier import classify_tokens

SLOTS = ("P0_INIT", "LINE_INIT", "MEDIAL", "LINE_FINAL")


def audit_v11_errors(
    lines: Sequence[Any],
    seed: int = 42,
    top_n_folios: int = 10,
) -> dict[str, Any]:
    """Audit held-out suffix errors by line slot, folio, and ending confusion pairs."""
    train_keys, test_keys = split_folios_stratified(lines, test_fraction=0.20, seed=seed)
    stem_to_par = build_training_paradigm_map(lines, train_keys=train_keys)

    k5_slot_counts: defaultdict[tuple[str, str, str, str, str, str], Counter[str]] = defaultdict(Counter)
    kp_counts: defaultdict[tuple[str, str, str, str, str], Counter[str]] = defaultdict(Counter)
    k4_counts: defaultdict[tuple[str, str, str, str], Counter[str]] = defaultdict(Counter)
    vocab_set: set[str] = set()
    folio_sections: dict[str, str] = {}
    test_items: list[tuple[str, str, str, str, str, str, str, str]] = []

    for ln in lines:
        toks = list(ln.tokens)
        if len(toks) < 3:
            continue
        sec = str(ln.section) if getattr(ln, "section", None) else "UNSECTIONED"
        pair = (sec, ln.folio)
        folio_sections.setdefault(str(ln.folio), sec)
        is_test = pair in test_keys
        is_p0 = bool(getattr(ln, "is_p0", False))
        classes = classify_tokens(toks)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]
        n_toks = len(toks)

        for idx, tok in enumerate(toks):
            cls = classes[idx]
            ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            prev_cls = classes[idx - 1] if idx > 0 else "<BOS>"
            next_cls = classes[idx + 1] if idx + 1 < n_toks else "<EOS>"
            end_b = endings[idx]
            stem = _extract_surface_stem(tok, end_b)
            slot = classify_line_slot(idx, n_toks, is_p0)
            if not is_test:
                vocab_set.add(end_b)
                k5_slot_counts[(cls, ctype, prev_cls, next_cls, stem, slot)][end_b] += 1
                k4_counts[(cls, ctype, prev_cls, next_cls)][end_b] += 1
            else:
                test_items.append((str(ln.folio), slot, cls, ctype, prev_cls, next_cls, stem, end_b))

    for ln in lines:
        toks = list(ln.tokens)
        if len(toks) < 3:
            continue
        sec = str(ln.section) if getattr(ln, "section", None) else "UNSECTIONED"
        pair = (sec, ln.folio)
        if pair in test_keys:
            continue
        is_p0 = bool(getattr(ln, "is_p0", False))
        classes = classify_tokens(toks)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]
        n_toks = len(toks)
        for idx, tok in enumerate(toks):
            cls = classes[idx]
            ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            prev_cls = classes[idx - 1] if idx > 0 else "<BOS>"
            next_cls = classes[idx + 1] if idx + 1 < n_toks else "<EOS>"
            end_b = endings[idx]
            stem = _extract_surface_stem(tok, end_b)
            par = stem_to_par.get(stem, "PAR_UNK")
            kp_counts[(cls, ctype, prev_cls, next_cls, par)][end_b] += 1

    vocab = sorted(vocab_set)
    slot_tot: Counter[str] = Counter()
    slot_ok: Counter[str] = Counter()
    folio_tot: Counter[str] = Counter()
    folio_err: Counter[str] = Counter()
    confusions: Counter[tuple[str, str]] = Counter()

    for folio, slot, cls, ctype, prev_cls, next_cls, stem, target in test_items:
        par = stem_to_par.get(stem, "PAR_UNK")
        k5_s_key = (cls, ctype, prev_cls, next_cls, stem, slot)
        kp_key = (cls, ctype, prev_cls, next_cls, par)
        k4_key = (cls, ctype, prev_cls, next_cls)

        if sum(k5_slot_counts[k5_s_key].values()) >= 3:
            probs = _smooth_distribution(k5_slot_counts[k5_s_key], vocab=vocab, alpha=1.0)
        elif sum(kp_counts[kp_key].values()) >= 3:
            probs = _smooth_distribution(kp_counts[kp_key], vocab=vocab, alpha=1.0)
        else:
            probs = _smooth_distribution(k4_counts[k4_key], vocab=vocab, alpha=1.0)

        pred = max(vocab, key=lambda b: (probs[b], b))
        slot_tot[slot] += 1
        folio_tot[folio] += 1
        if pred == target:
            slot_ok[slot] += 1
        else:
            folio_err[folio] += 1
            confusions[(target, pred)] += 1

    slot_summary = {
        s: {
            "correct": slot_ok[s],
            "total": slot_tot[s],
            "errors": slot_tot[s] - slot_ok[s],
            "accuracy": round(slot_ok[s] / max(1, slot_tot[s]), 4),
        }
        for s in SLOTS
    }

    ranked_folios = sorted(
        folio_tot.keys(),
        key=lambda f: (-folio_err[f], -folio_err[f] / max(1, folio_tot[f]), f),
    )
    top_folios = [
        {
            "folio": f,
            "section": folio_sections.get(f, "UNSECTIONED"),
            "errors": folio_err[f],
            "total": folio_tot[f],
            "error_rate": round(folio_err[f] / max(1, folio_tot[f]), 4),
        }
        for f in ranked_folios[:top_n_folios]
    ]

    top_confusions = [
        {"true": t_eb, "pred": p_eb, "count": cnt}
        for (t_eb, p_eb), cnt in confusions.most_common(10)
    ]

    return {
        "seed": seed,
        "total_tokens": sum(slot_tot.values()),
        "total_errors": sum(folio_err.values()),
        "slot_summary": slot_summary,
        "top_error_folios": top_folios,
        "top_confusions": top_confusions,
    }


if __name__ == "__main__":
    all_lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
    res = audit_v11_errors(all_lines, seed=42)
    print("Total tokens:", res["total_tokens"], "Total errors:", res["total_errors"])
    print("Slot accuracy:", {k: v["accuracy"] for k, v in res["slot_summary"].items()})
    print("Top error folio:", res["top_error_folios"][0])
