"""Structural phrase-chunking layer built on top of src.voynich_v1_classifier."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from src.voynich_v1_classifier import classify_tokens

CORE_RUN_CLASSES: frozenset[str] = frozenset(
    {"CH_SH_ROOT", "PFX_QO", "GALLOWS_CLUSTER"}
)
LINKER_RUN_CLASSES: frozenset[str] = frozenset({"DA_FAMILY", "BARE_AFX"})


@dataclass(frozen=True)
class StructuralChunk:
    """Contiguous structural span derived purely from v1 token classes."""

    chunk_type: str
    tokens: tuple[str, ...]
    classes: tuple[str, ...]
    start_idx: int
    end_idx: int  # exclusive

    @property
    def length(self) -> int:
        return len(self.tokens)


def _class_to_bucket(v1_class: str) -> str:
    if v1_class in CORE_RUN_CLASSES:
        return "CORE_RUN"
    if v1_class in LINKER_RUN_CLASSES:
        return "LINKER_RUN"
    return "OTHER_RUN"


def chunk_tokens(
    tokens: Iterable[str],
    mark_slot0: bool = False,
) -> list[StructuralChunk]:
    """Group tokens into contiguous structural runs based on v1 classes."""
    tok_list = list(tokens)
    if not tok_list:
        return []

    cls_list = classify_tokens(tok_list)
    chunks: list[StructuralChunk] = []

    run_start = 0
    cur_bucket = _class_to_bucket(cls_list[0])

    for idx in range(1, len(tok_list)):
        b = _class_to_bucket(cls_list[idx])
        if b != cur_bucket:
            chunks.append(
                StructuralChunk(
                    chunk_type=cur_bucket,
                    tokens=tuple(tok_list[run_start:idx]),
                    classes=tuple(cls_list[run_start:idx]),
                    start_idx=run_start,
                    end_idx=idx,
                )
            )
            run_start = idx
            cur_bucket = b

    chunks.append(
        StructuralChunk(
            chunk_type=cur_bucket,
            tokens=tuple(tok_list[run_start:]),
            classes=tuple(cls_list[run_start:]),
            start_idx=run_start,
            end_idx=len(tok_list),
        )
    )

    if mark_slot0 and chunks:
        first = chunks[0]
        if first.length == 1:
            chunks[0] = StructuralChunk(
                chunk_type="SLOT0_SINGLETON",
                tokens=first.tokens,
                classes=first.classes,
                start_idx=first.start_idx,
                end_idx=first.end_idx,
            )
        else:
            head = StructuralChunk(
                chunk_type="SLOT0_HEAD",
                tokens=(first.tokens[0],),
                classes=(first.classes[0],),
                start_idx=0,
                end_idx=1,
            )
            tail = StructuralChunk(
                chunk_type=first.chunk_type,
                tokens=first.tokens[1:],
                classes=first.classes[1:],
                start_idx=1,
                end_idx=first.end_idx,
            )
            chunks = [head, tail, *chunks[1:]]

    return chunks


def classify_ivtff_placement(placement_raw: str | None) -> str:
    """Classify an IVTFF placement string into 'LABEL', 'PROSE', or 'OTHER'."""
    p = (placement_raw or "").upper()
    if "@L" in p or ",L" in p or "@R" in p or ",R" in p:
        return "LABEL"
    if "@P" in p or ",P" in p or "+P" in p:
        return "PROSE"
    return "OTHER"


def summarize_chunk_grammar(
    chunk_sequences: Iterable[Iterable[StructuralChunk]],
) -> dict[str, object]:
    """Summarize chunk types, bigrams, trigrams, and CORE_RUN <-> OTHER_RUN alternation."""
    from collections import Counter

    type_counts: Counter[str] = Counter()
    bigrams: Counter[tuple[str, str]] = Counter()
    trigrams: Counter[tuple[str, str, str]] = Counter()
    line_count = 0

    for seq in chunk_sequences:
        ch_list = list(seq)
        if not ch_list:
            continue
        line_count += 1
        ctypes = [c.chunk_type for c in ch_list]
        type_counts.update(ctypes)
        bigrams.update(zip(ctypes, ctypes[1:]))
        trigrams.update(zip(ctypes, ctypes[1:], ctypes[2:]))

    tot_bigrams = sum(bigrams.values())
    alt_count = bigrams[("CORE_RUN", "OTHER_RUN")] + bigrams[("OTHER_RUN", "CORE_RUN")]
    alternation_rate = (alt_count / tot_bigrams) if tot_bigrams else 0.0

    return {
        "lines": line_count,
        "total_chunks": sum(type_counts.values()),
        "chunk_types": dict(type_counts),
        "bigrams": dict(bigrams),
        "trigrams": dict(trigrams),
        "core_other_alternation_count": alt_count,
        "core_other_alternation_rate": alternation_rate,
    }


def summarize_span_lengths(
    chunk_sequences: Iterable[Iterable[StructuralChunk]],
    chunk_type: str,
) -> dict[str, object]:
    """Summarize span lengths for a given chunk_type across chunk sequences."""
    from collections import Counter

    by_length: Counter[int] = Counter()
    total = 0

    for seq in chunk_sequences:
        for ch in seq:
            if ch.chunk_type == chunk_type:
                total += 1
                by_length[ch.length] += 1

    len_1 = by_length[1]
    len_2 = by_length[2]
    len_3_plus = sum(cnt for length, cnt in by_length.items() if length >= 3)
    max_len = max(by_length) if by_length else 0

    return {
        "chunk_type": chunk_type,
        "total": total,
        "len_1": len_1,
        "len_2": len_2,
        "len_3_plus": len_3_plus,
        "max_length": max_len,
        "by_length": dict(sorted(by_length.items())),
    }


DEFAULT_HARMONY_PREFIXES: tuple[str, ...] = ("ot", "ok", "yk", "sh", "ch", "qo")
DEFAULT_HARMONY_SUFFIXES: tuple[str, ...] = ("ol", "or", "al", "ar", "edy", "dy", "aiin", "iin")


def summarize_affix_harmony(
    chunk_sequences: Iterable[Iterable[StructuralChunk]],
    chunk_type: str,
    min_length: int = 3,
    prefixes: Iterable[str] = DEFAULT_HARMONY_PREFIXES,
    suffixes: Iterable[str] = DEFAULT_HARMONY_SUFFIXES,
) -> dict[str, object]:
    """Compute adjacent tracked prefix/suffix agreement across qualifying chunks."""
    from collections import Counter

    pfx_list = tuple(prefixes)
    sfx_list = tuple(suffixes)
    spans = 0
    adj_pairs = 0
    same_pfx_adj = 0
    same_sfx_adj = 0
    pfx_counts: Counter[str] = Counter()
    sfx_counts: Counter[str] = Counter()

    for seq in chunk_sequences:
        for ch in seq:
            if ch.chunk_type != chunk_type or ch.length < min_length:
                continue
            spans += 1
            words = list(ch.tokens)
            for w in words:
                for p in pfx_list:
                    if w.startswith(p):
                        pfx_counts[p] += 1
                for s in sfx_list:
                    if w.endswith(s):
                        sfx_counts[s] += 1

            for a, b in zip(words, words[1:]):
                adj_pairs += 1
                pa = next((p for p in pfx_list if a.startswith(p)), None)
                pb = next((p for p in pfx_list if b.startswith(p)), None)
                if pa is not None and pa == pb:
                    same_pfx_adj += 1

                sa = next((s for s in sfx_list if a.endswith(s)), None)
                sb = next((s for s in sfx_list if b.endswith(s)), None)
                if sa is not None and sa == sb:
                    same_sfx_adj += 1

    pfx_rate = (same_pfx_adj / adj_pairs) if adj_pairs else 0.0
    sfx_rate = (same_sfx_adj / adj_pairs) if adj_pairs else 0.0

    return {
        "chunk_type": chunk_type,
        "min_length": min_length,
        "spans": spans,
        "adjacent_pairs": adj_pairs,
        "same_prefix_adjacent": same_pfx_adj,
        "same_prefix_rate": pfx_rate,
        "same_suffix_adjacent": same_sfx_adj,
        "same_suffix_rate": sfx_rate,
        "top_prefixes": dict(pfx_counts.most_common()),
        "top_suffixes": dict(sfx_counts.most_common()),
    }
