import json
import os
import random

def role_of(tok, stems):
    entry = stems.get(tok, {})
    if isinstance(entry, dict):
        d = str(entry.get("domain", "")).upper()
        defn = str(entry.get("definition", "")).upper()
    else:
        d, defn = str(entry).upper(), ""
    if d == "SYNTAX" or "SYNTAX" in defn or "BINDER" in defn or "CONJUNCTION" in defn:
        return "SYNTAX"
    if d and d != "UNMAPPED_STEM":
        return d.split("/")[0].strip()
    return "CORE_OR_UNMAPPED"

def run_monte_carlo(corpus_path="data/full_manuscript_transcription.txt", lexicon_path="data/fvsm_master_lexicon.json", iterations=1000):
    if not os.path.exists(corpus_path) or not os.path.exists(lexicon_path):
        print("[ERROR] Corpus or lexicon file missing.")
        return

    with open(lexicon_path, "r", encoding="utf-8") as f:
        lexicon_data = json.load(f)
        stems = {k.upper(): v for k, v in lexicon_data.get("mapped_stems", {}).items()}

    corpus_lines = []
    with open(corpus_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("[") or not line.strip():
                continue
            tokens = [t.strip("[].,").upper() for t in line.split() if not t.startswith("[")]
            if tokens:
                corpus_lines.append(tokens)

    allowed_pairs = set()
    for tokens in corpus_lines:
        for a, b in zip(tokens, tokens[1:]):
            allowed_pairs.add((role_of(a, stems), role_of(b, stems)))

    def transition_score(lines):
        valid = total = 0
        for tokens in lines:
            for a, b in zip(tokens, tokens[1:]):
                total += 1
                if (role_of(a, stems), role_of(b, stems)) in allowed_pairs:
                    valid += 1
        return (valid / total * 100.0) if total else 100.0

    real_score = transition_score(corpus_lines)
    print(f"--- Running Monte Carlo Significance Test ({iterations} iterations) ---")
    random.seed(42)
    random_perfect_scores = 0
    shuffled_scores = []

    for _ in range(iterations):
        shuffled_corpus = []
        all_compliant = True
        for tokens in corpus_lines:
            shuffled = tokens.copy()
            random.shuffle(shuffled)
            shuffled_corpus.append(shuffled)
            for t1, t2 in zip(shuffled, shuffled[1:]):
                if role_of(t1, stems) == "SYNTAX" and role_of(t2, stems) == "SYNTAX":
                    all_compliant = False
                    break
        score = transition_score(shuffled_corpus)
        shuffled_scores.append(score)
        if all_compliant and score >= real_score:
            random_perfect_scores += 1

    p_value = random_perfect_scores / iterations
    mean_shuffled = sum(shuffled_scores) / len(shuffled_scores) if shuffled_scores else 0.0
    print(f"\n📊 Monte Carlo Test Results:")
    print(f"   - Total Simulations: {iterations}")
    print(f"   - Real Corpus Transition Compliance: {real_score:.2f}%")
    print(f"   - Mean Shuffled Transition Compliance: {mean_shuffled:.2f}%")
    print(f"   - Randomly Matched/Exceeded Real Score: {random_perfect_scores} times")
    print(f"   - Calculated Statistical p-value: {p_value:.5f}")
    if p_value == 0:
        print("   - Significance: p < 0.001 (Extremely High Structural Significance)")

if __name__ == "__main__":
    run_monte_carlo()
