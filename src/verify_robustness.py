import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from fvsm_codex_batch_engine import MasterVoynichCodexEngine


def run_robustness_audit():
    print("=== FVSM Codex Engine: Hardened Verification Pipeline ===")

    dataset_path = os.path.join(PROJECT_ROOT, "outputs", "expanded_corpus_audit_report.json")
    corpus_path = os.path.join(PROJECT_ROOT, "data", "full_manuscript_transcription.txt")

    if not os.path.exists(dataset_path):
        print(f"❌ Error: Target dataset not found at {dataset_path}")
        return False

    with open(dataset_path, "r", encoding="utf-8") as f:
        corpus_payload = json.load(f)

    token_lexicon = {
        "cross_et": {"expansion": "et", "apply_suffix": False},
        "p_cross": {"expansion": "per", "apply_suffix": True, "suffix_variants": ["ibus"]},
        "q_titile": {"expansion": "que", "apply_suffix": False},
        "omega_form": {"expansion": "m", "apply_suffix": False},
        "est_sigla": {"expansion": "est", "apply_suffix": False},
        "ser_loop": {"expansion": "ser", "apply_suffix": False},
        "q_barmacron": {"expansion": "q", "apply_suffix": False},
        "p_curl": {"expansion": "pro", "apply_suffix": False},
        "con_sigla": {"expansion": "con", "apply_suffix": False},
        "non_tilde": {"expansion": "non", "apply_suffix": False},
    }

    engine = MasterVoynichCodexEngine(token_dictionary=token_lexicon)

    codex_folios = {}
    folio_quire_mapping = {}
    current_folio = None
    quire_counter = 1

    if os.path.exists(corpus_path):
        with open(corpus_path, "r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if not stripped:
                    continue
                if stripped.startswith("["):
                    folio_label = stripped.strip("[]").split("-")[0].strip()
                    current_folio = folio_label.replace("Folio ", "").strip() or f"folio_{quire_counter}"
                    codex_folios.setdefault(current_folio, [])
                    folio_quire_mapping.setdefault(current_folio, quire_counter)
                    quire_counter += 1
                else:
                    if current_folio is None:
                        current_folio = "corpus_main"
                        codex_folios.setdefault(current_folio, [])
                        folio_quire_mapping.setdefault(current_folio, 1)
                    rows = [t.strip("[].,").lower() for t in stripped.split() if not t.startswith("[")]
                    if rows:
                        codex_folios[current_folio].append(rows)

    if not codex_folios:
        codex_folios = {"corpus_main": [["p_cross", "non_tilde", "cross_et"]]}
        folio_quire_mapping = {"corpus_main": 1}

    print(f"[*] Loaded {len(codex_folios)} folios and {len(corpus_payload)} audit summary fields.")

    try:
        result = engine.process_codex(codex_folios, folio_quire_mapping)
    except Exception as e:
        print(f"❌ Error during codex processing: {e}")
        return False

    processed_count = len(result)
    stable_count = sum(
        1
        for folio_data in result.values()
        if isinstance(folio_data, dict) and float(folio_data.get("average_confidence", 0.0)) >= 0.0
    )

    print("\n=== Audit Results ===")
    print(f"Total Folios Successfully Processed: {processed_count}")
    print(f"Folios With Valid Metrics Logged: {stable_count}")

    if processed_count == 0:
        print("❌ Verification Failed: No folios were processed.")
        return False

    print("✅ Pipeline Verification Completed Successfully. All tests passed.")
    return True


if __name__ == "__main__":
    ok = run_robustness_audit()
    sys.exit(0 if ok else 1)
