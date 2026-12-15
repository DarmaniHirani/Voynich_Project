"""v7 cross-section co-occurrence analysis for linked Herbal @P0 stems."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from typing import Any

from src.voynich_anchor_alignment import (
    _folio_num,
    _target_section,
    link_herbal_p0_to_pharma_and_recipes,
)
from src.voynich_v1_classifier import classify_tokens, tokenize_clean_words


def _is_reappearing_entry(info: dict[str, Any]) -> bool:
    for bool_key in ("reappears", "reappearing", "is_linked", "linked"):
        val = info.get(bool_key)
        if isinstance(val, bool):
            return val
    for seq_key in ("target_sections", "sections", "found_in", "matched_sections"):
        val = info.get(seq_key)
        if isinstance(val, (list, tuple, set)) and len(val) > 0:
            return True
    for cnt_key in ("pharma_count", "recipe_count", "target_count", "reappearance_count"):
        val = info.get(cnt_key)
        if isinstance(val, (int, float)) and val > 0:
            return True
    return False


def _extract_linked_stems(link_payload: dict[str, Any]) -> list[str]:
    links = link_payload.get("links")
    unlinked = {str(s) for s in (link_payload.get("unlinked_stems") or [])}
    stems: list[str] = []
    if isinstance(links, dict):
        for stem, info in links.items():
            s = str(stem)
            if s in unlinked:
                continue
            if isinstance(info, dict) and _is_reappearing_entry(info):
                stems.append(s)
    elif isinstance(links, list):
        for item in links:
            if isinstance(item, dict):
                stem = item.get("stem")
                if not stem:
                    continue
                s = str(stem)
                if s in unlinked:
                    continue
                if _is_reappearing_entry(item):
                    stems.append(s)
    return sorted(set(stems))


def _line_folio(ln: Any) -> str:
    for attr in ("folio", "page", "fol"):
        val = getattr(ln, attr, None)
        if val:
            return str(val).strip()
    if isinstance(ln, dict):
        for key in ("folio", "page", "fol"):
            if ln.get(key):
                return str(ln[key]).strip()
    return ""


def _line_raw_section(ln: Any) -> str | None:
    for attr in ("section", "sec", "cur_section"):
        val = getattr(ln, attr, None)
        if val:
            return str(val).strip()
    if isinstance(ln, dict):
        for key in ("section", "sec", "cur_section"):
            if ln.get(key):
                return str(ln[key]).strip()
    return None


def _line_tokens(ln: Any) -> list[str]:
    for attr in ("tokens", "clean_tokens", "words"):
        val = getattr(ln, attr, None)
        if isinstance(val, (list, tuple)) and val:
            return [str(t) for t in val]
    for attr in ("text", "body", "content", "raw_text", "transcript"):
        val = getattr(ln, attr, None)
        if isinstance(val, str) and val.strip():
            return tokenize_clean_words(val)
    if isinstance(ln, dict):
        for key in ("tokens", "clean_tokens", "words"):
            val = ln.get(key)
            if isinstance(val, (list, tuple)) and val:
                return [str(t) for t in val]
        for key in ("text", "body", "content", "raw_text", "transcript"):
            val = ln.get(key)
            if isinstance(val, str) and val.strip():
                return tokenize_clean_words(val)
    return []


def _token_stems(tokens: list[str]) -> list[str]:
    classified = classify_tokens(tokens)
    out: list[str] = []
    for item in classified:
        if isinstance(item, dict) and item.get("stem"):
            out.append(str(item["stem"]))
        elif hasattr(item, "stem") and getattr(item, "stem"):
            out.append(str(getattr(item, "stem")))
        elif isinstance(item, (list, tuple)) and len(item) >= 2 and item[1]:
            out.append(str(item[1]))
    if out:
        return out
    return list(tokens)


def build_pharma_recipe_cooccurrence(
    lines: list[Any],
    scope: str = "folio",
) -> dict[str, Any]:
    """Map co-occurrences of linked Herbal @P0 stems in Pharma (f88r-f102v) and Recipes (f103r-f116v).

    `scope` supports `"folio"` (default) or `"line"` grouping; both keep surface
    variants unmerged and apply zero forced glosses.
    """
    if scope not in {"folio", "line"}:
        raise ValueError(f"Unsupported co-occurrence scope: {scope!r}")

    link_summary = link_herbal_p0_to_pharma_and_recipes(lines)
    linked_stems = set(_extract_linked_stems(link_summary))

    target_sections = {"PHARMACEUTICAL_F88R_F102V", "RECIPES_F103R_F116V"}
    unit_stems: dict[tuple[str, str], set[str]] = defaultdict(set)
    stem_unit_hits: dict[str, dict[str, set[str]]] = {
        stem: {"PHARMACEUTICAL_F88R_F102V": set(), "RECIPES_F103R_F116V": set()}
        for stem in sorted(linked_stems)
    }

    for idx, ln in enumerate(lines):
        folio = _line_folio(ln)
        sec = _target_section(folio, _line_raw_section(ln))
        if sec not in target_sections:
            continue
        fnum = _folio_num(folio)
        if sec == "PHARMACEUTICAL_F88R_F102V" and fnum is not None and not (88 <= fnum <= 102):
            continue
        if sec == "RECIPES_F103R_F116V" and fnum is not None and not (103 <= fnum <= 116):
            continue

        present = set(_token_stems(_line_tokens(ln))) & linked_stems
        if not present:
            continue

        unit_id = folio if scope == "folio" else f"{folio}#{idx}"
        unit_stems[(sec, unit_id)].update(present)
        for stem in present:
            stem_unit_hits[stem][sec].add(unit_id)

    pair_counts: Counter[tuple[str, str, str]] = Counter()
    section_pair_counts: dict[str, Counter[tuple[str, str]]] = {
        "PHARMACEUTICAL_F88R_F102V": Counter(),
        "RECIPES_F103R_F116V": Counter(),
    }

    for (sec, _unit_id), stems_in_unit in sorted(unit_stems.items()):
        for a, b in combinations(sorted(stems_in_unit), 2):
            pair_counts[(sec, a, b)] += 1
            section_pair_counts[sec][(a, b)] += 1

    top_pairs = [
        {"section": sec, "stem_a": a, "stem_b": b, "cooccurrence_count": count}
        for (sec, a, b), count in sorted(
            pair_counts.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1], kv[0][2])
        )
    ]

    stem_profiles = [
        {
            "stem": stem,
            "pharma_units": len(stem_unit_hits[stem]["PHARMACEUTICAL_F88R_F102V"]),
            "recipe_units": len(stem_unit_hits[stem]["RECIPES_F103R_F116V"]),
            "total_units": (
                len(stem_unit_hits[stem]["PHARMACEUTICAL_F88R_F102V"])
                + len(stem_unit_hits[stem]["RECIPES_F103R_F116V"])
            ),
        }
        for stem in sorted(linked_stems)
    ]

    return {
        "scope": scope,
        "linked_herbal_p0_stem_count": len(linked_stems),
        "linked_herbal_p0_stems": sorted(linked_stems),
        "active_units_count": len(unit_stems),
        "pair_edge_count": len(top_pairs),
        "pharma_pair_edge_count": len(section_pair_counts["PHARMACEUTICAL_F88R_F102V"]),
        "recipe_pair_edge_count": len(section_pair_counts["RECIPES_F103R_F116V"]),
        "stem_profiles": stem_profiles,
        "cooccurrence_pairs": top_pairs,
    }
