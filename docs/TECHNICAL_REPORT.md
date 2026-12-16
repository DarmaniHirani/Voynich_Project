# Voynich Structural Morphology, Syntax, Paradigm Backoff, and Anchor Alignment (v1–v8)

- **Repository:** `https://github.com/DarmaniHirani/Voynich_Project`
- **Zenodo DOI:** `10.5281/zenodo.19124854`
- **Release Tag:** `v7.0.0` (with `v8` baseline comparison suite)

## 1. Architecture Overview (v1–v7)
1. **Token & Placement Classification (`v1`):** Parses IVTFF lines (`data/ZL_ivtff_2b.txt`), classifies placement types (`LABEL`, prose/paragraph slots, etc.), and preserves EVA surface variants without forced variant merging or unverified semantic glosses.
2. **Permutation Null Models & Held-Out Evaluation (`v2`):** Evaluates structural metrics against deterministic permutation nulls and stratified disjoint `(section_key, folio)` splits (`split_folios_stratified`, `evaluate_heldout_folios`).
3. **Paradigm Clustering & Backoff (`v3`–`v5`):** Models suffix and ending distributions across training folios and cross-section transfers.
4. **Folio Anchors, Co-Occurrence & Zodiac Probes (`v6`–`v7`):** Links Herbal `@P0` stems to Pharmaceutical (`f88r–f102v`) and Recipe (`f103r–f116v`) sections, inspects co-occurrence patterns, and tests Zodiac ring labels (`f70v1–f73v`) and cross-folio constraints against null baselines.

## 2. v8 Baseline Comparison Suite & Observed Split Metrics
`src/voynich_ngram_baselines.py` evaluates character and subword suffix predictors on the exact same stratified `(section_key, folio)` split (`--test-fraction 0.2`, `--seed 42`, `181` train folios, `46` held-out folios, `7,729` held-out tokens):
- **Character n-gram baseline (`target = surface_ending_bucket`, `seed=42`):** `accuracy = 0.4798`, `perplexity = 3.8877` (`test_tokens = 7729`).
- **Subword n-gram baseline (`target = surface_ending_bucket`, `seed=42`):** `accuracy = 0.4768`, `perplexity = 4.7497` (`test_tokens = 7729`).
- **Held-out `masked_suffix` reference (`seed=42`):** `accuracy = 0.4742` (`majority = 0.2225`), `perplexity = 5.1990` (`k5_backoff_used = 4223`).
- **Held-out `next_class` reference (`seed=42`):** `accuracy = 0.7619` (`majority = 0.5007`), `perplexity = 1.5747`.
- **Test suite status:** All `34 / 34` unit tests pass (`python3 -m unittest discover -s tests -p "test_*.py" -v`).

## 3. Exact CLI Reproduction Commands

```bash
cd /Users/kalpeshhirani/Downloads/Voynich_Project-main

# Run full unit test suite
python3 -m unittest discover -s tests -p "test_*.py" -v

# Run held-out evaluation CLI
python3 -m src.voynich_heldout_eval --seed 42

# Run v8 character and subword n-gram baselines on the same split
python3 -m src.voynich_ngram_baselines --seed 42

## 4. v9 Cross-Register Allograph Twins (`src/voynich_allograph_twins.py` & `--v9`)
`find_allograph_twins` compares stems across `REG_A_HERBAL_PHARMA` and `REG_B_BIO_RECIPES` (`min_stem_freq=8`, 1-edit distance, context cosine `>= 0.88`), finding **12** cross-register twins on `data/ZL_ivtff_2b.txt` led by `or` <-> `qor` (`0.9772`), `sy` <-> `ky` (`0.9734`), and `or` <-> `dor` (`0.9705`), accessible via `python3 -m src.run_corpus_report --v9`.

## 5. v10 Line-Boundary Grammatical Polarity (`src/voynich_line_boundary_grammar.py` & `--v10`)
`analyze_line_boundary_polarity` evaluates four positional slots (`P0_INIT`, `LINE_INIT`, `MEDIAL`, `LINE_FINAL`) across initial character groups, surface ending buckets, token classes, and syntax chunks on `data/ZL_ivtff_2b.txt` without merging surface variants or applying forced glosses, confirming strong `P0_INIT` `p-` onset enrichment (`> 40.0x` vs. `MEDIAL`), `LINE_FINAL` `qo-` suppression (`< 0.70x` vs. `MEDIAL`), `-dy` closure enrichment, and higher `CORE_RUN` chunk share in `MEDIAL` than `LINE_FINAL`, accessible via `python3 -m src.run_corpus_report --v10`.

## 6. v11 Position-Aware Suffix Prediction (`src/voynich_position_suffix_model.py` & `--v11`)
`evaluate_position_aware_backoff` conditions `k5` on the four-slot line-boundary label (`P0_INIT`, `LINE_INIT`, `MEDIAL`, `LINE_FINAL`) before backing off to `kp` and `k4` on stratified held-out folios (`seed=42`, `min_line_len=3`), achieving `0.5737` accuracy (`perplexity = 4.3941`) vs. `0.5702` baseline (`+0.0035` delta) across `7,471` test tokens without merging surface variants or applying forced glosses.

## 7. v12 Single-Folio Chunk & Boundary Inspector (`src/voynich_folio_inspector.py` & `--folio`)
`inspect_folio_lines` and `format_folio_inspection` provide a JSON-serializable single-folio inspector pairing syntactic chunks (`chunk_tokens`) with four-slot boundary labels (`P0_INIT`, `LINE_INIT`, `MEDIAL`, `LINE_FINAL`), unmerged surface stems (`_extract_surface_stem`), and surface ending buckets (`surface_ending_bucket`) via `--folio` and `--folio-max-lines` in `src/run_corpus_report.py`.
