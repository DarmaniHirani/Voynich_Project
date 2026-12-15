"""v6 folio-specific entity and illustration-anchor extractor."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem
from src.voynich_syntax_parser import classify_ivtff_placement
from src.voynich_v1_classifier import assign_v1_section, classify_tokens


def _folio_index(folio: str) -> int | None:
    """Extract numeric folio index from strings like 'f88r' or 'f102r1'."""
    match = re.match(r"^f?(\d+)", folio.strip().lower())
    return int(match.group(1)) if match else None


def _resolve_section(folio: str, raw_section: str | None) -> str:
    """Resolve v1 section name with folio-band fallback for f67r-f73v and f88r-f102v."""
    assigned = assign_v1_section(folio)
    if assigned:
        return assigned
    if raw_section:
        return raw_section
    idx = _folio_index(folio)
    if idx is not None:
        if 67 <= idx <= 73:
            return "ASTRONOMICAL_F67R_F73V"
        if 88 <= idx <= 102:
            return "PHARMACEUTICAL_F88R_F102V"
    return "UNSECTIONED"


def extract_folio_anchors(
    lines: Sequence[Any],
    min_stem_len: int = 3,
    max_df: int | None = 3,
    require_anchor_or_min_count: int = 0,
    top_per_folio: int = 3,
) -> dict[str, Any]:
    """Score CONTENT_OTHER stems by folio TF-IDF specificity and LABEL / P0_SLOT0 anchors."""
    folio_stem_counts: dict[str, Counter[str]] = defaultdict(Counter)
    stem_folio_sets: dict[str, set[str]] = defaultdict(set)
    stem_anchor_hits: dict[str, Counter[str]] = defaultdict(Counter)
    folio_sections: dict[str, str] = {}

    for ln in lines:
        if not ln.tokens:
            continue
        sec = _resolve_section(ln.folio, getattr(ln, "section", None))
        folio_sections[ln.folio] = sec
        toks = list(ln.tokens)
        classes = classify_tokens(toks)
        place = classify_ivtff_placement(ln.placement_raw)

        for idx, (tok, cls) in enumerate(zip(toks, classes)):
            if cls != "CONTENT_OTHER":
                continue
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            if len(stem) < min_stem_len:
                continue
            folio_stem_counts[ln.folio][stem] += 1
            stem_folio_sets[stem].add(ln.folio)
            if place == "LABEL":
                stem_anchor_hits[stem]["LABEL"] += 1
            if getattr(ln, "is_p0", False) and idx == 0:
                stem_anchor_hits[stem]["P0_SLOT0"] += 1

    n_folios = len(folio_stem_counts)
    by_section: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(dict)

    for folio in sorted(folio_sections):
        sec = folio_sections[folio]
        tot_f = sum(folio_stem_counts[folio].values())
        scored: list[tuple[float, dict[str, Any]]] = []

        for stem, cnt in folio_stem_counts[folio].items():
            df = len(stem_folio_sets[stem])
            if max_df is not None and df > max_df:
                continue
            anc = dict(stem_anchor_hits[stem])
            if require_anchor_or_min_count > 0 and cnt < require_anchor_or_min_count and not anc:
                continue
            tf = cnt / max(1, tot_f)
            idf = math.log((n_folios + 1) / (df + 1)) + 1.0
            boost = 1.0 + 0.5 * anc.get("LABEL", 0) + 0.5 * anc.get("P0_SLOT0", 0)
            score = tf * idf * boost
            scored.append(
                (
                    score,
                    {
                        "stem": stem,
                        "score": round(score, 6),
                        "count": cnt,
                        "df": df,
                        "anchors": anc,
                    },
                )
            )

        scored.sort(key=lambda item: (-item[0], item[1]["stem"]))
        if scored:
            by_section[sec][folio] = [
                entry for _, entry in (scored[:top_per_folio] if top_per_folio > 0 else scored)
            ]

    return {
        "n_folios": n_folios,
        "unique_stems": len(stem_folio_sets),
        "max_df": max_df,
        "by_section": {sec: folios for sec, folios in sorted(by_section.items())},
    }
