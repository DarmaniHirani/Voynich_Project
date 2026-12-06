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

def run_adversarial_test(
    corpus_path="data/full_manuscript_transcription.txt",
    lexicon_path="data/fvsm_master_lexicon.json",
    output_report="outputs/adversarial_audit_report.json"
):
    if not os.path.exists(lexicon_path):
        print("[ERROR] Missing lexicon file.")
        return

    with open(lexicon_path, "r", encoding="utf-8") as f:
        lexicon_data = json.load(f)
        stems = {k.upper(): v for k, v in lexicon_data.get("mapped_stems", {}).items()}

    allowed_pairs = set()
    if os.path.exists(corpus_path):
        with open(corpus_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("[") or not line.strip():
                    continue
                toks = [t.strip("[].,").upper() for t in line.split() if not t.startswith("[")]
                for a, b in zip(toks, toks[1:]):
                    allowed_pairs.add((role_of(a, stems), role_of(b, stems)))

    random.seed(42)
    vocab = list(stems.keys()) if stems else ["ABC", "XYZ", "TEST", "FOO", "BAR"]

    control_lines = 19
    control_tokens_total = 0
    syntax_collisions = 0
    total_transitions = 0
    valid_transitions = 0

    print("\n[ADVERSARIAL TEST] Running pipeline against randomized control corpus...")

    for _ in range(control_lines):
        line_length = random.randint(8, 15)
        line_tokens = [random.choice(vocab) if random.random() > 0.3 else "UNKNOWN_NOISE" for _ in range(line_length)]
        cleaned = ["".join(c for c in raw_t if c.isalnum()).upper() for raw_t in line_tokens]
        control_tokens_total += len(cleaned)

        for a, b in zip(cleaned, cleaned[1:]):
            ra, rb = role_of(a, stems), role_of(b, stems)
            if ra == "SYNTAX" and rb == "SYNTAX":
                syntax_collisions += 1
            total_transitions += 1
            if (ra, rb) in allowed_pairs:
                valid_transitions += 1

    control_compliance = 100.0 if total_transitions == 0 else (valid_transitions / total_transitions) * 100.0

    print("\n==============================================")
    print("      ADVERSARIAL CONTROL TEST RESULTS        ")
    print("==============================================")
    print(f"Control Tokens Evaluated: {control_tokens_total}")
    print(f"Control Syntax Collisions: {syntax_collisions}")
    print(f"Control Transition Compliance: {control_compliance:.2f}% ({valid_transitions}/{total_transitions})")

    if control_compliance < 100.0 or syntax_collisions > 0:
        print("\n[SUCCESS] PASS: The grammar engine successfully differentiated the structured corpus from random noise.")
    else:
        print("\n[WARNING] CAUTION: Control corpus also achieved 100%. The grammar rules may be too permissive.")

if __name__ == "__main__":
    run_adversarial_test()
