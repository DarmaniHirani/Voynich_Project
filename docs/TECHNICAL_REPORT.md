# Technical Report: Structural Grammar, Paradigm Backoff, and Cross-Section Anchors (`v1`–`v7`)

## 1. Non-Destructive Empirical Principles
- **Baseline integrity:** Raw IVTFF/EVA inputs (`data/ZL_ivtff_2b.txt`, `data/voynich_eva_full.txt`), baseline EVA slices, and legacy scripts (`src/test_raw_eva.py`, `src/preview_splits.py`, `src/decode_candidates.py`) remain untouched.
- **No forced glosses or collapsed variants:** Surface spellings and endings remain unmerged without speculative semantic glosses.

## 2. Corpus Scope & Stratified `80/20` Folio Evaluation
- Five primary IVTFF section ranges are tracked in `src/run_corpus_report.py`: `HERBAL_F1R_F25V`, `BIOLOGICAL_F75R_F84V`, `RECIPES_F103R_F116V`, `ASTRONOMICAL_F67R_F73V`, and `PHARMACEUTICAL_F88R_F102V`.
- Held-out evaluation uses a reproducible stratified `80/20` folio split (`seed=42`) where training folios alone supply stem paradigm clusters (`k5 -> kp -> k4`) with support thresholds (`min_k5_support=3`, `min_kp_support=3`).

## 3. Summary of Evaluation & Ablation Benchmarks
- **Paradigm backoff (`k5 -> kp -> k4`):** Reaches `0.5702` held-out suffix accuracy and `4.4308` perplexity on the `80/20` folio split (`seed=42`), outperforming `k5 -> k4` (`0.4742` accuracy, `5.1990` perplexity) and the shuffled-paradigm control (`0.4667` accuracy, `5.2854` perplexity).
- **Null baseline:** Within-line permutation tests preserve line token multisets while establishing structural significance against randomized word ordering.
- **Cross-section & co-occurrence anchors (`v6`–`v7`):** Tracks Zodiac sequence continuity across `f67r–f73v` (`26` folios, `25` transitions, `131` repeated stems), Herbal `@P0` opener links (`36` stems: `15` reappearing, `21` unlinked), and co-occurrences of the `15` linked stems across Pharmaceutical (`f88r–f102v`) and Recipes (`f103r–f116v`).

## 4. Reproduction Commands
```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
python3 -m src.run_corpus_report --v6 --json-out /tmp/voynich_v6_report.json

