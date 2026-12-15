"""Character and subword n-gram baselines evaluated on the held-out folio split."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import evaluate_heldout_folios, split_folios_stratified
from src.voynich_null_model import load_ivtff_lines


def _iter_token_records(lines: Sequence[Any]) -> list[tuple[str, str, str]]:
    """Return ``(section_key, folio, token)`` tuples from parsed corpus lines."""
    records: list[tuple[str, str, str]] = []
    for ln in lines:
        folio = getattr(ln, "folio", None)
        tokens = getattr(ln, "tokens", None) or ()
        if not folio or not tokens:
            continue
        sec_raw = getattr(ln, "section", None)
        sec_key = sec_raw if sec_raw is not None else "UNSECTIONED"
        fol_str = str(folio)
        for tok in tokens:
            if tok:
                records.append((str(sec_key), fol_str, str(tok)))
    return records


def _extract_stem_subwords(token: str, min_len: int = 2, max_len: int = 4) -> list[str]:
    """Extract deterministic subwords from the pre-ending stem without suffix peeking."""
    cleaned = token.strip()
    if not cleaned:
        return []
    stem = cleaned[:-2] if len(cleaned) > 4 else (cleaned[:-1] if len(cleaned) > 2 else cleaned)
    if not stem:
        stem = cleaned[:1]
    out: list[str] = []
    n = len(stem)
    for size in range(min_len, max_len + 1):
        if size > n:
            break
        for i in range(n - size + 1):
            out.append(stem[i : i + size])
    return out or [stem]


def _smoothed_dist_and_pred(
    counts: Counter[str] | None,
    global_counts: Counter[str],
    labels: Sequence[str],
    alpha: float = 1.0,
) -> tuple[str, dict[str, float]]:
    """Return top predicted label and Laplace-smoothed probability map over labels."""
    active = counts if (counts and sum(counts.values()) > 0) else global_counts
    total = sum(active.values())
    denom = total + alpha * max(1, len(labels))
    probs = {lbl: (active[lbl] + alpha) / denom for lbl in labels}
    best_label = min(labels, key=lambda lbl: (-probs[lbl], lbl)) if labels else ""
    return best_label, probs


def evaluate_ngram_baselines(
    lines: Sequence[Any],
    *,
    test_fraction: float = 0.2,
    seed: int = 42,
    alpha: float = 1.0,
) -> dict[str, Any]:
    """Evaluate character and stem-subword suffix-bucket predictors on held-out folios."""
    records = _iter_token_records(lines)
    train_keys, test_keys = split_folios_stratified(lines, test_fraction=test_fraction, seed=seed)
    train_set = set(train_keys)
    test_set = set(test_keys)

    train_tokens = [tok for sec, fol, tok in records if (sec, fol) in train_set]
    test_tokens = [tok for sec, fol, tok in records if (sec, fol) in test_set]

    target_fn = surface_ending_bucket
    labels = sorted({target_fn(tok) for tok in train_tokens + test_tokens})

    char_ctx_counts: dict[str, Counter[str]] = defaultdict(Counter)
    subword_ctx_counts: dict[str, Counter[str]] = defaultdict(Counter)
    global_label_counts: Counter[str] = Counter()

    for tok in train_tokens:
        lbl = target_fn(tok)
        global_label_counts[lbl] += 1
        char_ctx = tok[-3:-2] if len(tok) >= 3 else tok[:1]
        char_ctx_counts[char_ctx][lbl] += 1
        for sw in _extract_stem_subwords(tok):
            subword_ctx_counts[sw][lbl] += 1

    def _score_model(mode: str) -> dict[str, float | int | str]:
        correct = 0
        total = 0
        nll = 0.0
        for tok in test_tokens:
            lbl = target_fn(tok)
            if mode == "char":
                ctx = tok[-3:-2] if len(tok) >= 3 else tok[:1]
                pred, probs = _smoothed_dist_and_pred(char_ctx_counts.get(ctx), global_label_counts, labels, alpha=alpha)
                true_prob = probs.get(lbl, 1.0 / max(1, len(labels)))
            else:
                subs = _extract_stem_subwords(tok)
                agg_probs: Counter[str] = Counter()
                for sw in subs:
                    _, sw_probs = _smoothed_dist_and_pred(
                        subword_ctx_counts.get(sw), global_label_counts, labels, alpha=alpha
                    )
                    for k, v in sw_probs.items():
                        agg_probs[k] += v
                n_subs = max(1, len(subs))
                avg_probs = {k: v / n_subs for k, v in agg_probs.items()}
                pred = min(labels, key=lambda k: (-avg_probs.get(k, 0.0), k)) if labels else ""
                true_prob = avg_probs.get(lbl, 1.0 / max(1, len(labels)))
            if pred == lbl:
                correct += 1
            total += 1
            nll -= math.log(max(true_prob, 1e-12))
        acc = (correct / total) if total else 0.0
        ppl = math.exp(nll / total) if total else 1.0
        return {
            "target": "surface_ending_bucket",
            "test_tokens": total,
            "accuracy": round(acc, 4),
            "perplexity": round(ppl, 4),
        }

    heldout_ref = evaluate_heldout_folios(lines, test_fraction=test_fraction, seed=seed, alpha=alpha)
    return {
        "seed": seed,
        "train_folios": len(train_set),
        "test_folios": len(test_set),
        "char_ngram_baseline": _score_model("char"),
        "subword_ngram_baseline": _score_model("subword"),
        "heldout_reference": heldout_ref,
    }


def main(argv: Iterable[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run v8 n-gram baselines on held-out Voynich folios.")
    parser.add_argument("--corpus", type=Path, default=Path("data/ZL_ivtff_2b.txt"))
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--alpha", type=float, default=1.0)
    args = parser.parse_args(list(argv) if argv is not None else None)

    lines = load_ivtff_lines(args.corpus)
    summary = evaluate_ngram_baselines(lines, test_fraction=args.test_fraction, seed=args.seed, alpha=args.alpha)
    print("train_folios:", summary["train_folios"], "test_folios:", summary["test_folios"])
    print("char_ngram_baseline:", summary["char_ngram_baseline"])
    print("subword_ngram_baseline:", summary["subword_ngram_baseline"])
    print(
        "heldout_reference_keys:",
        list(summary["heldout_reference"].keys()) if isinstance(summary["heldout_reference"], dict) else type(summary["heldout_reference"]),
    )


if __name__ == "__main__":
    main()
