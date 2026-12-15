"""v3 paradigm clustering and k5 -> kp -> k4 backoff evaluation for Voynich tokens."""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import (
    _extract_surface_stem,
    _token_chunk_types,
    split_folios_stratified,
)
from src.voynich_v1_classifier import classify_tokens

K5Key = tuple[str, str, str, str, str]
K4Key = tuple[str, str, str, str]


def build_training_paradigm_map(
    lines: Sequence[Any],
    train_keys: set[tuple[str, str]],
    shuffle_seed: int | None = None,
) -> dict[str, str]:
    """Fit stem -> PAR_<dominant_ending> strictly on training folios.

    Preserves unmerged surface stems and ending buckets with zero forced glosses.
    When shuffle_seed is provided, permutes paradigm labels across stems
    deterministically for null or ablation testing.
    """
    stem_endings: dict[str, Counter[str]] = defaultdict(Counter)

    for ln in lines:
        if not ln.tokens:
            continue
        pair = (ln.section if ln.section is not None else "UNSECTIONED", ln.folio)
        if pair not in train_keys:
            continue
        for tok in ln.tokens:
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            stem_endings[stem][end_b] += 1

    paradigm_map: dict[str, str] = {
        stem: f"PAR_{cnt.most_common(1)[0][0]}"
        for stem, cnt in stem_endings.items()
        if cnt
    }

    if shuffle_seed is not None and paradigm_map:
        stems_sorted = sorted(paradigm_map.keys())
        labels = [paradigm_map[s] for s in stems_sorted]
        random.Random(shuffle_seed).shuffle(labels)
        paradigm_map = dict(zip(stems_sorted, labels))

    return paradigm_map


def _smooth_distribution(
    counts: Counter[str],
    vocab: Sequence[str],
    alpha: float = 1.0,
) -> dict[str, float]:
    """Additive smoothing over the sorted ending-bucket vocabulary."""
    total = sum(counts.values())
    denom = total + alpha * len(vocab)
    return {bucket: (counts[bucket] + alpha) / denom for bucket in vocab}


def evaluate_paradigm_backoff(
    lines: Sequence[Any],
    test_fraction: float = 0.20,
    seed: int = 42,
    min_k5_support: int = 3,
    min_kp_support: int = 3,
    alpha: float = 1.0,
    shuffle_seed: int | None = None,
) -> dict[str, object]:
    """Evaluate k5 -> kp -> k4 suffix prediction on stratified held-out folios."""
    train_keys, test_keys = split_folios_stratified(
        lines, test_fraction=test_fraction, seed=seed
    )
    stem_to_paradigm = build_training_paradigm_map(
        lines, train_keys=train_keys, shuffle_seed=shuffle_seed
    )

    k5_counts: dict[K5Key, Counter[str]] = defaultdict(Counter)
    kp_counts: dict[K5Key, Counter[str]] = defaultdict(Counter)
    k4_counts: dict[K4Key, Counter[str]] = defaultdict(Counter)
    vocab_set: set[str] = set()

    train_records: list[tuple[str, str, str, str, str, str]] = []
    test_records: list[tuple[str, str, str, str, str, str]] = []

    for ln in lines:
        if not ln.tokens:
            continue
        pair = (ln.section if ln.section is not None else "UNSECTIONED", ln.folio)
        is_test = pair in test_keys
        toks = list(ln.tokens)
        classes = classify_tokens(toks)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]

        for idx, tok in enumerate(toks):
            cls = classes[idx]
            ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            prev_cls = classes[idx - 1] if idx > 0 else "<BOS>"
            next_cls = classes[idx + 1] if idx + 1 < len(toks) else "<EOS>"
            end_b = endings[idx]
            stem = _extract_surface_stem(tok, end_b)
            rec = (cls, ctype, prev_cls, next_cls, stem, end_b)

            if not is_test:
                train_records.append(rec)
                vocab_set.add(end_b)
                k5_counts[(cls, ctype, prev_cls, next_cls, stem)][end_b] += 1
                k4_counts[(cls, ctype, prev_cls, next_cls)][end_b] += 1
            else:
                test_records.append(rec)

    for cls, ctype, prev_cls, next_cls, stem, end_b in train_records:
        par = stem_to_paradigm.get(stem, "PAR_UNK")
        kp_counts[(cls, ctype, prev_cls, next_cls, par)][end_b] += 1

    vocab = sorted(vocab_set)
    correct = 0
    nll_sum = 0.0
    used_k5 = 0
    used_kp = 0
    used_k4 = 0
    kp_bucket_hits: Counter[str] = Counter()

    for cls, ctype, prev_cls, next_cls, stem, target in test_records:
        k5_key: K5Key = (cls, ctype, prev_cls, next_cls, stem)
        par = stem_to_paradigm.get(stem, "PAR_UNK")
        kp_key: K5Key = (cls, ctype, prev_cls, next_cls, par)
        k4_key: K4Key = (cls, ctype, prev_cls, next_cls)

        if sum(k5_counts[k5_key].values()) >= min_k5_support:
            probs = _smooth_distribution(k5_counts[k5_key], vocab=vocab, alpha=alpha)
            used_k5 += 1
        elif sum(kp_counts[kp_key].values()) >= min_kp_support:
            probs = _smooth_distribution(kp_counts[kp_key], vocab=vocab, alpha=alpha)
            used_kp += 1
            kp_bucket_hits[par] += 1
        else:
            probs = _smooth_distribution(k4_counts[k4_key], vocab=vocab, alpha=alpha)
            used_k4 += 1

        pred = max(vocab, key=lambda bucket: (probs[bucket], bucket))
        if pred == target:
            correct += 1
        nll_sum -= math.log(max(probs[target], 1e-12))

    total_test = len(test_records)
    accuracy = (correct / total_test) if total_test else 0.0
    perplexity = math.exp(nll_sum / total_test) if total_test else 0.0

    return {
        "n_test_tokens": total_test,
        "accuracy": accuracy,
        "perplexity": perplexity,
        "k5_used": used_k5,
        "kp_used": used_kp,
        "k4_used": used_k4,
        "paradigm_stem_count": len(stem_to_paradigm),
        "kp_bucket_hits": dict(kp_bucket_hits.most_common()),
    }
