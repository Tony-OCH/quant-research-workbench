# Submission checklist

- [x] Original paper and Project 2 brief retained under `p2/`.
- [x] Runnable Streamlit workbench in `p2/app.py`.
- [x] README with environment, entry points, methods, limitations, and deployment path.
- [x] Architecture and data dictionary.
- [x] Frozen public-data snapshot plus source URLs and SHA-256 metadata.
- [x] One-command core reproduction and saved intermediate evidence.
- [x] Side-by-side original / in-sample / out-of-sample result chart and table.
- [x] Difference analysis covering data, sample, preprocessing, and unavailable disclosure.
- [x] Controlled strategy extension with return, ES, turnover, and costs.
- [x] Five automated tests covering data, formulas, ES, constraints, and the core direction.
- [x] Eight-page PDF report in `output/pdf/`.
- [x] Submission ZIP with requirement mapping and SHA-256 manifest.

Build the final package with:

```bash
python scripts/build_submission.py
```

## Streamlit Cloud

Use the repository root `app.py` as the only Streamlit Cloud main file. Project 2 appears as the **论文复现** page in the unified public application, while Project 1 appears as **A股因子研究**. No additional Secrets are required for Project 2.
