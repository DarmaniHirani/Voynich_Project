"""v4 cross-section paradigm transfer evaluation (Herbal -> Pharmaceutical & Recipes)."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem, _token_chunk_types
from src.voynich_paradigm_clusters import build_training_paradigm_map
from src.voynich_v1_classifier import classify_tokens

ContextRow = tuple[str, str, str, str, str, str]
K5Key = tuple[str, str, str, str, str]
K4Key = tuple[str, str, str, str]


def _folio_num(folio: str) -> tuple[int, str]:
    """Extract numeric folio index and suffix for range filtering."""
    match = re.match(r"^f?(\d+)([rv].*)$", folio.strip().lower())
    if not match:
        return (10_000, folio.strip().lower())
    return (int(match.group(1)), match.group(2))


def _in_folio_range(folio: str, start_num: int, end_num: int) -> bool:
    """Return True when a folio number falls within [start_num, end_num]."""
    num, _ = _folio_num(folio)
    return start_num <= num <= end_num


def _smooth_distribution(
    counts: Counter[str],
    vocab: Sequence[str],
    alpha: float = 1.0,
) -> dict[str, float]:
    """Compute additive-smoothed distribution over ending buckets."""
    total = sum(counts.values())
    denom = total + alpha * len(vocab)
    return {bucket: (counts[bucket] + alpha) / denom for bucket in vocab}


def evaluate_cross_section_transfer(
    lines: Sequence[Any],
    min_k5_support: int = 3,
    min_kp_support: int = 3,
    alpha: float = 1.0,
    shuffle_seed: int | None = None,
) -> dict[str, Any]:
    """Train paradigms on Herbal (f1r-f25v) and evaluate on Pharmaceutical and Recipes."""
    train_keys: set[tuple[str, str]] = set()
    for ln in lines:
        if not ln.tokens:
            continue
        sec = ln.section if ln.section is not None else "UNSECTIONED"
        if sec.startswith("HERBAL") or _in_folio_range(ln.folio, 1, 25):
            train_keys.add((sec, ln.folio))

    stem_to_par = build_training_paradigm_map(
        lines, train_keys=train_keys, shuffle_seed=shuffle_seed
    )

    k5_counts: dict[K5Key, Counter[str]] = defaultdict(Counter)
    kp_counts: dict[K5Key, Counter[str]] = defaultdict(Counter)
    k4_counts: dict[K4Key, Counter[str]] = defaultdict(Counter)
    vocab_set: set[str] = set()
    train_rows: list[ContextRow] = []

    target_buckets: dict[str, list[ContextRow]] = {
        "pharma_f88r_f102v": [],
        "recipes_f103r_f116v": [],
    }

    for ln in lines:
        if not ln.tokens:
            continue
        sec = ln.section if ln.section is not None else "UNSECTIONED"
        pair = (sec, ln.folio)
        toks = list(ln.tokens)
        classes = classify_tokens(toks)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]

        in_pharma = _in_folio_range(ln.folio, 88, 102) or ("PHARMACEUTICAL" in sec)
        in_recipes = _in_folio_range(ln.folio, 103, 116) or ("RECIPES" in sec)

        for idx, tok in enumerate(toks):
            cls = classes[idx]
            ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            prev_cls = classes[idx - 1] if idx > 0 else "<BOS>"
            next_cls = classes[idx + 1] if idx + 1 < len(toks) else "<EOS>"
            end_b = endings[idx]
            stem = _extract_surface_stem(tok, end_b)
            row: ContextRow = (cls, ctype, prev_cls, next_cls, stem, end_b)

            if pair in train_keys:
                train_rows.append(row)
                vocab_set.add(end_b)
                k5_counts[(cls, ctype, prev_cls, next_cls, stem)][end_b] += 1
                k4_counts[(cls, ctype, prev_cls, next_cls)][end_b] += 1
            if in_pharma and pair not in train_keys:
                vocab_set.add(end_b)
                target_buckets["pharma_f88r_f102v"].append(row)
            if in_recipes and pair not in train_keys:
                vocab_set.add(end_b)
                target_buckets["recipes_f103r_f116v"].append(row)

    for cls, ctype, prev_cls, next_cls, stem, end_b in train_rows:
        par = stem_to_par.get(stem, "PAR_UNK")
        kp_counts[(cls, ctype, prev_cls, next_cls, par)][end_b] += 1

    vocab = sorted(vocab_set)

    def _score_rows(rows: list[ContextRow], mode: str) -> dict[str, float | int]:
        if not rows:
            return {
                "n": 0,
                "accuracy": 0.0,
                "perplexity": 0.0,
                "k5_used": 0,
                "kp_used": 0,
                "k4_used": 0,
            }
        correct = 0
        nll = 0.0
        used_k5 = 0
        used_kp = 0
        used_k4 = 0

        for cls, ctype, prev_cls, next_cls, stem, target in rows:
            k5_key: K5Key = (cls, ctype, prev_cls, next_cls, stem)
            par = stem_to_par.get(stem, "PAR_UNK")
            kp_key: K5Key = (cls, ctype, prev_cls, next_cls, par)
            k4_key: K4Key = (cls, ctype, prev_cls, next_cls)

            if mode in ("v2_k5_k4", "v3_k5_kp_k4") and sum(k5_counts[k5_key].values()) >= min_k5_support:
                probs = _smooth_distribution(k5_counts[k5_key], vocab=vocab, alpha=alpha)
                used_k5 += 1
            elif mode == "v3_k5_kp_k4" and sum(kp_counts[kp_key].values()) >= min_kp_support:
                probs = _smooth_distribution(kp_counts[kp_key], vocab=vocab, alpha=alpha)
                used_kp += 1
            else:
                probs = _smooth_distribution(k4_counts[k4_key], vocab=vocab, alpha=alpha)
                used_k4 += 1

            pred = max(vocab, key=lambda b: (probs[b], b))
            if pred == target:
                correct += 1
            nll -= math.log(max(probs.get(target, 1e-12), 1e-12))

        n = len(rows)
        return {
            "n": n,
            "accuracy": correct / n,
            "perplexity": math.exp(nll / n),
            "k5_used": used_k5,
            "kp_used": used_kp,
            "k4_used": used_k4,
        }

    targets_out: dict[str, dict[str, dict[str, float | int]]] = {}
    for bucket_name, rows in target_buckets.items():
        targets_out[bucket_name] = {
            mode: _score_rows(rows, mode)
            for mode in ("k4_only", "v2_k5_k4", "v3_k5_kp_k4")
        }

    return {
        "train_tokens": len(train_rows),
        "paradigm_stem_count": len(stem_to_par),
        "vocab_size": len(vocab),
        "shuffle_seed": shuffle_seed,
        "targets": targets_out,
    }
