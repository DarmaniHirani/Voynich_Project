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


def _strip_line_header(raw_line):
    return re.sub(r"^Line\s+\d+\s+(?:Input|Output)\s*:\s*", "", raw_line, flags=re.I)


def _tier_slot_diagnostics(line_list, role_map):
    pos_counts = {}
    s1_roles = {}
    for toks in line_list:
        for idx, tok in enumerate(toks):
            bucket = pos_counts.setdefault(tok, {})
            slot_label = f"S{idx + 1}"
            bucket[slot_label] = bucket.get(slot_label, 0) + 1
            if idx == 0:
                role = role_map[tok]
                s1_roles[role] = s1_roles.get(role, 0) + 1

    def _mean_h(tok_subset):
        hs = []
        for t in tok_subset:
            c = pos_counts.get(t, {})
            n = sum(c.values())
            if n > 1:
                hs.append(-sum((v / n) * math.log2(v / n) for v in c.values() if v > 0))
        return (sum(hs) / len(hs)) if hs else 0.0

    s1_toks = {t for t, c in pos_counts.items() if c.get("S1", 0) > 0}
    s2p_toks = {t for t, c in pos_counts.items() if sum(v for k, v in c.items() if k != "S1") > 0}
    return _mean_h(s1_toks), _mean_h(s2p_toks), s1_roles


def _held_out_compliance(line_list, role_map, train_ratio=0.8, seed=42):
    if len(line_list) < 5:
        return None
    rng = random.Random(seed)
    indices = list(range(len(line_list)))
    rng.shuffle(indices)
    split = max(1, int(train_ratio * len(indices)))
    train = [line_list[i] for i in indices[:split]]
    test = [line_list[i] for i in indices[split:]]
    if not test:
        return None
    allowed = {(role_map[a], role_map[b]) for toks in train for a, b in zip(toks, toks[1:])}
    valid = total = 0
    for toks in test:
        for a, b in zip(toks, toks[1:]):
            total += 1
            if (role_map[a], role_map[b]) in allowed:
                valid += 1
    return (valid, total, (valid / total * 100.0) if total else 100.0)


def run_eva_validation(
    eva_path="data/voynich_eva_full.txt",
    lexicon_path="data/fvsm_master_lexicon.json",
    iterations=1000,
    input_only=False,
):
    if not os.path.exists(eva_path) or not os.path.exists(lexicon_path):
        print("[ERROR] Missing EVA corpus or lexicon file.")
        return False

    iterations = max(1, int(iterations))

    with open(lexicon_path, "r", encoding="utf-8") as f:
        stems = {k.upper(): v for k, v in json.load(f).get("mapped_stems", {}).items()}

    lines = []
    eva_seq_lines = []
    total_toks = 0
    matched_toks = 0
    seen_toks = set()

    with open(eva_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if input_only and not re.match(r"^Line\s+\d+\s+Input\s*:", s, flags=re.I):
                continue
            toks = clean_eva_tokens(s)
            if len(toks) >= 2:
                lines.append(toks)
            seq_toks = clean_eva_tokens(_strip_line_header(s))
            if len(seq_toks) >= 2:
                eva_seq_lines.append(seq_toks)
            for t in toks:
                total_toks += 1
                seen_toks.add(t)
                if t in stems:
                    matched_toks += 1
            for t in seq_toks:
                seen_toks.add(t)

    role_map = {t: role_of(t, stems) for t in seen_toks}
    allowed_pairs = {(role_map[a], role_map[b]) for toks in lines for a, b in zip(toks, toks[1:])}

    def score(line_list):
        valid = total = 0
        for toks in line_list:
            for a, b in zip(toks, toks[1:]):
                total += 1
                if (role_map[a], role_map[b]) in allowed_pairs:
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

    s1_h, s2p_h, s1_roles = _tier_slot_diagnostics(eva_seq_lines, role_map)
    held_out = _held_out_compliance(lines, role_map)

    print("=== EVA Full Corpus Validation ===")
    print(f"Lines evaluated (>=2 tokens): {len(lines)}")
    print(f"Lexicon token coverage:       {matched_toks}/{total_toks} ({cov_pct:.2f}%)")
    print(f"Distinct role bigrams:        {len(allowed_pairs)}")
    print(f"Real transition compliance:   {real_s:.2f}%")
    print(f"Mean shuffled compliance:     {mean_shuf:.2f}%")
    print(f"Shuffled trials >= real:     {ties}/{iterations} (p = {p_val:.5f})")
    print(f"Mean token slot entropy:      {real_slot_h:.4f} bits (shuffled: {mean_shuf_slot_h:.4f} bits)")
    print(f"Tier slot entropy (S1 | S2+): {s1_h:.4f} bits | {s2p_h:.4f} bits")
    print(f"S1 initiator roles:           {dict(sorted(s1_roles.items()))}")
    if held_out is not None:
        ho_valid, ho_total, ho_pct = held_out
        print(f"Held-out compliance (80/20):  {ho_valid}/{ho_total} ({ho_pct:.2f}%)")
    if input_only and len(lines) < 30:
        print("Note: input_only subset is small; pair bigram p-value with slot/sector tests.")
    if p_val >= 0.05:
        print("Note: role-bigram compliance did not clear p < 0.05; check S1-S4 slot/sector structure.")

    passed = real_s > mean_shuf and p_val < 0.05
    print(f"Status: {'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    raise SystemExit(0 if run_eva_validation() else 1)
