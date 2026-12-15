"""Stratified 80/20 folio-level held-out evaluation for v2 grammar & harmony."""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_null_model import ParsedCorpusLine, load_ivtff_lines
from src.voynich_syntax_parser import chunk_tokens
from src.voynich_v1_classifier import classify_tokens


def split_folios_stratified(
    lines: Sequence[ParsedCorpusLine],
    test_fraction: float = 0.20,
    seed: int = 42,
) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """Deterministically split (section_key, folio) pairs 80/20 within each section."""
    by_section: dict[str, set[str]] = defaultdict(set)
    for ln in lines:
        sec_key = ln.section if ln.section is not None else "UNSECTIONED"
        by_section[sec_key].add(ln.folio)

    rng = random.Random(seed)
    train_keys: set[tuple[str, str]] = set()
    test_keys: set[tuple[str, str]] = set()

    for sec_key in sorted(by_section):
        folios = sorted(by_section[sec_key])
        rng.shuffle(folios)
        if len(folios) <= 1:
            n_test = 0
        else:
            n_test = max(1, min(len(folios) - 1, round(len(folios) * test_fraction)))
        held_out = set(folios[:n_test])
        for f in folios:
            pair = (sec_key, f)
            if f in held_out:
                test_keys.add(pair)
            else:
                train_keys.add(pair)

    return train_keys, test_keys


def _token_chunk_types(tokens: Sequence[str]) -> list[str]:
    """Return per-token structural chunk type for a token sequence."""
    out: list[str] = []
    for ch in chunk_tokens(list(tokens), mark_slot0=False):
        out.extend([ch.chunk_type] * len(ch.tokens))
    return out


def _extract_surface_stem(token: str, ending_bucket: str) -> str:
    """Return surface stem when a hyphenated bucket suffix matches with >=2 stem chars."""
    bare = ending_bucket[1:] if ending_bucket.startswith("-") else ""
    if bare and token.endswith(bare) and len(token) - len(bare) >= 2:
        return token[: -len(bare)]
    return token


def _perplexity_from_counts(
    targets: Sequence[str],
    cond_counts: dict[tuple[str, ...], Counter[str]],
    contexts: Sequence[tuple[str, ...]],
    vocab: Sequence[str],
    alpha: float = 1.0,
) -> tuple[float, float]:
    """Compute top-1 accuracy and perplexity for conditional categorical predictions."""
    if not targets:
        return 0.0, 0.0

    v_size = max(1, len(vocab))
    correct = 0
    neg_log_prob_sum = 0.0

    for ctx, actual in zip(contexts, targets):
        c_counter = cond_counts.get(ctx, Counter())
        total_c = sum(c_counter.values())
        denom = total_c + alpha * v_size

        best_label = vocab[0]
        best_score = -1.0
        for label in vocab:
            score = c_counter[label] + alpha
            if score > best_score:
                best_score = score
                best_label = label

        if best_label == actual:
            correct += 1

        prob = (c_counter[actual] + alpha) / denom
        neg_log_prob_sum += -math.log(prob)

    acc = correct / len(targets)
    ppl = math.exp(neg_log_prob_sum / len(targets))
    return acc, ppl


def _evaluate_suffix_backoff(
    targets: Sequence[str],
    k5_contexts: Sequence[tuple[str, str, str, str, str]],
    k4_contexts: Sequence[tuple[str, str, str, str]],
    k5_counts: dict[tuple[str, str, str, str, str], Counter[str]],
    k4_counts: dict[tuple[str, str, str, str], Counter[str]],
    vocab: Sequence[str],
    min_k5_support: int = 3,
    alpha: float = 1.0,
) -> tuple[float, float, int]:
    """Evaluate k5 -> k4 hierarchical backoff on held-out targets."""
    if not targets:
        return 0.0, 0.0, 0

    v_size = max(1, len(vocab))
    correct = 0
    neg_log_prob_sum = 0.0
    used_k5 = 0

    for k5_ctx, k4_ctx, actual in zip(k5_contexts, k4_contexts, targets):
        k5_dist = k5_counts.get(k5_ctx)
        if k5_dist is not None and sum(k5_dist.values()) >= min_k5_support:
            dist = k5_dist
            used_k5 += 1
        else:
            dist = k4_counts.get(k4_ctx, Counter())

        total_c = sum(dist.values())
        denom = total_c + alpha * v_size

        best_label = vocab[0]
        best_score = -1.0
        for label in vocab:
            score = dist[label] + alpha
            if score > best_score:
                best_score = score
                best_label = label

        if best_label == actual:
            correct += 1

        prob = (dist[actual] + alpha) / denom
        neg_log_prob_sum += -math.log(prob)

    acc = correct / len(targets)
    ppl = math.exp(neg_log_prob_sum / len(targets))
    return acc, ppl, used_k5


def evaluate_heldout_folios(
    lines: Sequence[ParsedCorpusLine],
    test_fraction: float = 0.20,
    seed: int = 42,
    alpha: float = 1.0,
    min_k5_support: int = 3,
) -> dict[str, object]:
    """Train conditional class & k5->k4 backoff suffix models on 80% folios."""
    train_keys, test_keys = split_folios_stratified(lines, test_fraction=test_fraction, seed=seed)

    class_cond_counts: dict[tuple[str, ...], Counter[str]] = defaultdict(Counter)
    k5_suffix_counts: dict[tuple[str, str, str, str, str], Counter[str]] = defaultdict(Counter)
    k4_suffix_counts: dict[tuple[str, str, str, str], Counter[str]] = defaultdict(Counter)
    class_vocab_set: set[str] = set()
    suffix_vocab_set: set[str] = set()
    train_class_prior: Counter[str] = Counter()
    train_suffix_prior: Counter[str] = Counter()

    test_class_targets: list[str] = []
    test_class_contexts: list[tuple[str, ...]] = []
    test_suffix_targets: list[str] = []
    test_k5_contexts: list[tuple[str, str, str, str, str]] = []
    test_k4_contexts: list[tuple[str, str, str, str]] = []

    train_lines_count = 0
    test_lines_count = 0

    for ln in lines:
        if not ln.tokens:
            continue
        sec_key = ln.section if ln.section is not None else "UNSECTIONED"
        pair = (sec_key, ln.folio)
        is_test = pair in test_keys

        toks = list(ln.tokens)
        classes = classify_tokens(toks)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]

        if is_test:
            test_lines_count += 1
        else:
            train_lines_count += 1

        for idx, tok in enumerate(toks):
            cls = classes[idx]
            ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            prev_cls = classes[idx - 1] if idx > 0 else "<BOS>"
            next_cls = classes[idx + 1] if idx + 1 < len(toks) else "<EOS>"
            end_bucket = endings[idx]
            stem = _extract_surface_stem(tok, end_bucket)

            c_ctx = (prev_cls, ctype)
            k5_ctx = (cls, ctype, prev_cls, next_cls, stem)
            k4_ctx = (cls, ctype, prev_cls, next_cls)

            if not is_test:
                class_vocab_set.add(cls)
                suffix_vocab_set.add(end_bucket)
                train_class_prior[cls] += 1
                train_suffix_prior[end_bucket] += 1
                class_cond_counts[c_ctx][cls] += 1
                k5_suffix_counts[k5_ctx][end_bucket] += 1
                k4_suffix_counts[k4_ctx][end_bucket] += 1
            else:
                test_class_targets.append(cls)
                test_class_contexts.append(c_ctx)
                test_suffix_targets.append(end_bucket)
                test_k5_contexts.append(k5_ctx)
                test_k4_contexts.append(k4_ctx)

    class_vocab = sorted(class_vocab_set) if class_vocab_set else ["CONTENT_OTHER"]
    suffix_vocab = sorted(suffix_vocab_set) if suffix_vocab_set else ["OTHER_ENDING"]

    maj_cls = train_class_prior.most_common(1)[0][0] if train_class_prior else class_vocab[0]
    maj_sfx = train_suffix_prior.most_common(1)[0][0] if train_suffix_prior else suffix_vocab[0]

    class_acc, class_ppl = _perplexity_from_counts(
        test_class_targets, class_cond_counts, test_class_contexts, class_vocab, alpha=alpha
    )
    suffix_acc, suffix_ppl, used_k5 = _evaluate_suffix_backoff(
        test_suffix_targets,
        test_k5_contexts,
        test_k4_contexts,
        k5_suffix_counts,
        k4_suffix_counts,
        suffix_vocab,
        min_k5_support=min_k5_support,
        alpha=alpha,
    )

    maj_class_acc = (
        sum(1 for y in test_class_targets if y == maj_cls) / len(test_class_targets)
        if test_class_targets
        else 0.0
    )
    maj_suffix_acc = (
        sum(1 for y in test_suffix_targets if y == maj_sfx) / len(test_suffix_targets)
        if test_suffix_targets
        else 0.0
    )

    return {
        "seed": seed,
        "test_fraction": test_fraction,
        "min_k5_support": min_k5_support,
        "train_folios": len(train_keys),
        "test_folios": len(test_keys),
        "train_lines": train_lines_count,
        "test_lines": test_lines_count,
        "heldout_tokens": len(test_class_targets),
        "next_class": {
            "accuracy": class_acc,
            "majority_baseline_accuracy": maj_class_acc,
            "perplexity": class_ppl,
        },
        "masked_suffix": {
            "accuracy": suffix_acc,
            "majority_baseline_accuracy": maj_suffix_acc,
            "perplexity": suffix_ppl,
            "k5_backoff_used": used_k5,
            "min_k5_support": min_k5_support,
        },
    }


def main(argv: Iterable[str] | None = None) -> None:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Evaluate v2 models on held-out folios.")
    parser.add_argument("--ivtff", type=Path, default=Path("data/ZL_ivtff_2b.txt"))
    parser.add_argument("--test-fraction", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-k5-support", type=int, default=3)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)

    lines = load_ivtff_lines(args.ivtff)
    res = evaluate_heldout_folios(
        lines,
        test_fraction=args.test_fraction,
        seed=args.seed,
        min_k5_support=args.min_k5_support,
    )
    nc = res["next_class"]
    ms = res["masked_suffix"]
    assert isinstance(nc, dict) and isinstance(ms, dict)
    print(
        f"Held-out folios: {res['test_folios']} test / {res['train_folios']} train "
        f"({res['heldout_tokens']} held-out tokens)"
    )
    print(
        f"  next_class    acc={nc['accuracy']:.3f} (maj={nc['majority_baseline_accuracy']:.3f}) | "
        f"ppl={nc['perplexity']:.2f}"
    )
    print(
        f"  masked_suffix acc={ms['accuracy']:.3f} (maj={ms['majority_baseline_accuracy']:.3f}) | "
        f"ppl={ms['perplexity']:.2f} (k5_used={ms['k5_backoff_used']}, min_k5={ms['min_k5_support']})"
    )
    if args.json_out is not None:
        args.json_out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
