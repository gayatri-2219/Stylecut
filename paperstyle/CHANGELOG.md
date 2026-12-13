# Revision Changelog (`paperstyle/main.tex` & Codebase)

Backup prior to all edits: `backups/pre_revision_20261212/` (`paperstyle/`, `stylecut/`, `run_experiment.py`, `tune.py`, `results/`).

## A. Scientific Fixes

| ID | File / Section | Status | Summary of Change |
|----|----------------|--------|-------------------|
| A1 | `paperstyle/main.tex` — Title, Abstract, Sec. I, Sec. IV-A, Sec. VI | done | Clarified that target styles are synthetic annotations anchored to linguistic and breath-pause boundaries (with $w_{\text{pause}}=2.0$ structural advantage) rather than native creator edits; updated title and abstract to say "Annotated Editing Styles". |
| A2 | `paperstyle/main.tex` — Sec. V, new Table `tab:perstyle` | done | Replaced erroneous overall B1 quote (`0.751`, `0.139`) in the `calm_narrative` discussion with verified per-style values (`0.629` Cut F1, `0.166` Pacing RMSE for B1; `0.455`, `0.233` for StyleCut); added full per-style table across all 5 methods and 3 styles ($n=8$ each). |
| A3 | `paperstyle/main.tex` — Abstract, Sec. III-E, Sec. V, Sec. VI | done | Explained honestly that StyleCut (`0.215`/`0.211`) trails B1 (`0.139`) and B2 (`0.184`) on Pacing RMSE because the 6-bin pacing profile $p$ is excluded from DP cut selection and reserved for evaluation. |
| A4 | `stylecut/select_cuts.py`, `tune.py`, `data/weights.json`, `results/`, `paperstyle/main.tex` — Sec. III-E, IV-A, V, VI, VII, `fig3_results_charts.png` | done | Implemented per-cut insertion penalty $\lambda_{\text{ins}} = w_{\text{ins}}\mu_d$ on interior cut transitions ($i < N$) in `select_cuts.select`; tuned on `clip01`--`clip04` ONLY via `tune.py` (`w_style=1.0, w_ins=0.3`, train Cut F1 `0.614 -> 0.624`); reran `run_experiment.py` on 24 held-out pairs; reported updated numbers honestly (mild cut reduction on `calm_narrative` `7.63 -> 7.38`, Pacing RMSE `0.219 -> 0.215`, held-out Cut F1 `0.575 -> 0.568`; stronger rate control left to Future Work). |
| A5 | `paperstyle/main.tex` — Sec. III-E (Eqs. 1--2) | done | Added exact formal cue score and DP recurrence matching `stylecut/select_cuts.py` verbatim, including Gaussian shot-length term with $\tilde{\sigma}_d=\max(\sigma_d, 0.3)$, bounds $d_{\min}=\max(0.4, \mu_d-\kappa\tilde{\sigma}_d)$ and $d_{\max}=\mu_d+\kappa\tilde{\sigma}_d$ ($\kappa \in \{1.5, 2.5, 3.5, 99\}$), and $\lambda_{\text{ins}}=w_{\text{ins}}\mu_d\mathbf{1}[i<N]$. |
| A6 | `paperstyle/main.tex` — Abstract, Sec. IV-C, Sec. V, Table `tab:user`, Sec. VI, Sec. VII | done | Added exact two-sided binomial sign tests (excluding ties), Wilcoxon signed-rank tests, and 10,000-resample 95% bootstrap CIs on `results/study_responses.csv` ($N=60$); noted repeated-measures non-independence (5 participants, 12 pairs each) so results are treated as indicative; stated explicitly in Abstract, Results, and Conclusion that StyleCut loses to B1 (`Silence removal`) on preference (`15.8%` vs. `63.2%`, sign $p=0.035$) and watchability (`3.26` vs. `3.63`); noted videos watched predated `w_ins` tuning. |
| A7 | `run_experiment.py`, `paperstyle/main.tex` — Sec. IV-B, Sec. V | done | Audited `run_experiment.py` lines 24--32 and 43: confirmed identical baseline Caption err (`173.111` ms), Transition JSD (`0.354`), and RTF (`0.102`) are legitimate (shared `DEFAULT_CAPTION`, hard-cut-only transitions, shared signal preprocessing); added explicit explanation in Sec. IV-B and Sec. V. |
| A8 | `paperstyle/main.tex` — Abstract, Sec. V, Sec. VII | done | Reframed Results to lead with StyleCut's strengths (`0.000` in-word rate, `139.375` ms caption error, `0.015` transition JSD), stated plainly that B1 wins on raw Cut F1 (`0.751`) and Pacing RMSE (`0.139`), and removed the `"7x"` claim. |

## B. Experiments & Reproducibility

| ID | File / Section | Status | Summary of Change |
|----|----------------|--------|-------------------|
| B1 | `paperstyle/main.tex` — Sec. V, new Table `tab:ablation` | done | Ran leave-one-cue-out and no-style/no-penalty ablations on the 24 held-out clip-style pairs; reported Cut F1 overall and per style (`w/o pause` drops `0.568 -> 0.410`; `w/o onset` `0.559`; `w/o style` `0.574`). |
| B2 | `eval_prompts.py`, `results/prompt_eval.json`, `paperstyle/main.tex` — Sec. V (`Prompt branch`) | done | Executed logged 8-prompt Ollama `qwen2.5:1.5b` batch (`8/8` valid JSON on first try, `0/8` default fallbacks, mean `5.82` s/prompt) saved to `results/prompt_eval.json`; also reported measured-vs-prompt parameter errors across all 3 saved `data/prompt_fingerprints/*.json` (`fast_jump` / `calm_narrative` few-shot overlap vs. unseen `balanced_creator`). |
| B3 | `paperstyle/main.tex` — Sec. II-B | done | Added explicit sentence explaining why Frey et al. `[b7]` is not empirically compared (multi-camera script alignment without released weights, short-form captions, or text prompts). |
| B4 | `paperstyle/main.tex` — Sec. IV-C | done | Added reproducibility statement linking directly to `https://github.com/gayatri-2219/Stylecut`. |

## C. References and Consistency

| ID | File / Section | Status | Summary of Change |
|----|----------------|--------|-------------------|
| C1 | `paperstyle/main.tex` — Table `tab:fp` | done | Added missing `\tau_p` (Target pause length, seconds) row so Table I matches the seven components in Sec. III-C. |
| C2 | `paperstyle/main.tex` — Bibliography | done | Removed uncited LSTM/BiRNN/Transformer entries (`b21`--`b23`) and renumbered J. Lin (1991) JSD from `b24` to `b25` (updating `\cite{b25}`). |
| C3 | `paperstyle/main.tex` — Sec. II-C, III-B, Bibliography | done | Replaced Horn & Schunck (`1981`) with verified Farneb\"ack (`2003`, SCIA, LNCS vol. 2749, pp. 363--370, doi `10.1007/3-540-45103-X_50`) optical flow in `\bibitem{b18}` and cited `\cite{b18}` in text. |
| C4 | `paperstyle/main.tex` — Sec. II-C, III-A, III-B, III-D, III-G, Bibliography | done | Added and cited PySceneDetect (`b21`), verified YIN (`b22`, *J. Acoust. Soc. Am.*, vol. 111, no. 4, pp. 1917--1930, 2002, doi `10.1121/1.1458024`), FFmpeg (`b23`), and Qwen2.5 (`b24`, `arXiv:2412.15115`, 2024). Zero `[TODO]` placeholders remain. |
| C5 | `paperstyle/main.tex` — Full manuscript & Bibliography | done | Fixed `[1]` typo to `\cite{b1}` and verified via regex audit: `25` `\cite` keys and `25` `\bibitem` entries match 1-to-1 with zero dangling or uncited keys. |
| C6 | `paperstyle/main.tex` — Title, Author Block & Template Alignment | done | Aligned manuscript with `IEEE-conference-template-062824.tex`: `\documentclass[conference]{IEEEtran}`, math-free Abstract, `\eqref{eq:dp}`, `\section*{Acknowledgment}`, `\begin{thebibliography}{00}`, official `\IEEEauthorblockN`/`\IEEEauthorblockA` (3+2 layout: Row 1 = Gayatri Sondekar, Debasmita Datta, Sahil Jadhav; Row 2 = Rohit Shinde, Kushal Choudhary), tightened title onto 2 balanced lines with no orphan `"Prompts"`, and fit cleanly within **6 pages** with 0 overfull boxes. |
| C7 | `paperstyle/fig1_architecture.png`, Table `tab:fp` | done | Regenerated `fig1_architecture.png` with rendered Unicode Greek symbols and subscripts `(r, \mu_d, \sigma_d, \tau_p, p, e, c, \pi)` and verified via visual inspection; verified Table I math symbols. |

## D. Copy-Edits & Visual Consistency

| ID | File / Section | Status | Summary of Change |
|----|----------------|--------|-------------------|
| D | `paperstyle/main.tex`, `fig2_timeline_example.png`, `fig3_results_charts.png` | done | Fixed `Youtube` -> `YouTube`, `promotion, So` -> `promotion, so`, `flim ... stuided[1].Beginners who wants` -> `film ... studied~\cite{b1}. Beginners who want`, `typically has to` -> `typically have to`, `\tau_p.To match` -> `\tau_p$. To match`, `\pi ,transitions` -> `\pi$, transitions`, `cap-\nturing` -> `capturing`, broken sentence in Sec. II-C, curly apostrophes (`\u2019`/`\u2018`) to ASCII `'`, and standardized style names (`\texttt{fast\_jump}`, `\texttt{balanced\_creator}`, `\texttt{calm\_narrative}`) across text, tables, and regenerated `fig3_results_charts.png`. |
