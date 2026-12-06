# Project 4 接入统一平台说明

本页文件为 `p4/app.py`，标题 **Project 4 · 我怎样理解股市**，在统一入口中的侧边栏标题为
**我怎样理解股市**，URL 路径 `market-understanding`。

## 依赖

- Python 3.12；`streamlit>=1.40`、`pandas`、`numpy`、`plotly`、`scipy`、`matplotlib`、`requests`。
- 只读 `p4/output/` 与 `p4/data/seed/`；页面不访问网络、不需要 Tushare token。
- 首次运行前需在 `p4/` 下执行一次 `python run.py`，生成 `output/summary.json`、CSV 与报告。

## 与 P1/P2/P3 的关系

- P4 使用唯一的包名 `marketlab`，不会与 P1/P3 的 `quantlab`、P2 的 `fxhedge` 冲突。
- 根入口 `app.py` 已把 P4 加入 `PROJECTS` 与 `SHARED_PACKAGES`；切页时会重置 `sys.path` 与同名模块，
  P4 页面也会把自己的目录加入 `sys.path`，因此从任何工作目录加载都能找到 `marketlab`。
- 页面内部 `st.set_page_config(...)` 包在 `try/except` 中，嵌入统一入口时不会与入口的配置冲突。

## 统一入口（已实现）

根目录 `app.py`：

```python
PROJECTS = [
    ("p1", "A股因子研究", "factor-research"),
    ("p2", "论文复现", "paper-replication"),
    ("p3", "换手率因子", "turnover-factor"),
    ("p4", "我怎样理解股市", "market-understanding"),
]
```

`isolate_project` 会把非当前项目目录移出 `sys.path`，并丢弃其他项目的 `quantlab` / `fxhedge` /
`marketlab` 模块，然后执行当前页面。

## 单页运行

```powershell
cd p4
python run.py
python -m streamlit run app.py
```

## 接入后验证

1. 侧边栏出现第四项“我怎样理解股市”，点击进入；
2. 页面标题为“我怎样理解股市”，六个标签页都有内容；
3. Q3 选择股票/日期/止损并看到策略表刷新；
4. 浏览器刷新后仍停留在 `/market-understanding`。

## 版本兼容

页面使用 `width="stretch"`（Streamlit ≥1.49）与 `use_container_width=True`（1.40–1.48）的自适应参数，
与 P3 页面同一套 `STRETCH` 写法；表格/图表在 1.45 与 1.51 上均通过 AppTest。

## 数据更新与页面的一致性

- `scripts/acquire_market.py` 刷新 `data/seed` 后，必须重跑 `run.py`，页面才会看到新数字。
- 页面启动时检查 `output/summary.json`；缺失会提示先在 `p4/` 下运行 `python run.py`，不会崩溃。
