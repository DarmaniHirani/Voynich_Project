import json
import os
import random
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from eva_validation_test import clean_eva_tokens, role_of


def run_kfold_validation(
    eva_path="data/voynich_eva_full.txt",
    lexicon_path="data/fvsm_master_lexicon.json",
    k=5,
    iterations=500,
):
    if not os.path.exists(eva_path) or not os.path.exists(lexicon_path):
        print("[ERROR] Missing EVA corpus or lexicon file.")
        return False

    with open(lexicon_path, "r", encoding="utf-8") as f:
        stems = {k.upper(): v for k, v in json.load(f).get("mapped_stems", {}).items()}

    lines = []
    with open(eva_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            toks = clean_eva_tokens(s)
            if len(toks) >= 2:
                lines.append(toks)

    if len(lines) < k:
        print("[ERROR] Not enough lines for k-fold split.")
        return False

    fold_size = len(lines) // k
    real_scores, shuf_means, p_vals = [], [], []
    random.seed(42)

    print(f"=== {k}-Fold Out-of-Sample Transition Validation ===")
    for fold in range(k):
        start = fold * fold_size
        end = len(lines) if fold == k - 1 else (fold + 1) * fold_size
        test_lines = lines[start:end]
        train_lines = lines[:start] + lines[end:]

        allowed = {
            (role_of(a, stems), role_of(b, stems))
            for toks in train_lines
            for a, b in zip(toks, toks[1:])
        }

        def score(subset):
            valid = total = 0
            for toks in subset:
                for a, b in zip(toks, toks[1:]):
                    total += 1
                    if (role_of(a, stems), role_of(b, stems)) in allowed:
                        valid += 1
            return (valid / total * 100.0) if total else 100.0

        r_score = score(test_lines)
        trials = [score([random.sample(t, len(t)) for t in test_lines]) for _ in range(iterations)]
        ties = sum(1 for x in trials if x >= r_score)
        s_mean = sum(trials) / len(trials)
        p_val = ties / iterations

        real_scores.append(r_score)
        shuf_means.append(s_mean)
        p_vals.append(p_val)
        print(f"Fold {fold+1}/{k} ({len(test_lines)} lines): Real={r_score:.2f}% | Shuffled={s_mean:.2f}% | p={p_val:.4f}")

    mean_real = sum(real_scores) / k
    mean_shuf = sum(shuf_means) / k
    mean_p = sum(p_vals) / k

    print(f"\nMean Real Match:     {mean_real:.2f}%")
    print(f"Mean Shuffled Match: {mean_shuf:.2f}%")
    print(f"Mean Fold p-value:   {mean_p:.4f}")

    passed = mean_real > mean_shuf and mean_p < 0.05
    print(f"Status: {'PASS' if passed else 'FAIL'}")
    return passed


if __name__ == "__main__":
    raise SystemExit(0 if run_kfold_validation() else 1)
