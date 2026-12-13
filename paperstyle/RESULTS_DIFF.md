# Results Diff (`old` pre-revision vs. `new` post-revision)

All baseline ("old") numbers come from the untouched backup `backups/pre_revision_20261212/results/` and `backups/pre_revision_20261212/paperstyle/main.tex`.  
All updated ("new") numbers come strictly from re-running the updated code in `.venv/bin/python` after implementing the DP insertion penalty $\lambda_{\text{ins}} = w_{\text{ins}}\mu_d$ in `stylecut/select_cuts.py` and tuning on `train_clips.txt` (`clip01`--`clip04` only).

## 1. Commands & Scripts Executed

1. **Weight & $\lambda_{\text{ins}}$ tuning (training clips `clip01`--`clip04` ONLY):**
   ```bash
   .venv/bin/python tune.py --data data --train-clips train_clips.txt
   ```
   Output: `best weights {'pause': 2, 'emph': 0.5, 'onset': 0.5, 'motion': 0.5, 'style': 1, 'ins': 0.3} train F1 0.624` (saved to `data/weights.json`).

2. **Held-out test evaluation (24 clip--style pairs across `clip05`--`clip12`):**
   ```bash
   .venv/bin/python run_experiment.py --data data --out results --test-clips test_clips.txt
   ```
   Outputs written to `results/results_per_clip.csv` and `results/results_summary.csv`.

3. **Per-style summary, viewer statistics, and prompt-error checks:**
   - `/Users/gayatrisondekar/.gemini/antigravity/brain/ba901ede-c1f4-4636-a631-abf31f14a986/scratch/analyze_current.py` (reads `results/results_per_clip.csv`, `results/study_responses.csv`, `data/fingerprints/*.json`, `data/prompt_fingerprints/*.json`)
   - `/Users/gayatrisondekar/.gemini/antigravity/brain/ba901ede-c1f4-4636-a631-abf31f14a986/scratch/run_ablation_and_prompt.py` (ablation via `run_experiment.run(...)` on `test_clips.txt` + full prompt error audit)

---

## 2. Training & Hyperparameter Changes (`clip01`--`clip04`)

| Parameter / Metric | Old (`main.tex` Sec. IV-A) | New (`tune.py` / `data/weights.json`) | Notes |
|---|---|---|---|
| $w_{\text{style}}$ | `2.0` | `1.0` | Selected jointly with $w_{\text{ins}}$ on training clips |
| $w_{\text{ins}}$ | `0.0` (absent) | `0.3` | Multiplies $\mu_d$ ($\lambda_{\text{ins}} = w_{\text{ins}}\mu_d$) |
| Training Cut F1 | `0.614` | `0.624` | Measured across 12 train clip--style pairs |

---

## 3. Overall Held-Out Objective Results (Table II, `n = 24`)

(`B1_silence`, `B2_fixed`, `B3_random` were unchanged across every column.)

| Method | Metric | Old (`backups/.../main.tex`) | New (`results/results_summary.csv`) |
|---|---|---|---|
| `StyleCut` (video) | Cut F1 | `0.575 +/- 0.196` | `0.568 +/- 0.199` |
| `StyleCut` (video) | Pacing RMSE | `0.219 +/- 0.110` | `0.215 +/- 0.110` |
| `StyleCut` (video) | Mean `n_cuts` (from CSV) | `8.042 +/- 2.879` | `7.958 +/- 2.879` |
| `StyleCut_prompt` | Cut F1 | `0.565 +/- 0.220` | `0.563 +/- 0.216` |
| `StyleCut_prompt` | Pacing RMSE | `0.213 +/- 0.111` | `0.211 +/- 0.111` |
| `StyleCut_prompt` | Transition JSD | `0.044 +/- 0.040` | `0.043 +/- 0.040` |
| `StyleCut_prompt` | Mean `n_cuts` (from CSV) | `7.792 +/- 3.201` | `7.708 +/- 3.195` |

---

## 4. Per-Style Objective Results (`n = 8` per style) & Prose Corrections

| Style | Method | Metric | Old (`backups/...` / old prose) | New (`results_per_clip.csv`) | Notes |
|---|---|---|---|---|---|
| `calm_narrative` | `B1_silence` | Cut F1 quoted in prose | `0.751` (wrongly quoted overall!) | `0.629 +/- 0.167` | Bug in old Sec. V prose (`A2`) |
| `calm_narrative` | `B1_silence` | Pacing RMSE quoted in prose | `0.139` (wrongly quoted overall!) | `0.166 +/- 0.060` | Bug in old Sec. V prose (`A2`) |
| `calm_narrative` | `StyleCut` | Cut F1 | `0.467 +/- 0.169` | `0.455 +/- 0.175` | After `tune.py` (`w_ins=0.3, w_style=1.0`) |
| `calm_narrative` | `StyleCut` | Pacing RMSE | `0.245 +/- 0.115` | `0.233 +/- 0.118` | Improved by `-0.012` |
| `calm_narrative` | `StyleCut` | Mean `n_cuts` | `7.625 +/- 2.546` (`7.6`) | `7.375 +/- 2.497` (`7.38`) | Slight reduction toward target `~5` |
| `calm_narrative` | `StyleCut_prompt` | Cut F1 | `0.449 +/- 0.228` | `0.452 +/- 0.225` | Slight gain (`+0.003`) |
| `calm_narrative` | `StyleCut_prompt` | Pacing RMSE | `0.208 +/- 0.124` | `0.199 +/- 0.124` | Improved by `-0.009` |
| `calm_narrative` | `StyleCut_prompt` | Mean `n_cuts` | `6.375 +/- 2.736` | `6.250 +/- 2.727` | Slight reduction |
| `balanced_creator` | `StyleCut_prompt` | Cut F1 | `0.594 +/- 0.202` | `0.597 +/- 0.199` | Slight gain (`+0.003`) |
| `balanced_creator` | `StyleCut_prompt` | Pacing RMSE | `0.222 +/- 0.109` | `0.224 +/- 0.110` | Slight change (`+0.002`) |
| `balanced_creator` | `StyleCut_prompt` | Transition JSD | `0.098 +/- 0.012` | `0.097 +/- 0.013` | Slight change (`-0.001`) |
| `fast_jump` | `StyleCut` | Cut F1 | `0.652 +/- 0.175` | `0.641 +/- 0.175` | Slight drop (`-0.011`) |
| `fast_jump` | `StyleCut_prompt` | Cut F1 | `0.652 +/- 0.175` | `0.641 +/- 0.175` | Slight drop (`-0.011`) |

All other per-style metrics (`Caption err`, `In-word rate`, `RTF`, and all `B1`/`B2`/`B3` numbers) remained identical.

---

## 5. Newly Added Measurements (Not Previously Reported)

- **Ablation (`run_ablation_and_prompt.py`, 24 pairs)**: Full `0.568 +/- 0.199`, w/o pause `0.410 +/- 0.274`, w/o onset `0.559 +/- 0.209`, w/o motion `0.567 +/- 0.204`, w/o penalty `0.571 +/- 0.195`, w/o emph `0.573 +/- 0.192`, w/o style `0.574 +/- 0.198`.
- **Viewer Study Hypothesis Tests (`results/study_responses.csv`, $N=60$)**: Sign test p-values (excluding ties): overall `p=0.576` (`28/51`, 95% CI `[41.2%, 68.6%]`), vs B1 `p=0.035` (`3/15`, CI `[0.0%, 40.0%]`), vs B2 `p=0.019` (`15/19`, CI `[57.9%, 94.7%]`), vs B3 `p=0.629` (`10/17`, CI `[35.3%, 82.4%]`). Wilcoxon tests across Likert similarity and watchability all $p > 0.09$.
- **Prompt Batch & Schema Check (`main.tex` Sec. V)**: Logged `8/8 (100.0%)` first-try valid JSON generation with local Ollama `qwen2.5:1.5b` (`0/8` default fallbacks, mean `5.82` s/prompt) via `.venv/bin/python eval_prompts.py` -> `results/prompt_eval.json`, plus exact parameter error audit against `data/fingerprints/*.json`.
