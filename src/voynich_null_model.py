"""Within-line permutation null model for v2 structural verification."""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from src.voynich_syntax_parser import (
    DEFAULT_HARMONY_PREFIXES,
    chunk_tokens,
    classify_ivtff_placement,
    summarize_chunk_grammar,
)
from src.voynich_v1_classifier import (
    classify_tokens as classify_token_v1,
    assign_v1_section,
    tokenize_clean_words,
)

LOCUS_RE = re.compile(r"^\s*<([^.>]+)\.[^,>]*([,][^>]*)?>\s*(.+)$")


@dataclass(frozen=True)
class ParsedCorpusLine:
    folio: str
    section: str | None
    placement_raw: str
    placement_kind: str
    is_p0: bool
    tokens: tuple[str, ...]


def load_ivtff_lines(ivtff_path: Path) -> list[ParsedCorpusLine]:
    """Parse non-empty non-comment IVTFF lines with section, placement, and @P0 flags."""
    out: list[ParsedCorpusLine] = []
    for raw_line in ivtff_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw_line or raw_line.startswith("#"):
            continue
        m = LOCUS_RE.match(raw_line)
        if not m:
            continue
        folio = m.group(1)
        placement_raw = m.group(2) or ""
        body = m.group(3)
        toks = tokenize_clean_words(body, min_len=2)
        if not toks:
            continue
        out.append(
            ParsedCorpusLine(
                folio=folio,
                section=assign_v1_section(folio),
                placement_raw=placement_raw,
                placement_kind=classify_ivtff_placement(placement_raw),
                is_p0="@P0" in placement_raw,
                tokens=tuple(toks),
            )
        )
    return out


def _core_prose_prefix_harmony_rate(
    lines: Sequence[ParsedCorpusLine],
    prefixes: Sequence[str] = DEFAULT_HARMONY_PREFIXES,
) -> float:
    """Compute adjacent tracked-prefix harmony rate across CORE_RUN (len>=3) in core PROSE."""
    adj_pairs = 0
    same_pfx_adj = 0
    for ln in lines:
        if ln.section is None or ln.placement_kind != "PROSE":
            continue
        for ch in chunk_tokens(ln.tokens, mark_slot0=False):
            if ch.chunk_type != "CORE_RUN" or ch.length < 3:
                continue
            words = list(ch.tokens)
            for a, b in zip(words, words[1:]):
                adj_pairs += 1
                pa = next((p for p in prefixes if a.startswith(p)), None)
                pb = next((p for p in prefixes if b.startswith(p)), None)
                if pa is not None and pa == pb:
                    same_pfx_adj += 1
    return (same_pfx_adj / adj_pairs) if adj_pairs else 0.0


def extract_structural_metrics(lines: Sequence[ParsedCorpusLine]) -> dict[str, float]:
    """Compute core v2 structural metrics over a sequence of parsed IVTFF lines."""
    chunk_seqs = [chunk_tokens(ln.tokens, mark_slot0=False) for ln in lines]
    grammar = summarize_chunk_grammar(chunk_seqs)
    oscillation_rate = float(grammar["core_other_alternation_rate"])

    p0_tokens = 0
    p0_gallows = 0
    da_total = 0
    da_line_end = 0

    for ln in lines:
        toks = ln.tokens
        n_toks = len(toks)
        classes = classify_token_v1(list(toks))
        for idx, cls in enumerate(classes):
            if ln.is_p0:
                p0_tokens += 1
                if cls == "GALLOWS_CLUSTER":
                    p0_gallows += 1
            if cls == "DA_FAMILY":
                da_total += 1
                if idx == n_toks - 1:
                    da_line_end += 1

    p0_gallows_rate = (p0_gallows / p0_tokens) if p0_tokens else 0.0
    da_line_end_rate = (da_line_end / da_total) if da_total else 0.0
    core_prefix_harmony_rate = _core_prose_prefix_harmony_rate(lines)

    return {
        "oscillation_rate": oscillation_rate,
        "p0_gallows_rate": p0_gallows_rate,
        "da_line_end_rate": da_line_end_rate,
        "core_prefix_harmony_rate": core_prefix_harmony_rate,
    }


def run_within_line_permutation_null(
    lines: Sequence[ParsedCorpusLine],
    n_permutations: int = 1000,
    seed: int = 42,
) -> dict[str, object]:
    """Shuffle token order within each line n_permutations times to estimate null z & p."""
    if n_permutations < 1:
        raise ValueError("n_permutations must be >= 1")

    observed = extract_structural_metrics(lines)
    metric_names = tuple(observed.keys())
    samples: dict[str, list[float]] = {k: [] for k in metric_names}

    rng = random.Random(seed)
    for _ in range(n_permutations):
        perm_lines: list[ParsedCorpusLine] = []
        for ln in lines:
            shuffled = list(ln.tokens)
            rng.shuffle(shuffled)
            perm_lines.append(
                ParsedCorpusLine(
                    folio=ln.folio,
                    section=ln.section,
                    placement_raw=ln.placement_raw,
                    placement_kind=ln.placement_kind,
                    is_p0=ln.is_p0,
                    tokens=tuple(shuffled),
                )
            )
        perm_metrics = extract_structural_metrics(perm_lines)
        for k in metric_names:
            samples[k].append(perm_metrics[k])

    metrics_summary: dict[str, dict[str, float]] = {}
    for k in metric_names:
        obs = observed[k]
        vals = samples[k]
        mean = sum(vals) / len(vals)
        variance = sum((v - mean) ** 2 for v in vals) / len(vals)
        sd = math.sqrt(variance)

        if sd > 0.0:
            z_score = (obs - mean) / sd
        else:
            z_score = 0.0 if math.isclose(obs, mean) else math.copysign(math.inf, obs - mean)

        # Two-sided empirical permutation p-value with +1 smoothing.
        if obs >= mean:
            extreme = sum(1 for v in vals if v >= obs)
        else:
            extreme = sum(1 for v in vals if v <= obs)
        p_empirical = min(1.0, (2.0 * (extreme + 1)) / (len(vals) + 1))

        metrics_summary[k] = {
            "observed": obs,
            "null_mean": mean,
            "null_sd": sd,
            "z_score": z_score,
            "p_empirical": p_empirical,
        }

    return {
        "n_permutations": n_permutations,
        "seed": seed,
        "lines_evaluated": len(lines),
        "metrics": metrics_summary,
    }


def main(argv: Iterable[str] | None = None) -> None:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Run v2 within-line permutation null model.")
    parser.add_argument(
        "--ivtff",
        type=Path,
        default=Path("data/ZL_ivtff_2b.txt"),
        help="Path to IVTFF corpus file.",
    )
    parser.add_argument("--n-permutations", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)

    lines = load_ivtff_lines(args.ivtff)
    result = run_within_line_permutation_null(
        lines,
        n_permutations=args.n_permutations,
        seed=args.seed,
    )
    metrics = result["metrics"]
    assert isinstance(metrics, dict)
    print(f"Null model (N={result['n_permutations']}, seed={result['seed']}, lines={result['lines_evaluated']}):")
    for name, stats in metrics.items():
        print(
            f"  {name:24s} obs={stats['observed']:.4f} | "
            f"null={stats['null_mean']:.4f} +/- {stats['null_sd']:.4f} | "
            f"z={stats['z_score']:+.2f} | p={stats['p_empirical']:.4g}"
        )
    if args.json_out is not None:
        args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
