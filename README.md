# 衡量：统一量化投研平台

**在线访问：** [https://quant-research-workbench-hjjimztmnz2gpki7ergn9p.streamlit.app/](https://quant-research-workbench-hjjimztmnz2gpki7ergn9p.streamlit.app/)

This repository contains one public Streamlit application with two first-class research pages:

1. **A股因子研究** (`p1/`) - Tushare-based factor diagnostics, backtests, trading costs, holdings, and reproducible reports.
2. **论文复现** (`p2/`) - a transparent replication of *The Hedging Cost of Forgetting the Exchange Rate*, including ES/CoES, optimal currency exposure, out-of-sample tests, and an 8-page report.

The public entry point remains the root application:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

The sidebar navigation switches between the two projects without mixing their data or model code.

On Windows, double-click `update_public_data.bat` to synchronize, validate, test, commit, and publish the latest Project 1 Tushare snapshot. The script stages only `p1/data/seed/tushare_daily.csv` and `p1/data/seed/metadata.json`.

## Repository layout

```text
app.py                  unified Streamlit router
p1/                     A-share factor research platform
p2/                     exchange-rate hedging paper replication
.streamlit/             shared public deployment configuration
requirements.txt        union of both projects' dependencies
```

## Cloud deployment

Streamlit Community Cloud should continue to use:

```text
Repository: Tony-OCH/quant-research-workbench
Branch: main
Main file path: app.py
```

Only `DEPLOYMENT_MODE = "cloud"` is required in Streamlit Secrets. Both projects use committed read-only snapshots in the public deployment.

## Security

- Tushare tokens are never committed and are used only for local data acquisition.
- Public visitors can change research parameters, while Project 1 always reads the versioned GitHub snapshot in cloud mode.
- Project 2 is fully read-only in the public app.

See `p1/README.md` and `p2/README.md` for project-specific research methods and reproduction commands.
