from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
for project in (ROOT / "p1", ROOT / "p2"):
    path = str(project)
    if path not in sys.path:
        sys.path.insert(0, path)

st.set_page_config(
    page_title="衡量 | 统一量化投研平台",
    layout="wide",
    initial_sidebar_state="expanded",
)

navigation = st.navigation(
    {
        "研究平台": [
            st.Page(
                "p1/app.py",
                title="A股因子研究",
                url_path="factor-research",
                default=True,
            ),
            st.Page(
                "p2/app.py",
                title="论文复现",
                url_path="paper-replication",
            ),
        ]
    },
    position="sidebar",
)
navigation.run()
