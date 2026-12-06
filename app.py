"""衡量 · 统一量化投研平台 —— 单一 Streamlit 入口。

四个独立项目共用同一个应用进程：

* ``p1/`` A股因子研究（Tushare 快照、因子诊断、回测）
* ``p2/`` 论文复现（外汇对冲 ES 复制）
* ``p3/`` 换手率因子（P1 平台上的新因子检验）
* ``p4/`` 我怎样理解股市（2026 年 9—12 月下跌复盘、SDE、模拟交易改进）

P1 与 P3 各自带一个**同名** ``quantlab`` 包，P2 带 ``fxhedge``，P4 使用唯一的
``marketlab``。同一个进程里 ``sys.modules`` 只会保留第一次导入的版本，因此每次
切换页面都要把非当前项目的目录移出 ``sys.path`` 并丢弃上一页残留的同名模块；
接入方式见 ``p3/INTEGRATION.md``。
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent

# (目录名, 侧边栏标题, URL 路径)；URL 路径同时决定地址栏，刷新后仍停在当前页。
PROJECTS: list[tuple[str, str, str]] = [
    ("p1", "A股因子研究", "factor-research"),
    ("p2", "论文复现", "paper-replication"),
    ("p3", "换手率因子", "turnover-factor"),
    ("p4", "我怎样理解股市", "market-understanding"),
]
PROJECT_PATHS = {str((ROOT / slug).resolve()) for slug, _, _ in PROJECTS}
SHARED_PACKAGES = ("quantlab", "fxhedge", "marketlab")

st.set_page_config(
    page_title="衡量 | 统一量化投研平台",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = [
    st.Page(
        f"{slug}/app.py",
        title=title,
        url_path=url_path,
        default=index == 0,
    )
    for index, (slug, title, url_path) in enumerate(PROJECTS)
]
navigation = st.navigation({"研究平台": pages}, position="sidebar")


def selected_slug() -> str:
    """当前选中项目的目录名：优先用 url_path，取不到时回退到标题。"""
    url_path = str(getattr(navigation, "url_path", "") or "").strip("/")
    for slug, _, candidate in PROJECTS:
        if url_path == candidate:
            return slug
    title = str(getattr(navigation, "title", "") or "")
    for slug, candidate_title, _ in PROJECTS:
        if title == candidate_title:
            return slug
    return PROJECTS[0][0]


def isolate_project(slug: str) -> None:
    """只让当前项目目录位于 ``sys.path`` 首位，并丢弃其他项目的同名包。

    重复执行是幂等的：同一页面内的普通 rerun 不会重复导入 ``quantlab``。
    """
    project_path = str((ROOT / slug).resolve())
    others = PROJECT_PATHS - {project_path}
    sys.path[:] = [entry for entry in sys.path if entry not in others]
    if not sys.path or sys.path[0] != project_path:
        sys.path.insert(0, project_path)

    for package in SHARED_PACKAGES:
        module = sys.modules.get(package)
        if module is None:
            continue
        origin = getattr(module, "__file__", "") or ""
        if not origin:
            continue
        try:
            inside = Path(origin).resolve().is_relative_to(Path(project_path))
        except (OSError, ValueError):
            inside = False
        if inside:
            continue
        for name in [name for name in list(sys.modules)
                     if name == package or name.startswith(f"{package}.")]:
            del sys.modules[name]


isolate_project(selected_slug())
navigation.run()
