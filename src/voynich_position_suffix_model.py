"""v11 position-aware suffix prediction: k5 + line_slot -> kp -> k4."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import (
    _extract_surface_stem,
    _token_chunk_types,
    split_folios_stratified,
)
from src.voynich_paradigm_clusters import (
    K4Key,
    K5Key,
    _smooth_distribution,
    build_training_paradigm_map,
    evaluate_paradigm_backoff,
)
from src.voynich_v1_classifier import classify_tokens

K5SlotKey = tuple[str, str, str, str, str, str]


def classify_line_slot(idx: int, line_len: int, is_p0: bool) -> str:
    """Assign four-slot boundary label without merging surface variants."""
    if idx == 0:
        return "P0_INIT" if is_p0 else "LINE_INIT"
    if idx == line_len - 1:
        return "LINE_FINAL"
    return "MEDIAL"


def evaluate_position_aware_backoff(
    lines: Sequence[Any],
    test_fraction: float = 0.20,
    seed: int = 42,
    min_line_len: int = 3,
    min_k5_support: int = 3,
    min_kp_support: int = 3,
    alpha: float = 1.0,
    shuffle_seed: int | None = None,
) -> dict[str, object]:
    """Evaluate k5 + line_slot -> kp -> k4 on the stratified held-out split."""
    train_keys, test_keys = split_folios_stratified(
        lines, test_fraction=test_fraction, seed=seed
    )
    stem_to_paradigm = build_training_paradigm_map(
        lines, train_keys=train_keys, shuffle_seed=shuffle_seed
    )

    k5_slot_counts: dict[K5SlotKey, Counter[str]] = defaultdict(Counter)
    kp_counts: dict[K5Key, Counter[str]] = defaultdict(Counter)
    k4_counts: dict[K4Key, Counter[str]] = defaultdict(Counter)
    vocab_set: set[str] = set()

    train_records: list[tuple[str, str, str, str, str, str, str]] = []
    test_records: list[tuple[str, str, str, str, str, str, str]] = []

    for ln in lines:
        toks = list(ln.tokens)
        if len(toks) < min_line_len:
            continue
        pair = (ln.section if ln.section is not None else "UNSECTIONED", ln.folio)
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
            rec = (cls, ctype, prev_cls, next_cls, stem, slot, end_b)

            if not is_test:
                train_records.append(rec)
                vocab_set.add(end_b)
                k5_slot_counts[(cls, ctype, prev_cls, next_cls, stem, slot)][end_b] += 1
                k4_counts[(cls, ctype, prev_cls, next_cls)][end_b] += 1
            else:
                test_records.append(rec)

    for cls, ctype, prev_cls, next_cls, stem, _slot, end_b in train_records:
        par = stem_to_paradigm.get(stem, "PAR_UNK")
        kp_counts[(cls, ctype, prev_cls, next_cls, par)][end_b] += 1

    vocab = sorted(vocab_set)
    correct = 0
    nll_sum = 0.0
    used_k5_slot = 0
    used_kp = 0
    used_k4 = 0
    slot_correct: Counter[str] = Counter()
    slot_total: Counter[str] = Counter()

    for cls, ctype, prev_cls, next_cls, stem, slot, target in test_records:
        k5_slot_key: K5SlotKey = (cls, ctype, prev_cls, next_cls, stem, slot)
        par = stem_to_paradigm.get(stem, "PAR_UNK")
        kp_key: K5Key = (cls, ctype, prev_cls, next_cls, par)
        k4_key: K4Key = (cls, ctype, prev_cls, next_cls)

        if sum(k5_slot_counts[k5_slot_key].values()) >= min_k5_support:
            probs = _smooth_distribution(k5_slot_counts[k5_slot_key], vocab=vocab, alpha=alpha)
            used_k5_slot += 1
        elif sum(kp_counts[kp_key].values()) >= min_kp_support:
            probs = _smooth_distribution(kp_counts[kp_key], vocab=vocab, alpha=alpha)
            used_kp += 1
        else:
            probs = _smooth_distribution(k4_counts[k4_key], vocab=vocab, alpha=alpha)
            used_k4 += 1

        pred = max(vocab, key=lambda b: (probs[b], b))
        is_hit = 1 if pred == target else 0
        correct += is_hit
        slot_total[slot] += 1
        slot_correct[slot] += is_hit
        p_target = max(probs.get(target, 1e-12), 1e-12)
        nll_sum += -math.log(p_target)

    total = len(test_records)
    acc = round(correct / total, 4) if total else 0.0
    perplexity = round(math.exp(nll_sum / total), 4) if total else 0.0
    slot_accuracy = {
        s: round(slot_correct[s] / slot_total[s], 4)
        for s in sorted(slot_total.keys())
        if slot_total[s] > 0
    }

    baseline_res = evaluate_paradigm_backoff(
        lines,
        test_fraction=test_fraction,
        seed=seed,
        min_k5_support=min_k5_support,
        min_kp_support=min_kp_support,
        alpha=alpha,
        shuffle_seed=shuffle_seed,
    )
    baseline_acc = float(baseline_res["accuracy"])  # type: ignore[arg-type]

    return {
        "accuracy": acc,
        "baseline_accuracy": baseline_acc,
        "delta_accuracy": round(acc - baseline_acc, 4),
        "perplexity": perplexity,
        "test_tokens": total,
        "backoff_counts": {
            "k5_slot": used_k5_slot,
            "kp": used_kp,
            "k4": used_k4,
        },
        "slot_accuracy": slot_accuracy,
    }
