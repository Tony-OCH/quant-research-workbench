# 衡量：统一量化投研平台

This repository contains one public Streamlit application with two first-class research pages:

1. **A股因子研究** (`p1/`) - Tushare-based factor diagnostics, backtests, trading costs, holdings, and reproducible reports.
2. **论文复现** (`p2/`) - a transparent replication of *The Hedging Cost of Forgetting the Exchange Rate*, including ES/CoES, optimal currency exposure, out-of-sample tests, and an 8-page report.

The public entry point remains the root application:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

The sidebar navigation switches between the two projects without mixing their data or model code.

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

The existing Project 1 Secrets remain valid. Project 2 uses committed read-only data and requires no additional secret.

## Security

- Tushare tokens and administrator passwords are never committed.
- Public visitors can change research parameters but cannot synchronize Project 1 data without the administrator password.
- Project 2 is fully read-only in the public app.

See `p1/README.md` and `p2/README.md` for project-specific research methods and reproduction commands.
