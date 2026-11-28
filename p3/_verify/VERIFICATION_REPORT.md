# CF2026 Project 3 — Independent Verification (Red Team) Report

- Verifier: independent red-team subagent (`verifier`), working only under `p3/_verify/`.
- Machine: Windows, `C:\ProgramData\Anaconda3\python.exe` (Python 3.13.9, pandas 2.3.3, numpy 2.3.5, scipy 1.16.3, statsmodels 0.14.5). `pypdf` not installed → PDF verified with a dependency-free parser.
- Audit window: 2026-11-28 ~18:18–18:46 (Asia/Shanghai).
- **No deliverable file was modified** by the verifier. All scratch code/outputs are in `p3/_verify/`.

## Verdict

**PASS (with 1 minor documentation error and a disclosed implementation-bug fix).**

One material defect was found during the audit and **has been fixed and re-verified**: `fama_macbeth.csv` (and `summary.json`, `run_full.log`, PDF) were not reproducible from the shipped code/data — delivered `B_plus_controls` had 905 days / zB coef 0.0025275 / NW t 2.7007, whereas independent recomputation gave 920 days / 0.0028667 / 2.6305. Root cause (confirmed by the owner): `quantlab.research.factor_panel` computed `vol20` **after** the turnover `DataFrame.merge` (which resets the index), so the pre-merge `returns` Series was grouped by the post-merge `asset` column → silent asset misalignment; ~15 tail dates had `z_vol20` NaN. The owner fixed it (vol20 now computed pre-merge), re-ran the full pipeline (436 s), regenerated all CSVs/summary/PDF/zip at 18:37–18:39, and disclosed the post-freeze correction in `docs/FREEZE.md` §10 and `docs/EXPERIMENT_LOG.md` §8. **Re-verification after the fix: item 5 PASSES exactly** (920 days; coef diff 1.1e-17; NW-t diff 0).

Every other check below passes. The only remaining numeric inconsistency is one sentence of per-year NW t values in `docs/EXPERIMENT_LOG.md` §6 (minor, does not affect any headline claim).

## Check table

| # | Check | Expected | Observed (independent) | Result |
|---|---|---|---|---|
| 1a | Price rows | 18,900 | 18,900 (20 codes × 945 dates; every code 945; 0 dup keys) | **PASS** |
| 1b | `daily_basic` rows / keys | 18,900; keys match 100% | 18,900; 0 dup; key sets exactly equal (**100.00%**) | **PASS** |
| 1c | `turnover_rate_f` | positive, no null | 0 nulls; min 0.071, max 28.7636; all > 0 | **PASS** |
| 1d | SHA256 of `daily_basic.csv` vs metadata | equal | `44b595f6c35f1849804824ae20de58afe07d00ffd5a0be25690fc26e35b161ca` = metadata | **PASS** |
| 2 | tol20 = −mean(turnover_rate_f[t−19..t]); reversal5 = −(C_adj[t]/C_adj[t−5]−1) at 3 random points vs `factor_panel_sample.csv`, tol 1e-9 | max diff < 1e-9 | points (002142.SZ 2023-03-24, 000858.SZ 2026-01-14, 300059.SZ 2023-05-22); windows 20 obs incl. t; **max abs diff 4.44e-16** | **PASS** |
| 3a | No look-ahead: ×3 all price/turnover rows after 2024-06-28, rebuild via `quantlab.research.factor_panel`, compare all 14 factors on/before cutoff | max diff < 1e-10 | 7,180 rows compared; **max abs diff 0.0 for every factor** (incl. tol20_resid, combo, toc5); perturbation verified effective after cutoff (tol20 maxdiff 25.55) | **PASS** |
| 3b | Label fwd5 = close_adj[t+5]/close_adj[t]−1 | equal | max abs diff **5.4e-16**; `close_adj` in sample matches raw-snapshot construction (2.3e-13) | **PASS** |
| 4a | Independent daily cross-sectional Rank IC from `factor_panel_sample.csv` vs `ic_daily.csv` (common sample, min 6 assets) | daily means within 1e-8 | 921/921 dates matched per variant; max per-date diff **1.1e-16**; A/B/C mean Rank IC: **A −0.006943, B 0.083899, C 0.045256** | **PASS** |
| 4b | Independent 5-group Q5−Q1 from sample CSV vs `groups.csv` (min 10 assets) | within 1e-8 | 4,605 (date,group) rows per variant; max diff **1.5e-16**; Q5−Q1 **A −0.0828%, B 0.4073%, C 0.1709%** | **PASS** |
| 5 | Independent Fama-MacBeth `fwd5 ~ 1+zB+z_log_size+z_vol20+zMom` (own winsorise+z, own NW lag 5) vs `fama_macbeth.csv` spec `B_plus_controls` (coef tol 1e-6, t tol 0.05) | match | **920 vs 920 days; zB coef 0.002866664 vs 0.002866664 (Δ1.1e-17); NW t 2.630521 vs 2.630521 (Δ0.0)**; z_log_size −0.001115898/−1.864442; z_vol20 0.000366298/0.350182; zMom 0.000555081/0.713403; const 0.000885847/0.498613 — all within tol | **PASS** (after fix; see §"Historical finding") |
| 5b | Independent A/B/C FM specs | cross-check | A_plus_B_plus_controls zB 0.002608 / NW t **2.4141** (920 d); B_only 1.9340; B_plus_lowvol 2.3602; A_plus_B 1.8157 — match CSV/summary | **PASS** |
| 6a | Backtest arithmetic from `nav_abc.csv` vs `abc_metrics.csv`, relative tol 1e-6 | match | A: total −0.358093, annual −0.113765, vol 0.226829, Sharpe −0.419011, MDD 0.425357 (max rel diff 1.6e-14) | **PASS** |
| 6b | same for B | match | total 0.637857, annual 0.143868, vol 0.159863, Sharpe **0.919749**, MDD **0.142074** (max rel diff 3.3e-15) | **PASS** |
| 6c | same for C | match | total −0.171789, annual −0.050054, vol 0.183035, Sharpe −0.189155, MDD 0.350111 (max rel diff 3.1e-14) | **PASS** |
| 6d | B turnover ≪ A/C | much lower | B **3.49%**/day vs A 29.22%, C 25.87% (8.4× / 7.4× lower); nav rows 926, 2023-02-06..2026-11-27 | **PASS** |
| 7a | Headline claims: Rank IC 0.0839 (NW t 4.03), holdout 0.0747 (t 2.28), Q5−Q1 0.41%, annual 14.4%, Sharpe 0.92, MDD 14.2%, corr −0.068, residual 0.0773 (t 4.14), FM t 2.41 (B+controls 2.63; B-only 1.93; +lowvol 2.36) | match summary/CSVs | all verified: 0.083899/4.0309; 0.074699/2.2828; 0.004073; 0.143868; 0.919749; 0.142074; −0.068256; 0.077270/4.1357; 2.4141/2.6305/1.9340/2.3602 | **PASS** |
| 7b | Other doc claims (A row, C row, cost 15.5/14.4/12.5%, state 0.071/0.094, size NW t 2.7–3.4, window holdout, yearly corr −0.097/−0.050/−0.025/−0.109, costs 228,862/43,806/243,295, freeze/holdout candidate tables) | match | 162 automated claim checks: 160 pass (2 are only rounding: 14.39%→"14.4%", 14.21%→"14.2%"); FREEZE dev table (13 candidates + A/B/C) reproduces `dev_screening.json` exactly; EXPERIMENT_LOG dev/holdout tables reproduce `candidate_log.csv` exactly (incl. refreshed C10 0.0234/t=1.14 dev, 0.0719/t=3.81 holdout) | **PASS** |
| 7c | cross-artifact consistency summary.json ↔ CSVs | match | 125/125 checks pass (abc metrics to 1e-9, IC/quintiles to 1e-12, all FM terms/days/avg_r2) | **PASS** |
| 7d | EXPERIMENT_LOG §6 sentence "分年 … 2024 t=1.19、2025 t=0.72、2026 t=3.38" (Rank IC NW t) | 1.89 / 0.50 / 2.88 | Rank IC values 0.1127/0.0747/0.0213/0.1356 are correct, but the t's mix methods: 2025 0.72 and 2026 3.38 are the **Pearson-IC** NW t's, 2023 3.54 is the Rank-IC NW t, 2024 1.19 matches neither (rank 1.89, IC 1.04). PDF p.11 table is correct (labeled "IC NW t": 1.91/1.04/0.72/3.38) | **FAIL (minor, doc-only)** |
| 8a | PDF validity | valid | starts `%PDF-1.4`, ends `%%EOF`, 429,771 bytes, decompresses cleanly | **PASS** |
| 8b | Page count 15 | 15 | **15** `/Type /Page` objects, page tree `/Kids` order verified `[11,15,…,67]` | **PASS** |
| 8c | No traceback text | none | "Traceback" appears 0× in raw PDF and 0× in 618 decompressed content streams; metadata only `Creator: Matplotlib v3.10.6`, `Producer: Matplotlib pdf backend v3.10.6` | **PASS** |
| 8d | Page 1 mentions 0.0839 and 0.0747 | yes | both present on page 1, plus `NW t=4.03`, `NW t=2.28`, `FM NW t=2.41`; "2.63" on p.10, "0.0234" on p.14. (CJK text is glyph-encoded — only ASCII numerics were extractable; numeric spot-check satisfied) | **PASS** |
| 9a | ZIP structure | MANIFEST present | 56 entries = 55 files + `MANIFEST.json` (built 2026-11-28T10:39:27Z); manifest path set == zip path set exactly | **PASS** |
| 9b | Every MANIFEST sha256 / byte size | all match | 55/55 SHA-256 and byte sizes verified; **0 mismatches** | **PASS** |
| 9c | Forbidden content | none | no `.streamlit/secrets.toml` (only `.streamlit/config.toml` = `headless=true`, `gatherUsageStats=false`, 61 B, no token); no `run_full.log`, no `dev_screening.json`, no `_eda_`; regex scan found no `token = "<credential>"` assignment | **PASS** |
| 9d | Required files present | all | run.py, quantlab/{data,research,compare,checks,report,__init__}.py, docs/FREEZE.md, docs/HYPOTHESIS_CARD.md, docs/FACTOR_CARD.md, output/summary.json, output/checks.json, output/research_report_p3.pdf, tests/test_p3.py — all present | **PASS** |
| 9e | ZIP freshness vs workspace | identical | all 55 zip entries hash-identical to current disk files (an earlier zip built 18:18:14 was stale for 8 files incl. docs/code; the 18:39:27 rebuild fixed it) | **PASS** |
| 10a | Freeze precedes holdout evaluation | yes | FREEZE.md/p3_frozen.json written 17:31:11; first full-run outputs 18:00:47; frozen `frozen_at_utc` 09:31:11Z; `phase=after_dev_screening_before_holdout`, `holdout_seen=false`, `change_log=[]`, **no holdout numbers** in frozen config | **PASS** |
| 10b | FREEZE dev numbers == dev-only results | equal | 13-candidate table + A/B/C table reproduce `dev_screening.json` exactly (all values, 4 dp); dev_screening contains only dev-interval fields (no holdout) | **PASS** |
| 10c | Main factor not switched / signs not flipped | no tuning | tol20 kept although C3/C4 higher in dev (0.0988/0.0920 vs 0.0929) **and** holdout (0.0804/0.0818 vs 0.0747); C6 sign not flipped after holdout sign reversal (+0.0340) — recorded as failure; 14-candidate set incl. failures preserved | **PASS** |
| 10d | Execution = t close signal → t+1 open fill → close mark | yes | controlled synthetic panel: holdings after each rebalance = **previous-day** top-N **24/24** (same-day 4/24); units paid = amount/**open** exactly (err 0.0) vs close (err 2,381); NAV marked at **close** (err 0.0); day 1 cash-only. Real panel: first rebalance 2023-02-07 holds exactly the 2023-02-06 top-5, 5×200,000 notional, units reconcile at open (err 0.0) | **PASS** |
| 10e | Post-freeze change registered | required by FREEZE §8 | FIX disclosed in FREEZE §10 + EXPERIMENT_LOG §8 with timestamp, cause, pre/post values, and explicit statement that the frozen dev table is preserved (C10 still 0.0543 in frozen §5, corrected 0.0234 in the log) → change-registration rule followed | **PASS** |
| 11 | `python -m unittest discover -s tests` | pass | **Ran 13 tests, OK, exit code 0** (55 s); includes new `ControlAlignmentTests` (vol20 vs independent rolling std; no NaNs after warm-up) | **PASS** |
| 12 | `app.py` parses; referenced files exist | yes | `ast.parse` OK (69,628 B); 18-entry OUTPUT_NAMES, seed/config/freeze/doc paths all exist; missing `data/raw/*` handled by `_stamp`'s `OSError` guard (no crash) | **PASS** |
| 13 | Post-fix panel audit (extra) | correct | after fix: `momentum20`, `reversal5`, `vol20`, `lowvol20`, `z_vol20`, `z_log_size`, `tol20_resid` all match independent recomputation with **max abs diff 0.0, 0 NaN-mismatch**; `vol20` NaNs only the 20-day warm-up (400 rows = 20 assets × 20 days); no other pre/post-merge misuse found (only remaining pre-merge Series use is `returns`/`by_asset`, now both used pre-merge; all post-merge groupings operate on post-merge columns) | **PASS** |

**Totals:** 35 audit rows → **34 PASS, 1 FAIL (minor doc-only)**, plus one material defect found and fixed/re-verified (item 5). No arithmetic, data, packaging, look-ahead, execution-timing, or reproducibility failures remain.

## Historical finding (important for the record)

Before the fix (audit taken 18:24, artifacts from 18:17):

- `output/fama_macbeth.csv` `B_plus_controls`: days **905** (expected 920), zB coef **0.0025275** (expected 0.0028667), NW t **2.7007** (expected 2.6305); `A_plus_B_plus_controls` zB t **2.6810** vs reproducible **2.4141**; `C_plus_controls` also affected.
- A_only, B_only, C_only, A_plus_B, B_plus_lowvol, correlation and residual diagnostics reproduced **exactly**, so the defect was isolated to columns computed from the misaligned `vol20` (z_vol20/zMom-dependent FM specs and `tol20_resid`).
- Root cause (owner-confirmed): `df.merge` resets the index; `returns.groupby(df["asset"])` after the merge silently mis-grouped assets. `research.py` was fixed at 18:29 (vol20 moved before the merge, with a comment), pipeline re-run, all artifacts regenerated 18:37–18:39.
- Re-verification after the fix: item 5 matches to ~1e-17; item 3 (look-ahead) still 0.0 max diff; A/B/C/nav/IC/groups unchanged; `tol20_resid` (C10) refreshed (dev 0.0543→0.0234, holdout 0.0690→0.0719) and disclosed.

## Material risks / recommendations

1. **Delivered vintage matters.** The pre-18:35 zip contained the buggy FM table. Current zip (18:39:27, 55 files, hashes verified) is the corrected one. Any further edit after 18:39 would invalidate this audit — re-run `_verify/v_core.py`, `v_claims.py`, `v_cross.py` and the zip check if artifacts change again.
2. **Doc-only error (should fix):** `docs/EXPERIMENT_LOG.md` §6 line 95 per-year "t" values mix Pearson-IC t and Rank-IC t and mis-state 2024 (1.19 should be 1.89 for Rank IC; 2025/2026 0.72/3.38 are the IC t's; 2023 3.54 is right). PDF p.11 is correct and clearly labeled; no conclusion changes (2025 is weak under both methods: rank t 0.50, IC t 0.72).
3. **Statistical fragility (disclosed by author, still the main research risk):** 20 fixed large-cap names (survivorship bias), 5-day overlapping labels, NW lag 5, only 5 holdings; the effect is time-unstable — 2025 near-zero (Rank IC 0.0213, t 0.50) vs 2026 strong (0.1356, t 2.88). Holdout "pass" (0.0747, t 2.28) rests on one non-independent window; not evidence of stable alpha.
4. **C10 diagnostic became much weaker after the fix** (dev Rank IC 0.0234, t 1.14; holdout 0.0719, t 3.81 → unstable). Incrementality now rests on the A-residual diagnostic (0.0773, t 4.14) and the controls FM (B t=2.41, 920 d), which still hold.
5. **Freeze provenance notes (non-material):** `HYPOTHESIS_CARD.md`/`FACTOR_CARD.md` file mtimes (17:43:44) postdate `FREEZE.md` (17:31:11) although they claim to be finalised before the freeze; content matches the frozen design and predates any holdout run (first full run 18:00). `dev_screening.json` final content was regenerated at 17:55:30 (after freeze) but reproduces the frozen numbers exactly.
6. **Backtest realism:** 10/12 bp costs only; no slippage/impact/limit-up-down/ST/suspension modelling; capacity unmodelled for a 5-stock, 20-name universe; results are paper-research only (author states this).

## Verifier artefacts

`p3/_verify/`: `v_core.py` (items 1–6), `v_fix_audit.py` (post-fix panel audit), `v_execution.py` (signal/fill/mark convention), `v_claims.py` (item 7), `v_pdf.py` (item 8), `v_cross.py` (summary↔CSV), `debug_fm*.py` (root-cause isolation), plus result JSONs, test logs and this report.
