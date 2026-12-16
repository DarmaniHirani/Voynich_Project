from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Sequence

from src.voynich_v1_classifier import classify_tokens
from src.voynich_syntax_parser import chunk_tokens
from src.voynich_null_model import load_ivtff_lines
from src.voynich_context_clusters import surface_ending_bucket

SLOTS = ("P0_INIT", "LINE_INIT", "MEDIAL", "LINE_FINAL")


def _initial_group(tok: str) -> str:
    if not tok:
        return "other"
    if tok.startswith("qo"):
        return "qo"
    if tok[0] in ("p", "f", "k", "t"):
        return tok[0]
    return "other"


def analyze_line_boundary_polarity(
    lines: Sequence[Any],
    min_line_len: int = 3,
) -> dict[str, Any]:
    totals: Counter[str] = Counter()
    initials: dict[str, Counter[str]] = {s: Counter() for s in SLOTS}
    endings: dict[str, Counter[str]] = {s: Counter() for s in SLOTS}
    classes_ct: dict[str, Counter[str]] = {s: Counter() for s in SLOTS}
    chunks_ct: dict[str, Counter[str]] = {s: Counter() for s in SLOTS}

    for ln in lines:
        toks = list(ln.tokens)
        if len(toks) < min_line_len:
            continue
        cls_list = classify_tokens(toks)
        chunks = chunk_tokens(toks, mark_slot0=ln.is_p0)
        cmap: dict[int, str] = {}
        for ch in chunks:
            if isinstance(ch, dict):
                s_idx = int(ch.get("start_idx", 0))
                e_idx = int(ch.get("end_idx", s_idx))
                ctype = str(ch.get("chunk_type") or ch.get("type") or "OTHER_RUN")
            else:
                s_idx = int(getattr(ch, "start_idx", 0))
                e_idx = int(getattr(ch, "end_idx", s_idx))
                ctype = str(getattr(ch, "chunk_type", "OTHER_RUN"))
            for idx in range(s_idx, e_idx):
                cmap[idx] = ctype

        for i, (tok, cls) in enumerate(zip(toks, cls_list)):
            if i == 0:
                slot = "P0_INIT" if ln.is_p0 else "LINE_INIT"
            elif i == len(toks) - 1:
                slot = "LINE_FINAL"
            else:
                slot = "MEDIAL"

            totals[slot] += 1
            initials[slot][_initial_group(tok)] += 1
            endings[slot][surface_ending_bucket(tok)] += 1
            classes_ct[slot][cls] += 1
            chunks_ct[slot][cmap.get(i, "OTHER_RUN")] += 1

    def _rates(table: dict[str, Counter[str]]) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        for s in SLOTS:
            denom = max(1, totals[s])
            out[s] = {k: round(v / denom, 4) for k, v in table[s].items()}
        return out

    init_rates = _rates(initials)
    end_rates = _rates(endings)
    class_rates = _rates(classes_ct)
    chunk_rates = _rates(chunks_ct)

    p0_p_lift = round(
        init_rates["P0_INIT"].get("p", 0.0) / max(1e-9, init_rates["MEDIAL"].get("p", 0.0)),
        2,
    )
    final_qo_ratio = round(
        init_rates["LINE_FINAL"].get("qo", 0.0) / max(1e-9, init_rates["MEDIAL"].get("qo", 0.0)),
        2,
    )
    final_y_ratio = round(
        end_rates["LINE_FINAL"].get("-y", 0.0) / max(1e-9, end_rates["MEDIAL"].get("-y", 0.0)),
        2,
    )

    return {
        "min_line_len": min_line_len,
        "slot_totals": dict(totals),
        "initial_rates": init_rates,
        "ending_rates": end_rates,
        "class_rates": class_rates,
        "chunk_rates": chunk_rates,
        "polarity_ratios": {
            "p0_vs_medial_p_onset": p0_p_lift,
            "final_vs_medial_qo_onset": final_qo_ratio,
            "final_vs_medial_y_ending": final_y_ratio,
        },
    }


if __name__ == "__main__":
    all_lines = load_ivtff_lines(Path("data/ZL_ivtff_2b.txt"))
    res = analyze_line_boundary_polarity(all_lines)
    print("Slot totals:", res["slot_totals"])
    print("Polarity ratios:", res["polarity_ratios"])
    print("MEDIAL class_rates:", res["class_rates"]["MEDIAL"])
    print("LINE_FINAL class_rates:", res["class_rates"]["LINE_FINAL"])
