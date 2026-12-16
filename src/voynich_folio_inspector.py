"""v12 single-folio chunk and four-slot boundary inspector for Voynich lines."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

from src.voynich_context_clusters import surface_ending_bucket
from src.voynich_heldout_eval import _extract_surface_stem
from src.voynich_position_suffix_model import classify_line_slot
from src.voynich_syntax_parser import chunk_tokens
from src.voynich_v1_classifier import classify_tokens


@dataclass(frozen=True)
class InspectedTokenSlot:
    """Per-token boundary slot, unmerged surface stem, and ending bucket."""

    token: str
    slot: str
    stem: str
    ending_bucket: str
    token_class: str


@dataclass(frozen=True)
class InspectedFolioLine:
    """Chunk breakdown and slot annotations for one non-empty folio line."""

    folio: str
    line_index: int
    is_p0: bool
    chunks: list[tuple[str, list[str]]]
    token_slots: list[InspectedTokenSlot]


def inspect_folio_lines(
    lines: Sequence[Any],
    folio: str,
    max_lines: int | None = None,
) -> dict[str, object]:
    """Inspect chunks and boundary slots for a target folio without mutating inputs."""
    target = folio.strip()
    matching = [ln for ln in lines if getattr(ln, "folio", None) == target and ln.tokens]
    section = (
        str(matching[0].section)
        if (matching and getattr(matching[0], "section", None))
        else "UNSECTIONED"
    )
    selected = matching if max_lines is None else matching[:max_lines]

    inspected_lines: list[dict[str, object]] = []
    for line_idx, ln in enumerate(selected):
        toks = [str(t) for t in ln.tokens]
        is_p0 = bool(getattr(ln, "is_p0", False))
        cls_list = list(classify_tokens(toks))
        chunks_raw = chunk_tokens(toks, cls_list)
        chunks_fmt = [
            (str(ch.chunk_type), [str(t) for t in ch.tokens]) for ch in chunks_raw
        ]

        n_toks = len(toks)
        slots_fmt: list[InspectedTokenSlot] = []
        for idx, tok in enumerate(toks):
            end_b = surface_ending_bucket(tok)
            stem = _extract_surface_stem(tok, end_b)
            slot = classify_line_slot(idx, n_toks, is_p0)
            t_cls = str(cls_list[idx]) if idx < len(cls_list) else "UNKNOWN"
            slots_fmt.append(
                InspectedTokenSlot(
                    token=tok,
                    slot=slot,
                    stem=stem,
                    ending_bucket=end_b,
                    token_class=t_cls,
                )
            )

        line_obj = InspectedFolioLine(
            folio=target,
            line_index=line_idx,
            is_p0=is_p0,
            chunks=chunks_fmt,
            token_slots=slots_fmt,
        )
        inspected_lines.append(asdict(line_obj))

    return {
        "folio": target,
        "found": bool(matching),
        "section": section,
        "total_lines": len(matching),
        "inspected_line_count": len(inspected_lines),
        "lines": inspected_lines,
    }


def format_folio_inspection(report: dict[str, object]) -> str:
    """Format a folio inspection dictionary into readable CLI text."""
    folio = report.get("folio", "")
    section = report.get("section", "UNSECTIONED")
    total_lines = report.get("total_lines", 0)
    lines_out: list[str] = [f"=== Folio {folio} ({section}, lines={total_lines}) ==="]

    raw_lines = report.get("lines", [])
    assert isinstance(raw_lines, list)
    for item in raw_lines:
        assert isinstance(item, dict)
        is_p0 = bool(item.get("is_p0", False))
        chunks = item.get("chunks", [])
        token_slots = item.get("token_slots", [])
        assert isinstance(chunks, list)
        assert isinstance(token_slots, list)

        chunk_str = " | ".join(
            f"{ch[0]}[{' '.join(ch[1])}]"
            for ch in chunks
            if isinstance(ch, (list, tuple)) and len(ch) == 2
        )
        slot_str = " ".join(
            f"{ts.get('token')}({ts.get('slot')}:{ts.get('stem')}-{ts.get('ending_bucket')})"
            for ts in token_slots
            if isinstance(ts, dict)
        )
        lines_out.append(f"  [p0={int(is_p0)}] {chunk_str}")
        lines_out.append(f"         Slots: {slot_str}")

    return "\n".join(lines_out)
