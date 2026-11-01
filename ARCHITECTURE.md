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
```

The root application is only a router. Project-specific data paths are derived from each module's own directory, so A-share snapshots and international replication data cannot overwrite each other.

Shared deployment files at the repository root provide the union dependency set, Python runtime, CJK fonts, theme, and secret exclusions.
