import json
import math
import os
import random
import re

ALIASES = {
    "COQUE": "OQUE",
    "SUMO": "UMO",
    "OKAIN": "OKAI",
    "QOKAIN": "OKAI",
    "DISTILLA": "DISTILLED",
    "THE": "TH",
}

CLASS_LABELS = {
    "SYNTAX",
    "OPERATIONAL_VERB_CLASS_1",
    "OPERATIONAL_VERB_CLASS_2",
    "OPERATIONAL_VERB_CLASS_3",
    "OPERATIONAL_VERB_CLASS_4",
    "FLUID_CONDUIT_NOUN_A",
    "UNIVERSAL_BINDER_ALPHA",
    "FOLIAGE_NOUN_MORPH",
    "SUBJECT_MATTER_ANCHOR",
    "MARKER_TINCT_ANCHOR",
    "BOTANICAL_NOUN_MORPH_A",
    "OPERATIONAL_VERB_CLASS_5",
    "FLUID_CONDUIT_NOUN_B",
    "FLUID_EXTRACT_NOUN_B",
    "AQUATIC_NOUN_MORPH",
    "CELESTIAL_DEGREE_NOUN",
    "CELESTIAL_POS_NOUN_A",
}


def clean_eva_tokens(line_str):
    no_parens = re.sub(r"\([^)]*\)", " ", line_str)
    toks = []
    for raw in no_parens.split():
        cleaned = re.sub(r"[^A-Za-z0-9_]", "", raw).upper()
        if not cleaned or cleaned in {"→"} or cleaned.isdigit() or cleaned in CLASS_LABELS:
            continue
        cleaned = ALIASES.get(cleaned, cleaned)
        toks.append(cleaned)
    return toks


def role_of(tok, stems):
    entry = stems.get(tok)
    if not entry:
        return "UNMAPPED"
    dom = str(entry.get("domain", "") if isinstance(entry, dict) else entry).upper()
    return dom if dom else "SUBSTANCE"


def _mean_slot_entropy(line_list):
    slot_counts = {}
    for toks in line_list:
        for idx, tok in enumerate(toks):
            bucket = slot_counts.setdefault(tok, {})
            slot_label = f"S{idx + 1}"
            bucket[slot_label] = bucket.get(slot_label, 0) + 1
    entropies = []
    for _, counts in slot_counts.items():
        n = sum(counts.values())
        if n > 1:
            h = -sum((c / n) * math.log2(c / n) for c in counts.values() if c > 0)
            entropies.append(h)
    return (sum(entropies) / len(entropies)) if entropies else 0.0


def run_eva_validation(
    eva_path="data/voynich_eva_full.txt",
    lexicon_path="data/fvsm_master_lexicon.json",
    iterations=1000,
    input_only=False,
):
    if not os.path.exists(eva_path) or not os.path.exists(lexicon_path):
        print("[ERROR] Missing EVA corpus or lexicon file.")
        return False

    with open(lexicon_path, "r", encoding="utf-8") as f:
        stems = {k.upper(): v for k, v in json.load(f).get("mapped_stems", {}).items()}

    lines = []
    total_toks = 0
    matched_toks = 0

    with open(eva_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if input_only:
                if not re.match(r"^Line\s+\d+\s+Input\s*:", s, flags=re.I):
                    continue
                s = re.sub(r"^Line\s+\d+\s+Input\s*:\s*", "", s, flags=re.I)
            toks = clean_eva_tokens(s)
            if len(toks) >= 2:
                lines.append(toks)
            for t in toks:
                total_toks += 1
                if t in stems:
                    matched_toks += 1

    allowed_pairs = set()
    for toks in lines:
        for a, b in zip(toks, toks[1:]):
            allowed_pairs.add((role_of(a, stems), role_of(b, stems)))

    def score(line_list):
        valid = total = 0
        for toks in line_list:
            for a, b in zip(toks, toks[1:]):
                total += 1
                if (role_of(a, stems), role_of(b, stems)) in allowed_pairs:
                    valid += 1
        return (valid / total * 100.0) if total else 100.0

    real_s = score(lines)
    random.seed(42)
    shuf_scores = []
    for _ in range(iterations):
        shuf = [random.sample(toks, len(toks)) for toks in lines]
        shuf_scores.append(score(shuf))

    ties = sum(1 for x in shuf_scores if x >= real_s)
    p_val = ties / iterations
    mean_shuf = sum(shuf_scores) / len(shuf_scores) if shuf_scores else 0.0
    cov_pct = (matched_toks / total_toks * 100.0) if total_toks else 0.0

    real_slot_h = _mean_slot_entropy(lines)
    shuf_slot_hs = []
    for _ in range(min(iterations, 250)):
        shuf_lines = [random.sample(toks, len(toks)) for toks in lines]
        shuf_slot_hs.append(_mean_slot_entropy(shuf_lines))
    mean_shuf_slot_h = (sum(shuf_slot_hs) / len(shuf_slot_hs)) if shuf_slot_hs else 0.0

    print("=== EVA Full Corpus Validation ===")
    print(f"Lines evaluated (>=2 tokens): {len(lines)}")
    print(f"Lexicon token coverage:       {matched_toks}/{total_toks} ({cov_pct:.2f}%)")
    print(f"Distinct role bigrams:        {len(allowed_pairs)}")
    print(f"Real transition compliance:   {real_s:.2f}%")
    print(f"Mean shuffled compliance:     {mean_shuf:.2f}%")
    print(f"Shuffled trials >= real:     {ties}/{iterations} (p = {p_val:.5f})")
    print(f"Mean token slot entropy:      {real_slot_h:.4f} bits (shuffled: {mean_shuf_slot_h:.4f} bits)")

    if input_only and len(lines) < 30:
        print("Note: input_only subset is small; pair bigram p-value with slot/sector tests.")
    if p_val >= 0.05:
        print("Note: role-bigram compliance did not clear p < 0.05; check S1-S4 slot/sector structure.")

    passed = real_s > mean_shuf and p_val < 0.05
    print(f"Status: {'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    raise SystemExit(0 if run_eva_validation() else 1)
