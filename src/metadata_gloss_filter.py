"""Helpers for separating non-stem metadata and gloss tokens from EVA stems."""

import re
from typing import Iterable, Tuple

FOLIO_TOKEN_RE = re.compile(r"^F\d+[RV]$", re.IGNORECASE)

METADATA_LABELS = {
    "FOLIO",
    "SECTION",
    "INPUT",
    "LINE",
    "READING",
    "SECTOR",
    "HEADER",
    "REPORT",
}

DOMAIN_LABELS = {
    "BOTANICAL",
    "ASTRONOMICAL",
    "PHARMACEUTICAL",
    "OPERATIONAL",
    "FLUID",
    "SUBSTANCE",
    "SYNTAX",
    "HERBAL",
    "MODIFIER",
    "MIXED",
    "UNKNOWN",
    "UNMAPPED",
}

GLOSS_TOKENS = {
    "STREAM",
    "SOLAR",
    "POSITION",
}


def classify_non_stem_token(token: str) -> str | None:
    """Return a non-stem category name if token is metadata/gloss, else None."""
    norm = token.strip().upper()
    if not norm:
        return "EMPTY"
    if FOLIO_TOKEN_RE.match(norm):
        return "FOLIO_ID"
    if norm in METADATA_LABELS:
        return "METADATA_LABEL"
    if norm in DOMAIN_LABELS:
        return "DOMAIN_LABEL"
    if norm in GLOSS_TOKENS:
        return "GLOSS_TOKEN"
    return None


def partition_tokens(tokens: Iterable[str]) -> Tuple[list[str], list[Tuple[str, str]]]:
    """Split tokens into (candidate_eva_stems, [(token, category), ...])."""
    stems: list[str] = []
    non_stems: list[Tuple[str, str]] = []
    for tok in tokens:
        cat = classify_non_stem_token(tok)
        if cat is None:
            stems.append(tok)
        else:
            non_stems.append((tok, cat))
    return stems, non_stems
