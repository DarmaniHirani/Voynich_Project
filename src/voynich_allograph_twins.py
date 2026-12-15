"""Cross-register scribal allograph twin discovery based on edit distance and context cosine."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import inspect
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem
from src.voynich_null_model import load_ivtff_lines
from src.voynich_v1_classifier import assign_v1_section, classify_tokens

REGISTER_A_SECTIONS = frozenset({"HERBAL_F1R_F25V", "PHARMACEUTICAL_F88R_F102V"})
REGISTER_A_NAME = "REG_A_HERBAL_PHARMA"
REGISTER_B_NAME = "REG_B_BIO_RECIPES"


def _resolve_section(line: Any) -> str | None:
    """Resolve v1 section key from a parsed corpus line safely across signatures."""
    folio = getattr(line, "folio", None)
    if not folio:
        return None
    sig = inspect.signature(assign_v1_section)
    params = list(sig.parameters.values())
    if len(params) >= 2:
        return assign_v1_section(str(folio), getattr(line, "section", None))
    return assign_v1_section(str(folio))


def cosine_similarity(c1: Counter[str], c2: Counter[str]) -> float:
    """Compute cosine similarity between two sparse feature counters."""
    if not c1 or not c2:
        return 0.0
    keys = set(c1) | set(c2)
    num = sum(float(c1[k]) * float(c2[k]) for k in keys)
    den_a = math.sqrt(sum(float(v) * float(v) for v in c1.values()))
    den_b = math.sqrt(sum(float(v) * float(v) for v in c2.values()))
    if den_a <= 0.0 or den_b <= 0.0:
        return 0.0
    return num / (den_a * den_b)


def is_edit_distance_one(a: str, b: str) -> bool:
    """Return True iff two distinct non-empty strings differ by exactly one edit (sub/ins/del)."""
    if a == b or not a or not b:
        return False
    len_a, len_b = len(a), len(b)
    if abs(len_a - len_b) > 1:
        return False
    if len_a == len_b:
        return sum(ch_a != ch_b for ch_a, ch_b in zip(a, b)) == 1
    if len_a > len_b:
        a, b = b, a
        len_a, len_b = len_b, len_a
    # len_a + 1 == len_b: check single deletion from b
    for idx in range(len_b):
        if b[:idx] + b[idx + 1 :] == a:
            return True
    return False


def find_allograph_twins(
    lines: Sequence[Any],
    *,
    min_stem_freq: int = 8,
    min_cosine: float = 0.88,
    max_results: int | None = None,
) -> list[dict[str, Any]]:
    """Find cross-register 1-edit stem pairs with context cosine >= ``min_cosine``."""
    reg_stem_ctx: dict[str, dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    reg_stem_freq: dict[str, Counter[str]] = defaultdict(Counter)

    for ln in lines:
        sec = _resolve_section(ln)
        tokens = getattr(ln, "tokens", None) or ()
        if not sec or not tokens:
            continue
        reg = REGISTER_A_NAME if sec in REGISTER_A_SECTIONS else REGISTER_B_NAME
        tok_list = [str(t) for t in tokens if t]
        if not tok_list:
            continue
        classes = classify_tokens(tok_list)
        for idx, (tok, cls) in enumerate(zip(tok_list, classes)):
            end_bucket = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_bucket)
            if len(stem) < 2:
                continue
            prev_cls = classes[idx - 1] if idx > 0 else "<START>"
            next_cls = classes[idx + 1] if idx + 1 < len(tok_list) else "<END>"
            reg_stem_freq[reg][stem] += 1
            reg_stem_ctx[reg][stem][f"L:{prev_cls}"] += 1
            reg_stem_ctx[reg][stem][f"R:{next_cls}"] += 1
            reg_stem_ctx[reg][stem][f"E:{end_bucket}"] += 1

    stems_a = sorted(s for s, cnt in reg_stem_freq[REGISTER_A_NAME].items() if cnt >= min_stem_freq)
    stems_b = sorted(s for s, cnt in reg_stem_freq[REGISTER_B_NAME].items() if cnt >= min_stem_freq)

    twins: list[dict[str, Any]] = []
    for sa in stems_a:
        for sb in stems_b:
            if not is_edit_distance_one(sa, sb):
                continue
            sim = cosine_similarity(
                reg_stem_ctx[REGISTER_A_NAME][sa],
                reg_stem_ctx[REGISTER_B_NAME][sb],
            )
            if sim >= min_cosine:
                twins.append(
                    {
                        "cosine": round(sim, 4),
                        "reg_a": REGISTER_A_NAME,
                        "reg_a_stem": sa,
                        "reg_a_count": int(reg_stem_freq[REGISTER_A_NAME][sa]),
                        "reg_b": REGISTER_B_NAME,
                        "reg_b_stem": sb,
                        "reg_b_count": int(reg_stem_freq[REGISTER_B_NAME][sb]),
                    }
                )

    twins.sort(
        key=lambda row: (
            -float(row["cosine"]),
            str(row["reg_a_stem"]),
            str(row["reg_b_stem"]),
        )
    )
    if max_results is not None and max_results >= 0:
        return twins[:max_results]
    return twins


def main(argv: Iterable[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Discover cross-register allograph twin stems (v9a).")
    parser.add_argument("--corpus", type=Path, default=Path("data/ZL_ivtff_2b.txt"))
    parser.add_argument("--min-stem-freq", type=int, default=8)
    parser.add_argument("--min-cosine", type=float, default=0.88)
    parser.add_argument("--top", type=int, default=12)
    args = parser.parse_args(list(argv) if argv is not None else None)

    lines = load_ivtff_lines(args.corpus)
    twins = find_allograph_twins(
        lines,
        min_stem_freq=args.min_stem_freq,
        min_cosine=args.min_cosine,
        max_results=args.top,
    )
    print(f"Found {len(twins)} cross-register allograph twins (min_freq={args.min_stem_freq}, min_cos={args.min_cosine}):")
    for row in twins:
        print(
            f"  cos={row['cosine']:.4f} | {row['reg_a_stem']:8s} (n={row['reg_a_count']:3d})"
            f" <--> {row['reg_b_stem']:8s} (n={row['reg_b_count']:3d})"
        )


if __name__ == "__main__":
    main()
