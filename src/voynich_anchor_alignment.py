"""Anchor alignment across f67r-f73v Zodiac sequence and Herbal @P0 cross-section links."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem, _token_chunk_types
from src.voynich_syntax_parser import classify_ivtff_placement
from src.voynich_v1_classifier import assign_v1_section, classify_tokens


def _folio_sort_key(folio: str) -> tuple[int, str]:
    """Natural sort key for folio labels such as f67r1, f67r2, f67v1."""
    clean = folio.strip().lower()
    match = re.match(r"^f?(\d+)([rv]\d*)$", clean)
    if match:
        return (int(match.group(1)), match.group(2))
    fallback = re.match(r"^f?(\d+)(.*)$", clean)
    return (int(fallback.group(1)), fallback.group(2)) if fallback else (999999, clean)


def _folio_num(folio: str) -> int | None:
    """Extract numeric folio index from strings like 'f19r' or 'f67r2'."""
    match = re.match(r"^f?(\d+)", folio.strip().lower())
    return int(match.group(1)) if match else None


def _target_section(folio: str, raw_section: str | None) -> str | None:
    """Resolve Herbal, Pharmaceutical, or Recipes band for a folio."""
    assigned = assign_v1_section(folio)
    if assigned in ("HERBAL_F1R_F25V", "PHARMACEUTICAL_F88R_F102V", "RECIPES_F103R_F116V"):
        return assigned
    num = _folio_num(folio)
    if num is not None:
        if 1 <= num <= 25:
            return "HERBAL_F1R_F25V"
        if 88 <= num <= 102:
            return "PHARMACEUTICAL_F88R_F102V"
        if 103 <= num <= 116:
            return "RECIPES_F103R_F116V"
    if raw_section:
        upper = raw_section.upper()
        if "HERBAL" in upper:
            return "HERBAL_F1R_F25V"
        if "PHARM" in upper:
            return "PHARMACEUTICAL_F88R_F102V"
        if "RECIPE" in upper:
            return "RECIPES_F103R_F116V"
    return None


def analyze_zodiac_sequence_continuity(
    lines: Sequence[Any],
    min_stem_len: int = 2,
) -> dict[str, Any]:
    """Analyze f67r-f73v folio ordering, within-folio repetition, and adjacent carry-over."""
    folio_line_counts: Counter[str] = Counter()
    folio_stem_counts: dict[str, Counter[str]] = defaultdict(Counter)
    folio_placements: dict[str, Counter[str]] = defaultdict(Counter)
    global_stem_counts: Counter[str] = Counter()
    global_stem_folios: dict[str, set[str]] = defaultdict(set)

    for ln in lines:
        if not ln.tokens:
            continue
        num, _ = _folio_sort_key(ln.folio)
        if not (67 <= num <= 73):
            continue
        folio_line_counts[ln.folio] += 1
        folio_placements[ln.folio][classify_ivtff_placement(ln.placement_raw)] += 1

        for tok in ln.tokens:
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            if len(stem) < min_stem_len:
                continue
            folio_stem_counts[ln.folio][stem] += 1
            global_stem_counts[stem] += 1
            global_stem_folios[stem].add(ln.folio)

    ordered_folios = sorted(folio_line_counts.keys(), key=_folio_sort_key)
    folio_summaries: list[dict[str, Any]] = []
    for fol in ordered_folios:
        cnts = folio_stem_counts[fol]
        tot_stems = sum(cnts.values())
        repeated_within = sum(c - 1 for c in cnts.values() if c > 1)
        folio_summaries.append(
            {
                "folio": fol,
                "lines": folio_line_counts[fol],
                "total_stems": tot_stems,
                "unique_stems": len(cnts),
                "repeat_rate": round(repeated_within / max(1, tot_stems), 4),
                "placements": dict(folio_placements[fol].most_common()),
            }
        )

    transitions: list[dict[str, Any]] = []
    for prev_f, curr_f in zip(ordered_folios, ordered_folios[1:]):
        s_prev = set(folio_stem_counts[prev_f].keys())
        s_curr = set(folio_stem_counts[curr_f].keys())
        shared = sorted(s_prev & s_curr)
        union = s_prev | s_curr
        jacc = len(shared) / len(union) if union else 0.0
        transitions.append(
            {
                "from_folio": prev_f,
                "to_folio": curr_f,
                "shared_count": len(shared),
                "jaccard": round(jacc, 4),
                "shared_stems": shared,
            }
        )

    repeated_stems = [
        {
            "stem": st,
            "count": cnt,
            "folio_count": len(global_stem_folios[st]),
            "folios": sorted(global_stem_folios[st]),
        }
        for st, cnt in global_stem_counts.most_common()
        if cnt >= 4
    ]

    return {
        "folio_count": len(ordered_folios),
        "folios": folio_summaries,
        "adjacent_transitions": transitions,
        "repeated_stems": repeated_stems,
    }


def link_herbal_p0_to_pharma_and_recipes(
    lines: Sequence[Any],
    min_stem_len: int = 3,
) -> dict[str, Any]:
    """Trace Herbal @P0 CONTENT_OTHER stems into Pharmaceutical (f88r-f102v) and Recipes (f103r-f116v)."""
    herbal_p0_folios: dict[str, set[str]] = defaultdict(set)
    herbal_p0_endings: dict[str, Counter[str]] = defaultdict(Counter)

    for ln in lines:
        if not ln.tokens or not getattr(ln, "is_p0", False):
            continue
        if _target_section(ln.folio, getattr(ln, "section", None)) != "HERBAL_F1R_F25V":
            continue
        tok0 = ln.tokens[0]
        if classify_tokens([tok0])[0] != "CONTENT_OTHER":
            continue
        end_b = surface_ending_bucket(tok0)
        stem = _extract_surface_stem(tok0, end_b)
        if len(stem) < min_stem_len:
            continue
        herbal_p0_folios[stem].add(ln.folio)
        herbal_p0_endings[stem][end_b] += 1

    target_hits: dict[str, dict[str, Any]] = {
        stem: {
            "total": 0,
            "sections": Counter(),
            "slots": Counter(),
            "endings": Counter(),
            "folios": set(),
        }
        for stem in herbal_p0_folios
    }

    for ln in lines:
        if not ln.tokens:
            continue
        sec = _target_section(ln.folio, getattr(ln, "section", None))
        if sec not in ("PHARMACEUTICAL_F88R_F102V", "RECIPES_F103R_F116V"):
            continue
        toks = list(ln.tokens)
        ctypes = _token_chunk_types(toks)
        for idx, tok in enumerate(toks):
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            if stem not in target_hits:
                continue
            raw_ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            slot = "CORE_RUN" if "CORE" in raw_ctype else "OTHER_RUN"
            rec = target_hits[stem]
            rec["total"] = int(rec["total"]) + 1
            rec["sections"][sec] += 1
            rec["slots"][slot] += 1
            rec["endings"][end_b] += 1
            rec["folios"].add(ln.folio)

    linked_rows: list[dict[str, Any]] = []
    for stem in sorted(
        herbal_p0_folios.keys(),
        key=lambda s: (-int(target_hits[s]["total"]), s),
    ):
        rec = target_hits[stem]
        linked_rows.append(
            {
                "stem": stem,
                "herbal_p0_folios": sorted(herbal_p0_folios[stem]),
                "herbal_p0_endings": dict(herbal_p0_endings[stem].most_common()),
                "target_count": int(rec["total"]),
                "target_folios": sorted(rec["folios"]),
                "target_sections": dict(rec["sections"].most_common()),
                "target_slots": dict(rec["slots"].most_common()),
                "target_endings": dict(rec["endings"].most_common()),
            }
        )

    reappearing = [row for row in linked_rows if row["target_count"] > 0]
    unlinked = [row["stem"] for row in linked_rows if row["target_count"] == 0]

    return {
        "herbal_p0_stem_count": len(herbal_p0_folios),
        "reappearing_stem_count": len(reappearing),
        "unlinked_stems": unlinked,
        "links": linked_rows,
    }
