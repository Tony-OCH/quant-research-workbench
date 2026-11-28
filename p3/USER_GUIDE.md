# 使用指南（Project 3）

## 1. 最短路径（离线，无需 token）

```powershell
cd p3
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
.venv\Scripts\python.exe -m streamlit run app.py
```

`run.py` 会完成：加载两站快照 → 构造因子 → 六类核验 → A/B/C 回测 → 相关性与增量检验 →
时间/成本/状态/参数稳健性 → 写出 `output/` 全部 CSV、`summary.json`、`checks.json`
→ 生成 `output/research_report_p3.pdf`。首次全量运行约 6–8 分钟（20 只 × 945 日、约 15 次回测 + 核验；本地实测 454 秒）。

常用变体：

```powershell
python run.py --dev-only     # 只跑开发区间的候选筛选（用于复核冻结过程）
python run.py --no-report    # 只算数，不生成 PDF
python scripts\build_report.py   # 用已保存的 output/ 重新生成 PDF（不重算）
python -m unittest discover -s tests -v
python verify_package.py
```

## 2. 结果怎么看

1. **先看核验**：`output/checks.json` 的 `passed` 必须为 `true`；手算、无前视、标签、覆盖率、
   合成一致性、确定性六类检查分别可失败。任何一项失败都不应解读绩效。
2. **再看 A/B/C**：`output/abc_metrics.csv` 是净收益、波动、Sharpe、回撤、换手与费用；
   `output/nav_abc.csv` 是逐日净值。A/B/C 使用同一共同窗口与同一成本。
3. **再看 IC 与分组**：`output/ic_daily.csv`、`groups.csv`。IC 均值是描述性统计，
   显著性看 `summary.json` 中的 Newey-West t（滞后 5）。
4. **增量检验**：`correlation_daily.csv`（B 与 A 的相关）、`residual_daily.csv`（残差 IC）、
   `fama_macbeth.csv`（联合回归与控制变量后的系数）。核心问题是“控制后 B 是否还有 NW t”。
5. **稳健性**：`period_analysis.csv`（时间）、`cost_sensitivity.csv`（成本）、
   `state_ic.csv`/`state_perf.csv`（市场状态）、`window_sensitivity.csv`（参数）。
6. **候选清单**：`candidate_log.csv` 列出全部候选、开发/留出指标与决策；不删失败结果。

## 3. 页面

`app.py` 是独立的 Streamlit 页面，也可并入现有统一平台（见 `INTEGRATION.md`）。
侧边栏可选因子（A/B/C、窗口、变体）、调仓周期、持仓数、费用与日期；改参数会重算，
其余表格优先读取 `output/` 中已冻结的结果。页面不写数据、不联网。

## 4. 刷新换手率快照（可选，需要 Tushare token）

```powershell
# 方式一：写入 .streamlit/secrets.toml（该文件被 .gitignore 忽略）
$env:TUSHARE_TOKEN = "你的 token"
python acquire_turnover.py
```

脚本按价格快照的股票池与日期拉取 `daily_basic`，校验与价格键的覆盖率（<99% 拒绝保存），
写入 `data/seed/daily_basic.csv` 与元数据（含 SHA-256）。刷新后必须重新运行 `run.py`，
因为主因子与全部结果会随之改变；不要把新旧快照混用。

## 5. 常见问题

| 现象 | 处理 |
|---|---|
| `缺少换手率快照` | 确认 `data/seed/daily_basic.csv` 存在；或按第 4 节重新拉取 |
| 价格覆盖率检查失败 | 不要手工改快照；用 `acquire_turnover.py` 重新生成并检查元数据哈希 |
| `--dev-only` 与 `FREEZE.md` 数字不同 | 冻结记录对应 `2026-11-28` 的快照版本；换数据后需重新冻结并登记 |
| PDF 中文乱码 | Linux 需安装 `fonts-noto-cjk`（已在 `packages.txt`）；Windows 用 SimHei |
| 页面加载慢 | 首次会重算；之后优先读 `output/summary.json`。点侧边栏“重新计算”可强刷 |

## 6. 研究边界

固定 20 只当前上市大盘股、5 日标签、5 日调仓、10/12 bp 成本；未建模滑点、冲击、
涨跌停、ST/退市、历史成分与完整停牌成交限制。结果仅用于课程研究，不构成投资建议。
