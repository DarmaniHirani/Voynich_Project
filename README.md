[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24424966.svg)](https://doi.org/10.5281/zenodo.24424966)

# Voynich Manuscript Paleographic & FVSM Analysis Engine

## Citation

If you use this repository or the Fixed Vector Shorthand Model (FVSM) analysis pipeline in your research, please cite it using the Zenodo DOI:

* **Latest Version (Concept DOI):** `10.5281/zenodo.24424966`
* **Version 1.0.7:** `10.5281/zenodo.24424967`

```bibtex
@software{hirani_2026_voynich_fvsm,
  author       = {Hirani, Darmani},
  title        = {Voynich Manuscript Paleographic \& FVSM Analysis Engine},
  year         = 2026,
  publisher    = {Zenodo},
  version      = {1.0.7},
  doi          = {10.5281/zenodo.24424967}
}

```

## Quick Start

~~~bash
git clone https://github.com/DarmaniHirani/Voynich_Project.git
cd Voynich_Project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
~~~

Run the main pipeline or engine verification tests:

~~~bash
python3 src/main_pipeline.py
python3 src/test_fvsm_engine.py
~~~

## Key Modules (`src/`)

- **Pipeline & Decipherment:** `main_pipeline.py`, `fvsm_full_decipherer.py`, `fvsm_full_automator.py`, `fvsm_codex_batch_engine.py`, `vectorized_engine.py`
- **Validation & Controls:** `test_fvsm_engine.py`, `verify_robustness.py`, `monte_carlo_test.py`, `adversarial_control_test.py`, `eva_validation_test.py`, `kfold_validation_test.py`
- **Visual Dashboards & Notes:** `fvsm_codex_master_dashboard.html`, `fvsm_matrix_dashboard.html`, `codex_research_log.md`

## Verification Baseline (`v1.0.8`)

- **Lexicon & EVA Coverage:** 183 stems across 7 domains; **69.71%** (748/1,073) token coverage across 171 cleaned lines in `data/voynich_eva_full.txt`.
- **Transition Significance:** **100.00%** full-corpus compliance vs. **77.76%** shuffled mean (`p < 0.001`, 0/1,000 ties) and **99.78%** 5-fold out-of-sample match vs. **77.61%** shuffled mean (`p < 0.001`).

## Verification Baseline (`v1.0.9`)

- **Lexicon & Corpus Cleanup:** 205 mapped EVA stems in `data/fvsm_master_lexicon.json`; 47 embedded report/sector header lines commented out in `data/voynich_eva_full.txt`; 6 morphological class tags added to `CLASS_LABELS` in `src/eva_validation_test.py`.
- **EVA Coverage & Transition Significance:** **98.18%** (864/880) active token coverage with **100.00%** real transition compliance (`p = 0.00000` across full corpus, 5-fold cross-validation, adversarial control, and 1,000-run Monte Carlo tests; remaining 16 tokens are gloss/translation descriptors: `STREAM`, `SOLAR`, `POSITION`).
- **Broader Audits:** **100.0%** compliance across `full_manuscript_audit` (19/19 lines) and **100.00%** compliance across `expanded_corpus_audit` (144 tokens, 19 lines, 0 syntax collisions).
