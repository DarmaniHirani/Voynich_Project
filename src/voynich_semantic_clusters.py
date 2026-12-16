"""v14 cross-folio distributional clustering for OTHER-context stems."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import (
    _extract_surface_stem,
    _token_chunk_types,
    split_folios_stratified,
)
from src.voynich_null_model import load_ivtff_lines
from src.voynich_position_suffix_model import classify_line_slot
from src.voynich_v1_classifier import classify_tokens

SLOTS = ("P0_INIT", "LINE_INIT", "MEDIAL", "LINE_FINAL")
SECTIONS = (
    "HERBAL_F1R_F25V",
    "BIOLOGICAL_F75R_F84V",
    "RECIPES_F103R_F116V",
    "ASTRONOMICAL_F67R_F73V",
    "PHARMACEUTICAL_F88R_F102V",
    "UNSECTIONED",
)
NEIGHBOR_CLASSES = (
    "<BOS>",
    "<EOS>",
    "CORE",
    "OTHER",
    "LINKER",
    "SLOT0",
    "UNK",
)


def _norm_neighbor_class(raw_cls: Any) -> str:
    label = str(raw_cls or "UNK").upper()
    for tag in ("CORE", "OTHER", "LINKER", "SLOT0"):
        if label.startswith(tag):
            return tag
    return "UNK"


def _distributional_vector(
    stem: str,
    stem_sections: dict[str, Counter[str]],
    stem_slots: dict[str, Counter[str]],
    stem_prev: dict[str, Counter[str]],
    stem_next: dict[str, Counter[str]],
) -> list[float]:
    sec_c = stem_sections[stem]
    slot_c = stem_slots[stem]
    prev_c = stem_prev[stem]
    next_c = stem_next[stem]

    vec: list[float] = []
    for counter, keys in (
        (sec_c, SECTIONS),
        (slot_c, SLOTS),
        (prev_c, NEIGHBOR_CLASSES),
        (next_c, NEIGHBOR_CLASSES),
    ):
        total = float(sum(counter.values()))
        if total <= 0.0:
            vec.extend(0.0 for _ in keys)
        else:
            vec.extend(counter[k] / total for k in keys)
    return vec


def _euclidean_sq(a: Sequence[float], b: Sequence[float]) -> float:
    return sum((x - y) * (x - y) for x, y in zip(a, b))


def build_distributional_clusters(
    lines: Sequence[Any],
    *,
    num_clusters: int = 4,
    min_folios: int = 3,
    min_other_hits: int = 2,
    max_iter: int = 25,
    train_only_keys: set[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Group multi-folio OTHER-context stems into neutral DIST_C* clusters."""
    if num_clusters < 1:
        raise ValueError("num_clusters must be >= 1")

    stem_folios: defaultdict[str, set[str]] = defaultdict(set)
    stem_sections: defaultdict[str, Counter[str]] = defaultdict(Counter)
    stem_slots: defaultdict[str, Counter[str]] = defaultdict(Counter)
    stem_prev: defaultdict[str, Counter[str]] = defaultdict(Counter)
    stem_next: defaultdict[str, Counter[str]] = defaultdict(Counter)
    stem_other_hits: Counter[str] = Counter()
    stem_total_hits: Counter[str] = Counter()

    for ln in lines:
        toks = list(ln.tokens)
        if len(toks) < 3:
            continue
        sec = str(ln.section) if getattr(ln, "section", None) else "UNSECTIONED"
        fol = str(ln.folio)
        if train_only_keys is not None and (sec, fol) not in train_only_keys:
            continue

        is_p0 = bool(getattr(ln, "is_p0", False))
        classes = classify_tokens(toks)
        ctypes = _token_chunk_types(toks)
        n_toks = len(toks)

        for idx, tok in enumerate(toks):
            ctype = ctypes[idx] if idx < len(ctypes) else "OTHER_RUN"
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            slot = classify_line_slot(idx, n_toks, is_p0)
            prev_cls = _norm_neighbor_class(classes[idx - 1]) if idx > 0 else "<BOS>"
            next_cls = _norm_neighbor_class(classes[idx + 1]) if idx + 1 < n_toks else "<EOS>"

            stem_folios[stem].add(fol)
            stem_sections[stem][sec if sec in SECTIONS else "UNSECTIONED"] += 1
            stem_slots[stem][slot] += 1
            stem_prev[stem][prev_cls] += 1
            stem_next[stem][next_cls] += 1
            stem_total_hits[stem] += 1

            raw_cls = str(classes[idx] or "")
            if "OTHER" in ctype or raw_cls.upper().startswith("OTHER"):
                stem_other_hits[stem] += 1

    qualifying = sorted(
        st
        for st, fols in stem_folios.items()
        if len(fols) >= min_folios and stem_other_hits[st] >= min_other_hits
    )
    qualifying.sort(key=lambda s: (-stem_other_hits[s], -len(stem_folios[s]), s))

    k = min(num_clusters, len(qualifying))
    vectors: dict[str, list[float]] = {
        st: _distributional_vector(st, stem_sections, stem_slots, stem_prev, stem_next)
        for st in qualifying
    }

    if k == 0:
        return {
            "cluster_prefix": "DIST_C",
            "cluster_count": 0,
            "qualifying_stem_count": 0,
            "stem_to_cluster": {},
            "clusters": [],
        }

    centroids: list[list[float]] = [list(vectors[qualifying[i]]) for i in range(k)]
    assignments: dict[str, int] = {}

    for _ in range(max_iter):
        next_assignments: dict[str, int] = {}
        changed = False
        for st in qualifying:
            vec = vectors[st]
            best_idx = min(
                range(k),
                key=lambda c_idx: (_euclidean_sq(vec, centroids[c_idx]), c_idx),
            )
            next_assignments[st] = best_idx
            if assignments.get(st) != best_idx:
                changed = True
        assignments = next_assignments
        if not changed:
            break

        dim = len(centroids[0])
        for c_idx in range(k):
            members = [vectors[st] for st in qualifying if assignments[st] == c_idx]
            if members:
                centroids[c_idx] = [
                    sum(m[d] for m in members) / len(members) for d in range(dim)
                ]

    # Order clusters deterministically by descending total OTHER hits across assigned stems.
    cluster_order = sorted(
        range(k),
        key=lambda c_idx: (
            -sum(stem_other_hits[st] for st in qualifying if assignments[st] == c_idx),
            c_idx,
        ),
    )
    label_map = {old_idx: f"DIST_C{new_idx}" for new_idx, old_idx in enumerate(cluster_order)}
    stem_to_cluster = {st: label_map[assignments[st]] for st in qualifying}

    clusters_summary: list[dict[str, Any]] = []
    for new_idx, old_idx in enumerate(cluster_order):
        label = f"DIST_C{new_idx}"
        members = [st for st in qualifying if assignments[st] == old_idx]
        union_folios: set[str] = set()
        agg_sec: Counter[str] = Counter()
        agg_slot: Counter[str] = Counter()
        other_sum = 0
        for st in members:
            union_folios.update(stem_folios[st])
            agg_sec.update(stem_sections[st])
            agg_slot.update(stem_slots[st])
            other_sum += stem_other_hits[st]

        clusters_summary.append(
            {
                "cluster_id": label,
                "stem_count": len(members),
                "folio_spread": len(union_folios),
                "other_hits": other_sum,
                "top_stems": members[:8],
                "top_sections": dict(agg_sec.most_common(3)),
                "top_slots": dict(agg_slot.most_common(3)),
            }
        )

    return {
        "cluster_prefix": "DIST_C",
        "cluster_count": k,
        "qualifying_stem_count": len(qualifying),
        "stem_to_cluster": stem_to_cluster,
        "clusters": clusters_summary,
    }


if __name__ == "__main__":
    all_lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
    train_keys, _ = split_folios_stratified(all_lines, test_fraction=0.20, seed=42)
    res = build_distributional_clusters(all_lines, num_clusters=4, train_only_keys=train_keys)
    print(f"Qualifying stems: {res['qualifying_stem_count']} across {res['cluster_count']} clusters")
    for c in res["clusters"]:
        print(
            f"  {c['cluster_id']}: stems={c['stem_count']}, folios={c['folio_spread']}, "
            f"other_hits={c['other_hits']}, top_stems={c['top_stems'][:5]}"
        )
