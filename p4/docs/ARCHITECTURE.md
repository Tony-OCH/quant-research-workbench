# Project 4 架构

```text
scripts/acquire_market.py          # 可选：Tushare -> data/raw（缓存）+ data/seed（冻结聚合）
        │
        ▼
data/seed/                         # 已入库的小快照：指数、宽度、行业、资金、估值、事件、来源
        │
        ▼
marketlab/data.py                 # 只读加载、日期解析、单位归一
        │
        ├── marketlab/research.py  # 指数表现/宽度/个股伤害/行业/资金/事件/SDE/案例
        │        │
        │        ├── output/*.csv + summary.json + checks.json
        │        ├── marketlab/charts.py  -> output/figures/*.png
        │        └── marketlab/report.py  -> output/research_report_p4.pdf
        │
        └── app.py                # Streamlit：读 output + data/seed，不联网
```

## 运行路径

- `python run.py`：读 `data/seed` → 写 `output` → 生成 17 页 PDF；不联网、不写 `data/seed`。
- `python run.py --no-report`：只生成证据与图表。
- `python scripts/acquire_market.py`：联网刷新 `data/raw` 与 `data/seed`（需要 token）。
- `python scripts/build_report.py`：只重建 PDF。
- `streamlit run app.py`：页面；可独立运行，也可被根目录 `app.py` 的 `st.navigation` 嵌入。

## 统一平台嵌入

根目录 `app.py` 的路由把 P4 作为第四页：

- 目录：`p4/`
- 标题：`我怎样理解股市`
- URL：`market-understanding`
- 包名：`marketlab`（唯一，不与 P1/P3 的 `quantlab`、P2 的 `fxhedge` 冲突；路由仍会在切页时做目录与模块隔离）

页面只依赖 `output/` 与 `data/seed/`，因此云端不需要 token、不需要重算。

## 设计约束

- 单页首屏 < 2 秒：所有重计算在 `run.py` 完成，页面只读 CSV/JSON。
- 数据可复现：`data/seed/metadata.json` 记录取数时间；`output/checks.json` 记录交叉校验（11/23—27 周收益与课程示例一致）。
- 数值与文字分离：报告/页面所有数字来自 `summary.json`，避免手改。
