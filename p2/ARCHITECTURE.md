# Architecture

```text
Public sources
  -> acquire_data.py
  -> data/raw + data/seed/market_daily.csv + metadata.json
  -> fxhedge/data.py (validation, Friday resampling, log returns)
  -> fxhedge/model.py (currency mapping, ES/CoES, optimization, bootstrap, rolling OOS)
  -> reproduce.py
       -> results/*.csv, *.json, *.png
       -> scripts/build_report.py -> output/pdf/*.pdf
  -> app.py (interactive Streamlit presentation)
```

The Streamlit app can recompute the core experiment for user-selected tail probabilities. Stable submission evidence is generated separately by `reproduce.py`, so the report and grading artifacts do not depend on a browser session.

Project 2 is intentionally isolated under `p2/`; it does not mutate the existing Project 1 application or its Tushare configuration.
