"""Distributional context slot profiling for CONTENT_OTHER tokens (v2)."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Sequence

from src.voynich_null_model import ParsedCorpusLine, load_ivtff_lines
from src.voynich_syntax_parser import chunk_tokens
from src.voynich_v1_classifier import classify_tokens

TRACKED_ENDINGS: tuple[str, ...] = (
    "edy",
    "aiin",
    "iin",
    "ol",
    "or",
    "al",
    "ar",
    "dy",
    "y",
)


def surface_ending_bucket(token: str) -> str:
    """Return longest matching surface ending tag without merging spelling variants."""
    for sfx in TRACKED_ENDINGS:
        if token.endswith(sfx):
            return f"-{sfx}"
    return "OTHER_ENDING"


def _token_chunk_neighbors(tokens: Sequence[str]) -> list[tuple[str, str, int]]:
    """Map each token index in a line to (prev_chunk_type, next_chunk_type, chunk_length)."""
    chunks = chunk_tokens(list(tokens), mark_slot0=False)
    n_chunks = len(chunks)
    out: list[tuple[str, str, int]] = []
    for c_idx, ch in enumerate(chunks):
        prev_type = chunks[c_idx - 1].chunk_type if c_idx > 0 else "<START>"
        next_type = chunks[c_idx + 1].chunk_type if c_idx + 1 < n_chunks else "<END>"
        for _ in ch.tokens:
            out.append((prev_type, next_type, ch.length))
    return out


def assign_structural_slot(profile: dict[str, object]) -> str:
    """Assign a purely structural distributional slot label from context shares."""
    count = int(profile["count"])
    label_share = float(profile["label_share"])
    p0_share = float(profile["p0_share"])
    post_linker_share = float(profile["post_linker_share"])
    long_other_share = float(profile["long_other_run_share"])

    if count >= 3 and label_share >= 0.60:
        return "LABEL_DOMINANT"
    if p0_share >= 0.50:
        return "P0_INITIAL"
    if post_linker_share >= 0.45:
        return "POST_LINKER_PROSE"
    if long_other_share >= 0.45:
        return "LONG_OTHER_RUN_PROSE"
    return "GENERAL_CONTENT_OTHER"


def cluster_content_other(lines: Sequence[ParsedCorpusLine]) -> dict[str, object]:
    """Build distributional context profiles and structural slot groups for CONTENT_OTHER."""
    token_totals: Counter[str] = Counter()
    left_chunks: dict[str, Counter[str]] = defaultdict(Counter)
    right_chunks: dict[str, Counter[str]] = defaultdict(Counter)
    placements: dict[str, Counter[str]] = defaultdict(Counter)
    p0_counts: Counter[str] = Counter()
    endings: dict[str, Counter[str]] = defaultdict(Counter)
    post_linker_hits: Counter[str] = Counter()
    long_other_hits: Counter[str] = Counter()

    for ln in lines:
        if not ln.tokens:
            continue
        classes = classify_tokens(list(ln.tokens))
        neighbors = _token_chunk_neighbors(ln.tokens)
        chunks = chunk_tokens(list(ln.tokens), mark_slot0=False)

        # Track whether token sits inside an OTHER_RUN of length >= 3.
        in_long_other: list[bool] = []
        for ch in chunks:
            is_long_other = ch.chunk_type == "OTHER_RUN" and ch.length >= 3
            in_long_other.extend([is_long_other] * len(ch.tokens))

        for idx, (tok, cls) in enumerate(zip(ln.tokens, classes)):
            if cls != "CONTENT_OTHER":
                continue
            prev_c, next_c, _ = neighbors[idx]
            token_totals[tok] += 1
            left_chunks[tok][prev_c] += 1
            right_chunks[tok][next_c] += 1
            placements[tok][ln.placement_kind] += 1
            if ln.is_p0:
                p0_counts[tok] += 1
            endings[tok][surface_ending_bucket(tok)] += 1

            is_post_linker = (prev_c == "LINKER_RUN") or (
                idx > 0 and classify_tokens([ln.tokens[idx - 1]])[0] == "DA_FAMILY"
            )
            if is_post_linker:
                post_linker_hits[tok] += 1
            if idx < len(in_long_other) and in_long_other[idx]:
                long_other_hits[tok] += 1

    slot_members: dict[str, list[dict[str, object]]] = defaultdict(list)
    for tok, cnt in sorted(token_totals.items(), key=lambda item: (-item[1], item[0])):
        label_cnt = placements[tok]["LABEL"]
        p0_cnt = p0_counts[tok]
        prof: dict[str, object] = {
            "token": tok,
            "count": cnt,
            "label_share": label_cnt / cnt,
            "p0_share": p0_cnt / cnt,
            "post_linker_share": post_linker_hits[tok] / cnt,
            "long_other_run_share": long_other_hits[tok] / cnt,
            "top_left_chunk": left_chunks[tok].most_common(1)[0][0],
            "top_right_chunk": right_chunks[tok].most_common(1)[0][0],
            "top_placement": placements[tok].most_common(1)[0][0],
            "top_ending": endings[tok].most_common(1)[0][0],
        }
        slot = assign_structural_slot(prof)
        prof["slot"] = slot
        slot_members[slot].append(prof)

    slots_summary: dict[str, dict[str, object]] = {}
    for slot_name in (
        "LABEL_DOMINANT",
        "P0_INITIAL",
        "POST_LINKER_PROSE",
        "LONG_OTHER_RUN_PROSE",
        "GENERAL_CONTENT_OTHER",
    ):
        members = slot_members.get(slot_name, [])
        slots_summary[slot_name] = {
            "distinct_types": len(members),
            "total_occurrences": sum(int(m["count"]) for m in members),
            "top_tokens": [
                {"token": m["token"], "count": m["count"], "top_ending": m["top_ending"]}
                for m in members[:10]
            ],
        }

    return {
        "distinct_content_other_types": len(token_totals),
        "total_content_other_tokens": sum(token_totals.values()),
        "slots": slots_summary,
    }


def main(argv: Iterable[str] | None = None) -> None:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Cluster CONTENT_OTHER tokens by syntactic slot.")
    parser.add_argument("--ivtff", type=Path, default=Path("data/ZL_ivtff_2b.txt"))
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)

    lines = load_ivtff_lines(args.ivtff)
    result = cluster_content_other(lines)
    print(
        f"CONTENT_OTHER distributional slots: "
        f"{result['total_content_other_tokens']} tokens across "
        f"{result['distinct_content_other_types']} distinct types"
    )
    slots = result["slots"]
    assert isinstance(slots, dict)
    for slot_name, info in slots.items():
        sample = ", ".join(f"{item['token']}({item['count']})" for item in info["top_tokens"][:5])
        print(
            f"  {slot_name:22s}: types={info['distinct_types']:4d} | "
            f"tokens={info['total_occurrences']:5d} | top=[{sample}]"
        )
    if args.json_out is not None:
        args.json_out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
