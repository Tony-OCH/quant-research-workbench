# 衡量：统一量化投研平台

**在线访问：** [https://quant-research-workbench-hjjimztmnz2gpki7ergn9p.streamlit.app/](https://quant-research-workbench-hjjimztmnz2gpki7ergn9p.streamlit.app/)

This repository contains one public Streamlit application with four first-class research pages:

1. **A股因子研究** (`p1/`) - Tushare-based factor diagnostics, backtests, trading costs, holdings, and reproducible reports.
2. **论文复现** (`p2/`) - a transparent replication of *The Hedging Cost of Forgetting the Exchange Rate*, including ES/CoES, optimal currency exposure, out-of-sample tests, and an 8-page report.
3. **换手率因子** (`p3/`) - a new-turnover-factor study on top of the Project 1 platform: hypothesis and factor cards, A/B/C comparison, incremental tests (residual, Fama-MacBeth), robustness, candidate log, and a 15-page Chinese report.
4. **我怎样理解股市** (`p4/`) - the 2026-09-04 to 12-04 A-share drawdown: three-phase evidence chain, SDE drift-vs-volatility inference, and a sold-early trade复盘 with a conditional-order / opportunity-cost improvement proposal. 17-page Chinese report.

The public entry point remains the root application:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

The sidebar navigation switches between the four projects without mixing their data or model code. Project 1 and Project 3 each ship a `quantlab` package, Project 2 ships `fxhedge`, and Project 4 ships the unique `marketlab`; the router in `app.py` keeps `sys.path` and `sys.modules` scoped to the selected project so same-named packages cannot leak into each other. The isolation recipe is documented in `p3/INTEGRATION.md`; the P4 wiring is documented in `p4/INTEGRATION.md`.

On Windows, double-click `update_public_data.bat` to synchronize, validate, test, commit, and publish the latest Project 1 Tushare snapshot. The script stages only `p1/data/seed/tushare_daily.csv` and `p1/data/seed/metadata.json`.

## Repository layout

```text
app.py                  unified Streamlit router (P1 / P2 / P3 / P4)
p1/                     A-share factor research platform
p2/                     exchange-rate hedging paper replication
p3/                     turnover-factor extension (Project 3)
p4/                     market drawdown + SDE + sold-early case (Project 4)
.streamlit/             shared public deployment configuration
requirements.txt        union of all four projects' dependencies
```

## Cloud deployment

Streamlit Community Cloud should continue to use:

```text
Repository: Tony-OCH/quant-research-workbench
Branch: main
Main file path: app.py
```

Only `DEPLOYMENT_MODE = "cloud"` is required in Streamlit Secrets. All four projects use committed read-only snapshots in the public deployment: Project 1 always reads the versioned GitHub snapshot in cloud mode, while Projects 2, 3 and 4 read their frozen `data/seed/` files and precomputed `output/` tables.

## Security

- Tushare tokens are never committed and are used only for local data acquisition.
- Public visitors can change research parameters, while Project 1 always reads the versioned GitHub snapshot in cloud mode.
- Projects 2, 3 and 4 are fully read-only in the public app.

See `p1/README.md`, `p2/README.md`, `p3/README.md`, and `p4/README.md` for project-specific research methods and reproduction commands.
