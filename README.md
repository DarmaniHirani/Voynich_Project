# Voynich Structural Analysis Codebase

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24424967.svg)](https://doi.org/10.5281/zenodo.24424967)
> **Zenodo DOI (`10.5281/zenodo.24424967`):** Cite `v6.0.0-alpha` (`2026-12-15`) via `CITATION.cff` or `docs/TECHNICAL_REPORT.md`.

Empirical, non-destructive structural classification and phrase-chunking tools for EVA/IVTFF Voynich Manuscript data.

## Core Principles
- **Empirical & non-destructive:** Raw corpus files (`data/ZL_ivtff_2b.txt`, `data/voynich_eva_full.txt`), baseline slice files (`raw_herbal_eva.txt`, `raw_f2v_h_eva.txt`, `raw_f3r_h_eva.txt`, `raw_f3v_h_eva.txt`, `raw_f4r_h_eva.txt`), legacy scripts (`src/test_raw_eva.py`, `src/preview_splits.py`), core rules, and lexicon files are left untouched.
- **No forced glosses or merged variants:** Tokens are classified structurally without inventing translations or collapsing spelling/ending variants.

## Modules & Tests
- `src/voynich_v1_classifier.py`: Tokenization and frozen v1 stem/class rules (`BARE_AFX`, `PFX_QO`, `GALLOWS_CLUSTER`, `CH_SH_ROOT`, `DA_FAMILY`, `CONTENT_OTHER`).
- `src/voynich_syntax_parser.py`: Contiguous structural chunking (`chunk_tokens`), placement classification (`classify_ivtff_placement`), and grammar summary statistics (`summarize_chunk_grammar`).
- `src/run_corpus_report.py`: Read-only CLI summary across all five IVTFF ranges, `@P0` vs. `+P` prose chunks, and FVSM `→` alignment (`--json-out` and `--md-out` optional).
- `tests/`: Unit test suites (`test_v1_classifier.py`, `test_syntax_parser.py`, `test_corpus_report.py`).

## Common Commands
```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
python3 -m src.run_corpus_report


## v2 Structural Verification

Additive v2 modules keep v1 classification, baseline slices, unmerged spelling/ending variants, and non-glossing rules intact:

- `src/voynich_null_model.py`: Within-line permutation null baseline (`z`-scores and empirical `p`-values).
- `src/voynich_context_clusters.py`: Distributional context slot profiling for `CONTENT_OTHER` tokens.
- `src/voynich_heldout_eval.py`: Stratified `80/20` folio split evaluation for next-class and masked-suffix prediction.
- `python3 -m src.run_corpus_report --v2`: Includes v2 metrics in report output and `--json` / `--json-out` exports.

- **Held-out suffix backoff (`min_k5_support=3`):** `evaluate_heldout_folios` uses a `k5` stem-in-context backoff (`(v1_class, chunk_type, prev_class, next_class, stem)`) with fallback to `k4` (`(v1_class, chunk_type, prev_class, next_class)`), preserving unmerged surface variants without forced glosses.
## v3 Paradigm Clustering

Additive v3 paradigm clustering (`k5 -> kp -> k4`) improves rare-stem suffix prediction on stratified `80/20` held-out folios (`seed=42`, `min_k5_support=3`, `min_kp_support=3`) while keeping surface variants unmerged and avoiding forced glosses:

- `src/voynich_paradigm_clusters.py`: Fits stem paradigm buckets strictly on training folios and evaluates `k5 -> kp -> k4` backoff (`0.5702` held-out accuracy and `4.4308` perplexity vs. `0.4742` / `5.1990` for `k5 -> k4`, and `0.4667` / `5.2854` under shuffled-paradigm control).
- `tests/test_v3_paradigm_clusters.py`: Verifies training-only paradigm fitting, `k5 -> kp -> k4` accuracy/perplexity gains over `k5 -> k4` and shuffled controls, and expected `kp` bucket hit counts.
- `python3 -m src.run_corpus_report --v2 --v3`: Includes both v2 structural verification and v3 paradigm backoff metrics in report output and `--json` / `--json-out` exports.

### `v6` Structural Anchor Alignment (`--v6`)
- `src/voynich_anchor_alignment.py`: Measures Zodiac sequence continuity (`f67r–f73v`) and cross-section Herbal `@P0` opener links into Pharmaceutical (`f88r–f102v`) and Recipes (`f103r–f116v`).
- Run unified report across all stages (`v1`–`v6`): `python3 -m src.run_corpus_report --v6 --json-out /tmp/voynich_v6_report.json`
