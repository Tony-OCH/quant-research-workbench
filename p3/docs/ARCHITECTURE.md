# 架构与职责（Project 3）

## 1. 与 P1/P2 的关系

```text
P1 价格快照 (data/seed/tushare_daily.csv)          P3 新增换手率快照 (data/seed/daily_basic.csv)
            |                                                    |
            +-------------------+--------------------------------+
                                v
                  quantlab/data.py  load_snapshot / clean_prices
                                    load_turnover_snapshot / merge_turnover
                                v
                  quantlab/research.py  factor_panel（P1 三因子 + P3 换手率族）
                                        preprocess / diagnose / backtest / metrics（P1 原口径）
                                v
      +-------------------------+--------------------------+
      |                                                    |
quantlab/compare.py（P3 新增）                       quantlab/checks.py（P3 新增）
A/B/C 公平对照、IC/分组、相关性、残差、             手算、无前视、标签、覆盖率、
Fama-MacBeth、时间/成本/状态/参数稳健性             合成一致性、确定性
      |                                                    |
      +-------------------------+--------------------------+
                                v
        run.py（CLI：--dev-only / --no-report / 全量）
                                v
        output/ CSV + summary.json + checks.json + 图表 + research_report_p3.pdf
                                v
        app.py（Streamlit 页面；“换手率因子研究”可接入统一平台）
```

- **P1 接口复用**：`quantlab/data.py` 的获取/清洗/复权、`quantlab/research.py` 的因子面板、缩尾+Z 分数、五分组、次日开盘执行回测、指标计算全部沿用 P1；仅新增 `pre_normalized` 参数以支持已标准化的合成因子。
- **P2 不受影响**：P3 是独立目录，不改 P1/P2 的任何文件或数据。
- **离线优先**：两张快照随包分发；`acquire_turnover.py` 只在需要刷新换手率时联网，token 从不落盘。

## 2. 模块职责

| 模块 | 职责 | 输入 → 输出 |
|---|---|---|
| `acquire_turnover.py` | 调用 Tushare `daily_basic`，校验与价格面板的键匹配，冻结按 SHA-256 校验的快照 | Tushare API → `data/seed/daily_basic.csv` + 元数据 |
| `quantlab/data.py` | P1 数据层 + `load_turnover_snapshot` / `merge_turnover` / `load_panel` | 快照 → 面板 + 质量统计 |
| `quantlab/research.py` | P1 因子与回测 + P3 换手率族构造、索引对齐、控制变量 | 面板 → 因子面板 / 账本 |
| `quantlab/compare.py` | A/B/C、IC/RankIC、五分组、相关性、残差、Fama-MacBeth、四类稳健性 | 面板 → 分析表 |
| `quantlab/checks.py` | 六类实现核验 | 面板 → `checks.json` |
| `quantlab/report.py` | 将同一次运行汇总排版成 14 页中文 PDF 并导出图表 | summary + tables → PDF + PNG |
| `run.py` | 唯一运行入口：加载、核验、分析、落盘、报告 | CLI → `output/` |
| `app.py` | Streamlit 研究页面（总览 / 卡片 / A-B-C / 增量 / 稳健性 / 候选与复现） | UI |
| `scripts/record_freeze.py` | 冻结开发区间筛选用例与决策，生成 `FREEZE.md` / `p3_frozen.json` | `dev_screening.json` → 冻结文件 |
| `scripts/build_submission.py` | 生成带 MANIFEST 的离线 ZIP | 仓库 → `output/p3_submission.zip` |
| `tests/test_p3.py` | 公式、无前视、标签、推断、回测、真实快照集成测试 | `python -m unittest` |

## 3. 关键取舍

1. **换手率用真实自由流通口径，而非成交量代理**：P1 快照无流通股本，无法算真实换手率；P3 增加一张 `daily_basic` 快照，避免用“量比/相对成交量”冒充换手率。若无法联网，代码保留 `data/seed/daily_basic.csv` 即可离线复现。
2. **A/B/C 先统一尺度再等权**：A 与 B 都先做每日截面缩尾+Z 分数，C 为两者等权；C 不再二次标准化（`pre_normalized=True`），保证定义可复核。
3. **主因子不做“开发区间择优”**：C3/C4 在开发区间 Rank IC 更高，但只改变窗口、属于同一维度，因此不切换；避免噪声追高。所有候选完整保留在 `candidate_log.csv`。
4. **推断用 Newey-West**：5 日标签重叠，普通 t 检验高估显著性；所有 IC/系数均报告滞后 5 期的 NW t。
5. **诚实报告风格暴露**：换手率与低波动/大市值高度相关；因此冻结前就把低波动基准、规模/波动控制、残差因子、市值分组写入评价协议，而不是事后补充。
