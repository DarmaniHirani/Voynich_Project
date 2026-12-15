"""v5 multi-ending paradigm contingency matrix across syntactic slots."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem, _token_chunk_types


def _normalize_slot(raw_ctype: str) -> str:
    """Map chunk type string to coarse CORE_RUN vs. OTHER_RUN slot."""
    return "CORE_RUN" if "CORE" in raw_ctype else "OTHER_RUN"


def build_paradigm_matrix(
    lines: Sequence[Any],
    min_occurrences: int = 5,
    min_distinct_endings: int = 3,
    top_n: int = 25,
    require_both_slots: bool = False,
) -> dict[str, Any]:
    """Extract multi-ending stem contingency tables across CORE_RUN and OTHER_RUN."""
    stem_total: Counter[str] = Counter()
    stem_endings: dict[str, Counter[str]] = defaultdict(Counter)
    stem_slot_endings: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    all_endings: set[str] = set()

    for ln in lines:
        if not ln.tokens:
            continue
        toks = list(ln.tokens)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]

        for idx, tok in enumerate(toks):
            end_b = endings[idx]
            stem = _extract_surface_stem(tok, end_b)
            if not stem:
                continue
            raw_ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            slot = _normalize_slot(raw_ctype)

            stem_total[stem] += 1
            stem_endings[stem][end_b] += 1
            stem_slot_endings[(stem, slot)][end_b] += 1
            all_endings.add(end_b)

    qualified_stems: list[str] = []
    for stem, count in stem_total.most_common():
        if count < min_occurrences or len(stem_endings[stem]) < min_distinct_endings:
            continue
        other_n = sum(stem_slot_endings[(stem, "OTHER_RUN")].values())
        core_n = sum(stem_slot_endings[(stem, "CORE_RUN")].values())
        if require_both_slots and (other_n == 0 or core_n == 0):
            continue
        qualified_stems.append(stem)

    selected = qualified_stems[:top_n] if top_n > 0 else qualified_stems
    ending_cols = sorted(all_endings)

    matrix: dict[str, dict[str, Any]] = {}
    for stem in selected:
        other_cnt = stem_slot_endings[(stem, "OTHER_RUN")]
        core_cnt = stem_slot_endings[(stem, "CORE_RUN")]
        matrix[stem] = {
            "total": stem_total[stem],
            "distinct_endings": len(stem_endings[stem]),
            "endings": dict(stem_endings[stem].most_common()),
            "OTHER_RUN": dict(other_cnt.most_common()),
            "CORE_RUN": dict(core_cnt.most_common()),
            "slot_shifts": {
                bucket: {
                    "OTHER_RUN": other_cnt.get(bucket, 0),
                    "CORE_RUN": core_cnt.get(bucket, 0),
                }
                for bucket in ending_cols
                if (other_cnt.get(bucket, 0) > 0 or core_cnt.get(bucket, 0) > 0)
            },
        }

    return {
        "ending_buckets": ending_cols,
        "qualified_stem_count": len(qualified_stems),
        "selected_stems": selected,
        "matrix": matrix,
    }
