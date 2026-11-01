# CF2026 Project 2 submission package

## Submission summary

This package reproduces one core conclusion from *The Hedging Cost of Forgetting the Exchange Rate*: treating currency exposure as an independent portfolio asset can materially reduce the tail risk of a gold-equity portfolio.

Public demonstration:

`https://quant-research-workbench-hjjimztmnz2gpki7ergn9p.streamlit.app/paper-replication`

## Mapping to the assignment requirements

### 1. Original paper and protocol

- `the-hedging-cost-of-forgetting-the-exchange-rate.pdf`: complete original paper.
- `CF2026_Project2.pdf`: course Project 2 brief.
- `REPLICATION_PROTOCOL.md`: source, target Exhibit 4 result, replication boundary, settings checklist, and supplementary assumptions.

### 2. Code and data explanation

- `README.md`: environment, commands, main result, deployment, reproducibility controls, and limitations.
- `app.py`: standalone Streamlit entry point for the Project 2 page.
- `reproduce.py`: one-command core replication.
- `acquire_data.py`: documented public-data acquisition and normalization.
- `fxhedge/`: data validation, return formulas, ES/CoES, optimization, bootstrap, and rolling backtest.
- `requirements.txt`, `runtime.txt`, `packages.txt`, `.streamlit/config.toml`: environment and configuration.
- `data/raw/`: source responses used to construct the snapshot.
- `data/seed/`: frozen, shareable normalized sample and SHA-256 metadata.
- `DATA_DICTIONARY.md`: variables, units, transformations, alignment, and missing-value rules.
- `tests/test_fxhedge.py`: automated checks for formulas, data alignment, ES, constraints, and the core conclusion.

### 3. Results and report

- `output/pdf/CF2026_Project2_Replication_Report.pdf`: final eight-page research report.
- `results/core_comparison.csv` and `.png`: original / in-sample / out-of-sample comparison.
- `results/optimal_weights.csv`: two-asset and three-asset optimal weights.
- `results/controlled_extension.csv`: improved rolling-strategy comparison with costs.
- `results/rolling_backtest.csv`, `rolling_wealth.png`, and rolling weight files: extension evidence.
- `results/summary.json`: sample definition, assumptions, ES benefits, and confidence intervals.
- `ARCHITECTURE.md`, `SUBMISSION.md`, and `USER_GUIDE.md`: responsibilities, checklist, and operating guide.

The report explicitly discusses differences caused by data sources, sample period, preprocessing, risk estimation, unavailable proprietary code, proxy choices, and omitted implementation costs. It also states limitations and next steps.

## Reproduce locally

From this package directory:

```powershell
python -m pip install -r requirements.txt
python reproduce.py
python -m unittest discover -s tests -v
python scripts/build_report.py
python -m streamlit run app.py
```

The core replication requires no API token because `data/seed/market_daily.csv` is included. `acquire_data.py` is optional and is only needed to rebuild the frozen snapshot from the documented public sources.

## Package integrity

`MANIFEST.json` records every submitted file's relative path, byte size, and SHA-256 digest. Generated caches, temporary renders, logs, local secrets, and virtual environments are excluded.
