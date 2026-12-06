# Data dictionary index

The unified platform deliberately keeps separate data contracts:

- Project 1 A-share data: see `p1/DATA_DICTIONARY.md`.
- Project 2 gold, Euro Stoxx 50, and EUR/USD data: see `p2/DATA_DICTIONARY.md`.
- Project 3 A-share prices plus the Tushare `daily_basic` turnover snapshot: see `p3/docs/DATA_DICTIONARY.md`.
- Project 4 index/breadth/sector/flow/event snapshots: see `p4/docs/DATA_DICTIONARY.md`.

No table is joined across the projects. They share navigation and deployment infrastructure only; Project 3 reuses the Project 1 price snapshot but keeps its own copy and its own turnover join, while Project 4 keeps its own reduced aggregates and never touches the other projects' data.
