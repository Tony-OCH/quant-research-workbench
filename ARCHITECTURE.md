# Unified architecture

```text
app.py
  -> Streamlit navigation
       -> p1/app.py
            -> p1/quantlab/data.py
            -> p1/quantlab/research.py
            -> p1/quantlab/report.py
       -> p2/app.py
            -> p2/fxhedge/data.py
            -> p2/fxhedge/model.py
            -> p2/results and p2/output/pdf
       -> p3/app.py
            -> p3/quantlab/data.py      (P1 data layer + turnover snapshot merge)
            -> p3/quantlab/research.py  (P1 factor/backtest + turnover family)
            -> p3/quantlab/compare.py   (A/B/C, IC, residual, Fama-MacBeth)
            -> p3/quantlab/report.py    (15-page Chinese PDF)
```

The root application is only a router. Project-specific data paths are derived from each module's own directory, so A-share snapshots and international replication data cannot overwrite each other.

Because Project 1 and Project 3 each ship a `quantlab` package, `app.py` scopes imports per page: it moves the other projects' directories out of `sys.path`, puts the selected project directory first, and drops `quantlab*` / `fxhedge*` modules that were loaded from another project before running the page. See `p3/INTEGRATION.md` for the same recipe in standalone form.

Shared deployment files at the repository root provide the union dependency set, Python runtime, CJK fonts, theme, and secret exclusions.
