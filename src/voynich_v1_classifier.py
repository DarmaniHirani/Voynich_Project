"""Verified v1 structural token classifier for Voynich EVA analysis."""

from __future__ import annotations

import re
from typing import Iterable

try:
    from src.test_raw_eva import KNOWN_STEMS, KNOWN_SUFFIXES, STRICT_PREFIXES
except ImportError:  # pragma: no cover
    KNOWN_STEMS = ("che", "she", "chor", "chol", "shor", "shol", "ok", "ot", "ar", "al", "or", "ol")
    KNOWN_SUFFIXES = ("edy", "dy", "ey", "ry", "ly", "ty", "ky", "hy", "in", "iin", "aiin", "oiin", "y", "ol", "or", "ar", "al")
    STRICT_PREFIXES = (
        ("qo", "PFX_QO"),
        ("ok", "PFX_OK"),
        ("ot", "PFX_OT"),
        ("da", "PFX_DA"),
        ("so", "PFX_SO"),
        ("sh", "PFX_SH"),
        ("ch", "PFX_CH"),
    )

V1_STEMS: tuple[str, ...] = tuple(
    dict.fromkeys(
        [
            *KNOWN_STEMS,
            "ckh",
            "tch",
            "cph",
            "cfh",
            "dch",
            "che",
            "she",
            "cha",
            "sha",
            "eey",
            "qot",
        ]
    )
)

V1_SUFFIXES: tuple[str, ...] = tuple(
    dict.fromkeys(
        [
            "oldy",
            "aiin",
            "eey",
            *KNOWN_SUFFIXES,
        ]
    )
)

# Standalone-only bare affix forms; never matched as substrings or trimmed remainders.
BARE_AFX_FORMS: tuple[str, ...] = ("ol", "or", "dy", "aiin", "al")

WHOLE_FORMS: tuple[str, ...] = (
    "daiin",
    "chor",
    "chol",
    "shor",
    "shol",
    "cthy",
    "sho",
    "chy",
    "chom",
    "cham",
)

GALLOWS_STEM_TAGS: frozenset[str] = frozenset(
    {"STEM_CKH", "STEM_TCH", "STEM_CPH", "STEM_CFH", "STEM_DCH", "STEM_CTH"}
)

CH_SH_STEM_TAGS: frozenset[str] = frozenset(
    {
        "STEM_CHE",
        "STEM_SHE",
        "STEM_CHA",
        "STEM_SHA",
        "STEM_CHOL",
        "STEM_CHOR",
        "STEM_SHOL",
        "STEM_SHOR",
        "FORM_CHY",
        "FORM_SHO",
        "FORM_CHOM",
        "FORM_CHAM",
    }
)

V1_CLASSES: tuple[str, ...] = (
    "CONTENT_OTHER",
    "CH_SH_ROOT",
    "PFX_QO",
    "DA_FAMILY",
    "GALLOWS_CLUSTER",
    "BARE_AFX",
)

_FOLIO_RE = re.compile(r"^f(\d+)([rv])$")
_MARKUP_RE = re.compile(r"<[^>]*>|\{[^}]*\}|\[[^\]]*\]")
_NON_ALPHA_RE = re.compile(r"[^a-z]")
_SPLIT_RE = re.compile(r"[\s.,;!?-]+")


def folio_to_index(folio_str: str) -> int | None:
    """Convert a folio identifier like 'f1r' or 'f25v' into a sortable half-folio integer."""
    m = _FOLIO_RE.fullmatch(folio_str.strip().lower())
    if not m:
        return None
    return int(m.group(1)) * 2 + (0 if m.group(2) == "r" else 1)


def assign_v1_section(folio_str: str) -> str | None:
    """Map folio to one of the three v1 benchmark ranges or None."""
    idx = folio_to_index(folio_str)
    if idx is None:
        return None
    if folio_to_index("f1r") <= idx <= folio_to_index("f25v"):  # type: ignore[operator]
        return "HERBAL_F1R_F25V"
    if folio_to_index("f75r") <= idx <= folio_to_index("f84v"):  # type: ignore[operator]
        return "BIOLOGICAL_F75R_F84V"
    if folio_to_index("f103r") <= idx <= folio_to_index("f116v"):  # type: ignore[operator]
        return "RECIPES_F103R_F116V"
    return None


def tokenize_clean_words(text: str, min_len: int = 2) -> list[str]:
    """Strip inline markup and return lowercase alphabetic tokens with length >= min_len."""
    cleaned = _MARKUP_RE.sub(" ", text)
    out: list[str] = []
    for raw in _SPLIT_RE.split(cleaned):
        tok = _NON_ALPHA_RE.sub("", raw.lower())
        if len(tok) >= min_len:
            out.append(tok)
    return out


def classify_v1_stem(token: str) -> str:
    """Classify a single normalized EVA token into a v1 stem/form tag."""
    tok = _NON_ALPHA_RE.sub("", token.lower())
    if not tok:
        return "STEM_UNKNOWN"

    if tok in BARE_AFX_FORMS:
        return "BARE_AFX"

    rem = tok
    for pfx, _ in STRICT_PREFIXES:
        if tok.startswith(pfx) and len(tok) > len(pfx):
            rem = tok[len(pfx) :]
            break

    stem_cand = rem
    for sfx in V1_SUFFIXES:
        if rem.endswith(sfx) and (len(rem) - len(sfx)) >= 3:
            stem_cand = rem[: -len(sfx)]
            break

    if stem_cand.startswith("da"):
        return "STEM_DA"

    for stem in V1_STEMS:
        if stem == "da":
            continue
        if stem_cand == stem or stem in stem_cand:
            return f"STEM_{stem.upper()}"

    if rem in WHOLE_FORMS:
        return f"FORM_{rem.upper()}"
    if tok in WHOLE_FORMS:
        return f"FORM_{tok.upper()}"

    return "STEM_UNKNOWN"


def to_v1_class(token: str, stem_tag: str | None = None) -> str:
    """Map a token and optional precomputed stem tag to one of the six v1 classes."""
    tok = _NON_ALPHA_RE.sub("", token.lower())
    tag = stem_tag if stem_tag is not None else classify_v1_stem(tok)

    if tag == "BARE_AFX":
        return "BARE_AFX"
    if tok.startswith("qo"):
        return "PFX_QO"
    if tag in GALLOWS_STEM_TAGS:
        return "GALLOWS_CLUSTER"
    if tag in CH_SH_STEM_TAGS:
        return "CH_SH_ROOT"
    if tok.startswith("da") or tag == "STEM_DA":
        return "DA_FAMILY"
    return "CONTENT_OTHER"


def classify_tokens(tokens: Iterable[str]) -> list[str]:
    """Classify an iterable of tokens into v1 structural classes."""
    return [to_v1_class(tok, classify_v1_stem(tok)) for tok in tokens]
