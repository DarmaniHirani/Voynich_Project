"""v7 Zodiac & Astronomical (f67r-f73v) label-to-prose linker."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem, _token_chunk_types
from src.voynich_syntax_parser import classify_ivtff_placement
from src.voynich_v1_classifier import assign_v1_section


def _folio_num(folio: str) -> int | None:
    """Extract numeric folio index from strings such as 'f67r2' or 'f73v'."""
    match = re.match(r"^f?(\d+)", folio.strip().lower())
    return int(match.group(1)) if match else None


def _prose_target_band(folio: str, raw_section: str | None) -> str | None:
    """Map a prose line to Herbal, Biological, or Recipes if applicable."""
    assigned = assign_v1_section(folio)
    if assigned in ("HERBAL_F1R_F25V", "BIOLOGICAL_F75R_F84V", "RECIPES_F103R_F116V"):
        return assigned

    num = _folio_num(folio)
    if num is not None:
        if 1 <= num <= 25:
            return "HERBAL_F1R_F25V"
        if 75 <= num <= 84:
            return "BIOLOGICAL_F75R_F84V"
        if 103 <= num <= 116:
            return "RECIPES_F103R_F116V"

    if raw_section:
        upper = raw_section.upper()
        if "HERBAL" in upper:
            return "HERBAL_F1R_F25V"
        if "BIOLOGICAL" in upper:
            return "BIOLOGICAL_F75R_F84V"
        if "RECIPES" in upper:
            return "RECIPES_F103R_F116V"
    return None


def _is_prose_line(ln: Any) -> bool:
    """Return True for running prose lines (@P / +P / *P or PROSE placement)."""
    raw_place = (getattr(ln, "placement_raw", "") or "").upper()
    if raw_place.startswith("@P") or raw_place.startswith("+P") or raw_place.startswith("*P"):
        return True
    kind = (getattr(ln, "line_kind", "") or getattr(ln, "locus_type", "") or "").upper()
    if kind.startswith("P"):
        return True
    return classify_ivtff_placement(getattr(ln, "placement_raw", "")) == "PROSE"


def _is_astro_label_line(ln: Any) -> bool:
    """Return True for label/diagram lines within Astronomical/Zodiac folios f67r-f73v."""
    num = _folio_num(getattr(ln, "folio", ""))
    if num is None or not (67 <= num <= 73):
        return False
    raw_place = (getattr(ln, "placement_raw", "") or "").upper()
    if classify_ivtff_placement(raw_place) == "LABEL":
        return True
    return any(tag in raw_place for tag in ("@L", "@R", "L", "R"))


def link_zodiac_labels_to_prose(
    lines: Sequence[Any],
    min_stem_len: int = 2,
    top_n: int = 25,
) -> dict[str, Any]:
    """Isolate f67r-f73v label stems and trace their occurrences in running prose."""
    astro_label_endings: dict[str, Counter[str]] = defaultdict(Counter)
    astro_label_folios: dict[str, set[str]] = defaultdict(set)

    for ln in lines:
        if not ln.tokens or not _is_astro_label_line(ln):
            continue
        for tok in ln.tokens:
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            if len(stem) < min_stem_len:
                continue
            astro_label_endings[stem][end_b] += 1
            astro_label_folios[stem].add(ln.folio)

    prose_stats: dict[str, dict[str, Any]] = {
        stem: {
            "prose_count": 0,
            "sections": Counter(),
            "slots": Counter(),
            "endings": Counter(),
            "folios": set(),
        }
        for stem in astro_label_endings
    }

    for ln in lines:
        if not ln.tokens or not _is_prose_line(ln):
            continue
        sec_band = _prose_target_band(ln.folio, getattr(ln, "section", None))
        if sec_band is None:
            continue

        toks = list(ln.tokens)
        ctypes = _token_chunk_types(toks)
        endings = [surface_ending_bucket(t) for t in toks]

        for idx, tok in enumerate(toks):
            end_b = endings[idx]
            stem = _extract_surface_stem(tok, end_b)
            if stem not in prose_stats:
                continue
            raw_ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            slot = "CORE_RUN" if "CORE" in raw_ctype else "OTHER_RUN"

            entry = prose_stats[stem]
            entry["prose_count"] += 1
            entry["sections"][sec_band] += 1
            entry["slots"][slot] += 1
            entry["endings"][end_b] += 1
            entry["folios"].add(ln.folio)

    linked_stems = [
        stem for stem, info in prose_stats.items() if int(info["prose_count"]) > 0
    ]
    linked_stems.sort(key=lambda s: (-int(prose_stats[s]["prose_count"]), s))
    selected = linked_stems[:top_n] if top_n > 0 else linked_stems

    links: list[dict[str, Any]] = []
    for stem in selected:
        p_info = prose_stats[stem]
        links.append(
            {
                "stem": stem,
                "astro_label_count": sum(astro_label_endings[stem].values()),
                "astro_folios": sorted(astro_label_folios[stem]),
                "astro_label_endings": dict(astro_label_endings[stem].most_common()),
                "prose_count": int(p_info["prose_count"]),
                "prose_folios_count": len(p_info["folios"]),
                "prose_sections": dict(p_info["sections"].most_common()),
                "prose_slots": dict(p_info["slots"].most_common()),
                "prose_endings": dict(p_info["endings"].most_common()),
            }
        )

    return {
        "astro_label_stem_count": len(astro_label_endings),
        "linked_prose_stem_count": len(linked_stems),
        "links": links,
    }
