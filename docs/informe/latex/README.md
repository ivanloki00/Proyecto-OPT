# Tables and figures for the IEEE report

Everything in `tables/` and `figures/` is generated from the real results. Do not edit it by hand: regenerate it instead.

```bash
python docs/informe/latex/convergence.py   # optional, ~12 min: curves for fig_convergence (data/convergence.json)
python docs/informe/latex/make_assets.py   # tables/*.tex, figures/*.pdf and figures/*.tex
python docs/informe/latex/make_assets_es.py   # Spanish copies in tables/es/ and figures/es/ (for main_es.tex)
```

`main_es.tex` is a Spanish translation of `main.tex` with the same content, for the team. The submitted report is the English one: any change to `main.tex` has to be copied to `main_es.tex` too.

**Sources:**

- `instances/*.json`
- `src/milp.py`: the model is built to count variables and constraints.
- `experimentos/resultados_benchmark.jsonl`: 343 runs of 120 s.
- `experimentos/resultados_sensibilidad.jsonl`
- `data/convergence.json`

**Scoring rules:**

- Infeasible, no solution or timeout counts as ∞.
- Mean rank follows Derrac et al. (2011): it is computed per instance, with run time as the tie-breaker.
- Friedman test, plus Wilcoxon signed-rank with Holm correction.

## How to use them in the `.tex`

Preamble: `\usepackage{amsmath,booktabs,graphicx}`. The `.tex` file must sit in this folder, or you must adjust the paths.

```latex
\input{tables/tab_instances}      % table*  instances + MILP size        -> \ref{tab:instances}
\input{tables/tab_notation}       % table   sets, parameters, variables   -> \ref{tab:notation}
\input{tables/tab_milp_solvers}   % table   SCIP vs CBC vs HiGHS          -> \ref{tab:solvers}
\input{tables/tab_metaheuristics} % table   VNS vs LS vs GA vs RS         -> \ref{tab:metaheuristics}
\input{tables/tab_tests}          % table   Friedman / Wilcoxon-Holm      -> \ref{tab:tests}
\input{tables/tab_sensitivity}    % table   cand_size and swap_probability -> \ref{tab:sensitivity}

\input{figures/fig_neighbourhoods} % figure*  the 4 moves                 -> \ref{fig:neighbourhoods}
\input{figures/fig_rpd}            % figure*  RPD per instance            -> \ref{fig:rpd}
\input{figures/fig_penalties}      % figure   VNS penalty composition     -> \ref{fig:penalties}
\input{figures/fig_convergence}    % figure   convergence on 01 and 06    -> \ref{fig:convergence}
```

Each figure's `.tex` file already contains its caption and label.

## Building the PDFs

The compiled reports are `docs/informe/informe_IEEE.pdf` (submitted, English) and `docs/informe/informe_IEEE_es.pdf` (Spanish copy). Rebuild them from this folder with:

```bash
latexmk -pdf -outdir=<build folder> main.tex
latexmk -pdf -outdir=<build folder> main_es.tex
```

TinyTeX needs `ieeetran`, `courier`, `babel-spanish` and `hyphen-spanish`. With TeX Live 2025 the normal mirrors already serve 2026, so install them from the frozen archive:
`tlmgr --repository https://ftp.math.utah.edu/pub/tex/historic/systems/texlive/2025/tlnet-final install ieeetran courier babel-spanish hyphen-spanish`.
Both versions compile with no errors, no undefined references and no overfull boxes (English 7 pages, Spanish 8; the limit is 10).

## What each one shows (for writing the text)

| Element | Key reading |
|---|---|
| `tab_instances` | Instances 06 and 07 have about twice the variables and constraints of 01–05. That comes from the unwanted patterns: 400 against 98, so 8 per nurse against 2, and each occurrence needs an AND indicator. They have no day-off or shift-off requests at all, and few head nurses (4 and 2), so the DH shift is a bottleneck. Instances 01–05 share the same characteristics and differ only in the details of the data. |
| `tab_milp_solvers` | All three solvers prove the optimum of 01–05. On 06 and 07 none proves it in 120 s. CBC is clearly the best there (190 and 315, against 530/486 for SCIP and 670/642 for HiGHS). SCIP exceeded the time limit on one run of 06. Friedman finds no significant difference (n = 7), so the choice of CBC rests on its robustness on the large instances. |
| `tab_metaheuristics` | VNS-Tabu is the best metaheuristic on all 7 instances (mean rank 1.00). On 01–05 it stays within 1.5 % of the MILP optimum (mean values). On 06 and 07 it beats the MILP by a wide margin (35 vs 190; 67 vs 315). |
| `tab_tests` | VNS beats LS, GA and RS with Holm-adjusted p ≈ 10⁻¹². VNS vs MILP is not significant (p = 0.94): each one wins on a different type of instance. |
| `tab_sensitivity` | `cand_size = 200` gives the lowest mean on both instances. Friedman is significant for VNS (p = 0.016, n = 6), and the effect is mostly on 06 (31 vs 39–40). For LS, p = 0.070 is not significant, though 0.50 is the best mean. Limitation to state: only 3 runs on 2 instances, and only one factor per algorithm. |
| `fig_rpd` | VNS is the most stable (narrow boxes). GA and RS stay at 150–3000 % from the best. |
| `fig_penalties` | Demand (S1) and assignments (S2) make up most of the penalty in 01–05. Days off (S8) matters too. |
| `fig_convergence` | On 06, VNS goes below what the MILP reaches in 120 s (190) after only 1.6 s, while LS needs 31 s. After that, VNS keeps improving slowly, ending at 36 against 82 for LS. GA barely improves on its random population. One run per method: this is illustrative, not statistical. |
