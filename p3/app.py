"""Project 3 · 换手率因子 —— 独立 Streamlit 研究页面。

页面完全复用 quantlab 的计算口径（与 run.py 的 load_all() 一致）：
    load_snapshot() -> clean_prices() -> load_turnover_snapshot()
    -> factor_panel(prices, turnover)

设计原则：
* 所有重计算都走 ``@st.cache_data``，并以快照 / 输出文件的 mtime 作为缓存键；
* 优先读取 run.py 写入 output/ 的表格（summary.json、*.csv、checks.json），
  缺失时现场计算或给出明确提示，任何情况下都不让页面崩溃；
* 只依赖 pandas / plotly / streamlit，不访问网络。

运行：
    C:\\ProgramData\\Anaconda3\\python.exe -m streamlit run app.py
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# 既支持 `cd p3 && streamlit run app.py`，也支持统一入口从其他目录通过
# st.Page / runpy 加载：把本文件目录放到 sys.path 最前面，确保 `import quantlab`
# 指向本项目 p3/quantlab（详见 INTEGRATION.md 的多项目命名空间注意事项）。
_PROJECT_DIR = Path(__file__).resolve().parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from quantlab import compare as C
from quantlab.data import (RAW, ROOT, SEED, clean_prices, load_snapshot,
                           load_turnover_snapshot, merge_turnover)
from quantlab.research import (FACTOR_CARDS, Config, backtest, factor_panel,
                               metrics)


def _stretch_kwargs() -> dict:
    """表格/图表的“撑满容器”参数：Streamlit ≥1.49 用 width，1.40–1.48 用旧写法。

    统一入口可能跑在不同版本的 Streamlit 上（本地 1.45、云端 requirements 装最新版），
    这里按版本选择，页面代码里统一用 ``**STRETCH``，两种版本都不会报错。
    """
    try:
        major, minor = (int(part) for part in st.__version__.split(".")[:2])
    except (AttributeError, TypeError, ValueError):
        return {"use_container_width": True}
    return {"width": "stretch"} if (major, minor) >= (1, 49) else {"use_container_width": True}


STRETCH = _stretch_kwargs()

# ---------------------------------------------------------------------------
# 页面配置与视觉样式（沿用 P1 的绿 #158477 / 橙 #d17835 配色与卡片风格）
# 允许被统一入口通过 runpy 动态加载：嵌入时页面配置由入口负责，这里静默跳过。
# ---------------------------------------------------------------------------
try:
    st.set_page_config(page_title="Project 3 · 换手率因子", page_icon="🔄",
                       layout="wide", initial_sidebar_state="expanded")
except Exception:  # pragma: no cover - 仅在嵌入模式下触发
    pass

st.markdown("""
<style>
  .block-container {max-width: 1440px; padding-top: 1.5rem;}
  [data-testid="stSidebar"] {background:#f5f7f7;}
  h1,h2,h3 {letter-spacing:0; color:#16282a;}
  h1 {font-size:1.9rem!important;} h2 {font-size:1.3rem!important;}
  [data-testid="stMetric"] {background:#f5f7f7; border-top:2px solid #158477; padding:12px;}
  .subtle {color:#5e7274;font-size:.9rem;}
</style>
""", unsafe_allow_html=True)

OUTPUT = ROOT / "output"
CONFIG_PATH = ROOT / "config" / "p3_frozen.json"
FREEZE_DOC = ROOT / "docs" / "FREEZE.md"

GREEN, ORANGE, GRAY = "#158477", "#d17835", "#658395"
SERIES = [GREEN, ORANGE, GRAY, "#8e6c3a", "#7a4f9e", "#2f6f9f", "#a34a4a"]

LIMITATION = "固定 20 只大盘股、Tushare 快照、自由流通换手率；结果仅供课程研究，不构成投资建议"

# 侧边栏可选因子：A / B / C 三个主口径 + 冻结文件中的诊断变体。
FACTOR_ORDER = ["reversal5", "tol20", "combo_ab", "tol5", "tol60", "tol120",
                "toa20", "toc5", "tov20", "tol20_resid"]
FACTOR_LABELS = {
    "reversal5": "A · 5 日反转（基准）",
    "tol20": "B · 换手率因子（20 日，主因子）",
    "combo_ab": "C · 基准 + 新因子等权合成",
    "tol5": "窗口诊断 · 5 日平均换手率（负向）",
    "tol60": "窗口诊断 · 60 日平均换手率（负向）",
    "tol120": "窗口诊断 · 120 日平均换手率（负向）",
    "toa20": "变体 · 异常换手率（负向）",
    "toc5": "变体 · 换手率条件反转",
    "tov20": "机制诊断 · 换手率波动（负向）",
    "tol20_resid": "增量诊断 · 换手率残差",
}
ABC_LABELS = {C.PRIMARY_A: "A · 5 日反转（基准）",
              C.PRIMARY_B: "B · 换手率因子",
              C.PRIMARY_C: "C · 基准 + 新因子等权合成"}
ABC_COLORS = {C.PRIMARY_A: GRAY, C.PRIMARY_B: GREEN, C.PRIMARY_C: ORANGE}
PRE_NORMALIZED = C.PRE_NORMALIZED

# 因子卡里“所需字段 / 信息可得时间 / 新增贡献”等文字内容。
FIELD_TEXT = {
    "reversal5": "close_adj（P1 复权收盘价）",
    "tol20": "turnover_rate_f（Tushare daily_basic 自由流通换手率，%）",
    "tol5": "turnover_rate_f（自由流通换手率，%）",
    "tol60": "turnover_rate_f（自由流通换手率，%）",
    "tol120": "turnover_rate_f（自由流通换手率，%）",
    "toa20": "turnover_rate_f（自由流通换手率，%）",
    "toc5": "close_adj + turnover_rate_f",
    "tov20": "turnover_rate_f（自由流通换手率，%）",
    "tol20_resid": "tol20 + log(circ_mv) + vol20（逐日截面回归残差）",
    "combo_ab": "reversal5 + tol20（各自截面 Z 分数）",
}
MECHANISM = {
    "reversal5": "短期过度反应后的价格修复：近期跌幅较大的股票在未来 5 个观测日出现反弹。",
    "tol20": "换手率反映投资者关注度与交易需求：低换手股票关注不足、流动性溢价更高，因此低换手对应更高的预期收益（因子取负号，高分预期高收益）。",
    "tol5": "同 TOL20 的关注度机制，窗口更短、反应更快，但换手率事件带来的噪声更大。",
    "tol60": "同 TOL20，窗口更长，捕捉更稳定的长期关注度水平。",
    "tol120": "同 TOL20，半年度口径，覆盖更长期限的投资者关注度。",
    "toa20": "换手率相对自身 20 日均值突增 → 过度关注 → 未来收益偏低，属于对“过度反应”的反向检验。",
    "toc5": "slide 的调节效应设定：低换手环境下短期反转更强，检验换手率是否放大反转。",
    "tov20": "交易活跃度不稳定会带来风险溢价：换手率波动低的股票预期收益更高。",
    "tol20_resid": "剔除规模与波动的线性暴露后，换手率仍保留独立的关注度信息。",
    "combo_ab": "基准反转与换手率信息互补，等权合成用于检验 A+B 是否优于单独使用。",
}
NEW_CONTRIB = {
    "reversal5": "P1 已有因子（基准 A）；本项目只把它作为 A/B/C 公平对照，不重复计入新贡献。",
    "tol20": "本项目新增主因子 B：首次把 Tushare 自由流通换手率接入统一平台，20 日窗口在见结果前固定。",
    "combo_ab": "本项目新增合成方案 C：0.5×z(A) + 0.5×z(B)，检验增量信息能否改善基准。",
    "tol5": "同族窗口诊断：只改变回看窗口，用于检验主因子结论对参数是否敏感。",
    "tol60": "同族窗口诊断：只改变回看窗口，用于检验主因子结论对参数是否敏感。",
    "tol120": "同族窗口诊断：只改变回看窗口，用于检验主因子结论对参数是否敏感。",
    "toa20": "有目的变体：异常换手率（对自身 20 日均值取对数比），检验“过度关注”机制。",
    "toc5": "slide 设计的直接检验：低换手条件反转，检验换手率是否调节短期反转。",
    "tov20": "机制诊断：换手率波动，检验换手率效应是否只是低波动代理。",
    "tol20_resid": "增量诊断：剔除规模（log circ_mv）与 20 日波动后的截面残差，回答“是否仍有独立信息”。",
}
FALSIFICATION_NOTE = ("否定条件：换手率截面排序与未来收益无关；或增量只来自规模 / 低波动暴露；"
                      "或在留出区间符号反转；或扣成本后净收益不改善。")
AVAILABILITY = ("t 日收盘后即可获得（daily_basic 当日披露）；t 日收盘出信号、t+1 开盘成交、收盘估值，"
                "未使用未来信息（实现核验中的“未来信息隔离”逐因子通过）。")
PREPROCESS_NOTE = "每日截面 2.5%/97.5% 缩尾 + Z 分数（沿用 P1）；combo_ab / tol20_resid 已按构造标准化，不再重复。"
MISSING_NOTE = "窗口不足记为缺失，不做前向填充；每日截面有效样本少于 5 只时不做标准化；异常值先缩尾再标准化。"

TERM_LABELS = {"const": "常数项", "zA": "A（5 日反转）", "zB": "B（换手率因子）",
               "zC": "C（A+B 合成）", "z_log_size": "对数流通市值",
               "z_vol20": "20 日波动", "zMom": "20 日动量", "zLow": "20 日低波动"}
SPEC_LABELS = {"A_only": "A 单独", "B_only": "B 单独", "C_only": "C 单独",
               "A_plus_B": "A + B", "B_plus_lowvol": "B + 低波动",
               "B_plus_controls": "B + 控制变量",
               "A_plus_B_plus_controls": "A + B + 控制变量",
               "C_plus_controls": "C + 控制变量"}
REQUIRED_FM_SPECS = ["A_only", "B_only", "A_plus_B", "A_plus_B_plus_controls"]
CHECK_LABELS = {"data": "数据完整性", "hand_calculation": "因子手算核验",
                "lookahead": "未来信息隔离", "label": "5 日标签对齐",
                "coverage": "因子覆盖率", "combo": "合成一致性",
                "determinism": "可重复性", "common_sample": "共同有效样本"}


# ---------------------------------------------------------------------------
# 通用工具：格式化、文件缓存
# ---------------------------------------------------------------------------
def _num(value, digits: int = 2) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:,.{digits}f}"


def _pct(value, digits: int = 1) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if not np.isfinite(number):
        return "—"
    return f"{number:.{digits}%}"


_FORMATTERS = {
    "pct0": lambda value: _pct(value, 0),
    "pct1": lambda value: _pct(value, 1),
    "pct2": lambda value: _pct(value, 2),
    "num0": lambda value: _num(value, 0),
    "num2": lambda value: _num(value, 2),
    "num3": lambda value: _num(value, 3),
    "num4": lambda value: _num(value, 4),
    "int": lambda value: _num(value, 0),
    "money": lambda value: "—" if pd.isna(value) else f"¥{float(value):,.0f}",
}


def _fmt_table(frame: pd.DataFrame, spec: dict[str, str]) -> pd.DataFrame:
    """把数值列按展示口径转成字符串，避免大表里出现 0.123456789。"""
    out = frame.copy()
    for column, kind in spec.items():
        if column in out.columns and kind in _FORMATTERS:
            out[column] = out[column].map(_FORMATTERS[kind])
    return out


def _stamp(paths) -> str:
    """把文件大小 + mtime 拼成缓存键，快照或 output/ 变化后自动失效。"""
    parts = []
    for path in paths:
        try:
            stat = path.stat()
            parts.append(f"{path.as_posix()}={stat.st_size}:{stat.st_mtime_ns}")
        except OSError:
            parts.append(f"{path.as_posix()}=missing")
    return "|".join(parts)


def _to_date(value, fallback: date) -> date:
    try:
        parsed = pd.Timestamp(value)
        return parsed.date()
    except (TypeError, ValueError):
        return fallback


DATA_STAMP = _stamp([
    SEED / "tushare_daily.csv", SEED / "metadata.json",
    SEED / "daily_basic.csv", SEED / "daily_basic_metadata.json",
    RAW / "tushare_daily.csv", RAW / "metadata.json",
])
OUTPUT_NAMES = ["summary.json", "checks.json", "candidate_log.csv", "coverage.csv",
                "abc_metrics.csv", "nav_abc.csv", "ic_daily.csv", "groups.csv",
                "correlation_daily.csv", "residual_daily.csv", "fama_macbeth.csv",
                "candidates_by_period.csv", "period_analysis.csv",
                "cost_sensitivity.csv", "state_ic.csv", "state_perf.csv",
                "window_sensitivity.csv", "size_groups.csv"]
OUTPUT_STAMP = _stamp([OUTPUT / name for name in OUTPUT_NAMES])
CONFIG_STAMP = _stamp([CONFIG_PATH])


@st.cache_data(show_spinner=False)
def _read_csv(path_text: str, stamp: str) -> pd.DataFrame | None:
    """读取 output/*.csv；文件缺失或正被写入时返回 None（页面降级，不报错）。"""
    path = Path(path_text)
    if not path.exists():
        return None
    try:
        return pd.read_csv(path, encoding="utf-8-sig")
    except Exception:
        return None


@st.cache_data(show_spinner=False)
def _read_json(path_text: str, stamp: str) -> dict | None:
    path = Path(path_text)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _out(name: str) -> pd.DataFrame | None:
    return _read_csv(str(OUTPUT / name), OUTPUT_STAMP)


# ---------------------------------------------------------------------------
# 数据载入与计算（全部缓存）
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False, persist="disk")
def load_page_data(version: str):
    """与 run.py 的 load_all() 相同的数据路径。

    "cache aggressively"：内存缓存之外再加 persist="disk"——若运行环境允许写入
    Streamlit 缓存目录，重启后可直接复用已构建的因子面板；缓存键 version 由快照
    文件的大小 + mtime 组成，快照更新后自动失效（缓存目录不可写时静默回退到
    内存缓存，不影响正确性）。

    注意：clean_prices 会把清洗结果写回 data/processed/（run.py 的既定行为），
    此处只是复用它，不额外改动任何数据。
    """
    raw, price_metadata = load_snapshot()
    prices, price_quality = clean_prices(raw, price_metadata)
    turnover, turnover_metadata = load_turnover_snapshot()
    panel = factor_panel(prices, turnover)
    _, turnover_quality = merge_turnover(prices, turnover)
    return panel, price_quality, turnover_quality, price_metadata, turnover_metadata


@st.cache_data(show_spinner=False)
def run_custom_backtest(version: str, factor: str, rebalance: int, top_n: int,
                        buy_bps: float, sell_bps: float, start: str, end: str):
    """按侧边栏参数回测；rebalance 支持 5/20 日，四舍五入沿用 P1 的撮合口径。"""
    panel, *_ = load_page_data(version)
    config = Config(factor=factor, pre_normalized=factor in PRE_NORMALIZED,
                    rebalance=int(rebalance), top_n=int(top_n),
                    buy_bps=float(buy_bps), sell_bps=float(sell_bps),
                    start=start, end=end)
    ledger, trades, positions = backtest(panel, config)
    return ledger, trades, positions, metrics(ledger)


@st.cache_data(show_spinner=False)
def aligned_common(version: str):
    """A/B/C 共同样本；多个现场计算函数共用，避免重复构建。"""
    panel, *_ = load_page_data(version)
    return C.build_aligned(panel)


@st.cache_data(show_spinner=False)
def compute_abc(version: str) -> dict:
    """文件缺失时的 A/B/C 现场计算：build_aligned + 三次 run_backtest。"""
    panel, *_ = load_page_data(version)
    aligned, common = aligned_common(version)
    start, end = C.common_window(aligned)
    results = {factor: C.run_backtest(panel, factor, start=start, end=end)
               for factor in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C)}
    metrics_frame = C.metrics_table(results)
    nav = pd.concat([
        ledger.assign(variant=factor, label=C.BENCH_REFERENCE.get(factor, factor))
        for factor, (ledger, _, _, _) in results.items()], ignore_index=True)
    ic_rows, group_rows = [], []
    for factor in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C):
        column = {"reversal5": "zA", "tol20": "zB", "combo_ab": "zC"}[factor]
        ic = C.ic_table(common, column)
        groups = C.quintile_table(common, column)
        ic_summary = C.summarize_ic(ic)
        spread = C.quintile_summary(groups)
        ic_rows.append({"variant": factor, "label": C.BENCH_REFERENCE.get(factor, factor),
                        "ic_mean": ic_summary["ic_mean"], "ic_nw_t": ic_summary["ic_nw_t"],
                        "rank_ic_mean": ic_summary["rank_ic_mean"],
                        "rank_ic_nw_t": ic_summary["rank_ic_nw_t"],
                        "q5_minus_q1": spread["q5_minus_q1"],
                        "spread_nw_t": spread["spread_nw_t"],
                        "days": ic_summary["days"]})
        group_rows.append(groups.assign(variant=factor))
    return {"metrics": metrics_frame, "nav": nav, "ic": pd.DataFrame(ic_rows),
            "groups": pd.concat(group_rows, ignore_index=True),
            "window": f"{start} ~ {end}", "source": "现场计算"}


@st.cache_data(show_spinner=False)
def compute_incremental(version: str) -> dict:
    """文件缺失时的增量检验：相关性 + 残差诊断 + Fama-MacBeth。"""
    aligned, common = aligned_common(version)
    correlation = C.correlation_table(common)
    residual, residual_summary = C.residual_diagnostics(common)
    specs = {"A_only": ["zA"], "B_only": ["zB"], "C_only": ["zC"],
             "A_plus_B": ["zA", "zB"],
             "B_plus_controls": ["zB", "z_log_size", "z_vol20", "zMom"],
             "A_plus_B_plus_controls": ["zA", "zB", "z_log_size", "z_vol20", "zMom"],
             "C_plus_controls": ["zC", "z_log_size", "z_vol20", "zMom"]}
    fm = C.fama_macbeth(common, specs)
    rows = []
    for spec, result in fm.items():
        terms = result["terms"].assign(spec=spec, days=result["days"], avg_r2=result["avg_r2"])
        rows.append(terms)
    return {"correlation": correlation,
            "correlation_summary": C.correlation_summary(correlation),
            "residual": residual, "residual_summary": residual_summary,
            "fama_macbeth": pd.concat(rows, ignore_index=True)}


@st.cache_data(show_spinner=False)
def compute_periods(version: str) -> pd.DataFrame:
    panel, *_ = load_page_data(version)
    aligned, _ = aligned_common(version)
    return C.period_analysis(panel, aligned, C.period_bounds(aligned))


@st.cache_data(show_spinner=False)
def compute_cost(version: str) -> pd.DataFrame:
    panel, *_ = load_page_data(version)
    aligned, _ = aligned_common(version)
    start, end = C.common_window(aligned)
    return C.cost_sensitivity(panel, start, end)


@st.cache_data(show_spinner=False)
def compute_state(version: str):
    panel, *_ = load_page_data(version)
    aligned, _ = aligned_common(version)
    start, end = C.common_window(aligned)
    ledgers = {factor: C.run_backtest(panel, factor, start=start, end=end)[0]
               for factor in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C)}
    return C.state_analysis(panel, aligned, ledgers)


@st.cache_data(show_spinner=False)
def compute_windows(version: str) -> pd.DataFrame:
    panel, *_ = load_page_data(version)
    return C.window_sensitivity(panel)


# ---------------------------------------------------------------------------
# 通用 UI 组件
# ---------------------------------------------------------------------------
def metric_cards(cards) -> None:
    """cards: [(标签, 数值字符串, 提示或 None), ...]"""
    columns = st.columns(len(cards))
    for column, (label, value, help_text) in zip(columns, cards):
        column.metric(label, value, help=help_text)


def chart_layout(figure: go.Figure, height: int = 380, title: str | None = None) -> go.Figure:
    figure.update_layout(height=height, template="plotly_white",
                         margin=dict(l=0, r=0, t=45 if title else 25, b=0),
                         title=title,
                         legend=dict(orientation="h", y=1.08),
                         hovermode="x unified")
    return figure


def empty_hint(message: str) -> None:
    st.info(message)


# ---------------------------------------------------------------------------
# 载入只读冻结配置（用于假设卡 / 复现页，数据载入前也能用）
# ---------------------------------------------------------------------------
frozen = _read_json(str(CONFIG_PATH), CONFIG_STAMP) or {}
frozen_data = frozen.get("data", {}) or {}
frozen_design = frozen.get("design", {}) or {}
default_start = _to_date(frozen_data.get("start"), date(2023, 1, 3))
default_end = _to_date(frozen_data.get("end"), date(2026, 11, 27))


# ---------------------------------------------------------------------------
# 侧边栏：先渲染控件，数据载入放到后面，缩短等待体感
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("换手率")
    st.caption("统一量化投研平台 · Project 3")
    st.divider()
    st.subheader("因子与组合")
    factor = st.selectbox("研究因子", FACTOR_ORDER, index=1,
                          format_func=lambda key: FACTOR_LABELS[key],
                          help="A/B/C 为冻结的主口径；其余为窗口、口径与机制诊断变体。")
    control = st.radio("调仓周期", ["每 5 日", "每 20 日"], horizontal=True)
    rebalance = 20 if (control or "每 5 日") == "每 20 日" else 5
    top_n = st.slider("持仓数量 top_n", 2, 15, 5)
    st.caption("撮合口径：t 日收盘出信号 → t+1 开盘成交 → 收盘估值。")
    left, right = st.columns(2)
    buy_bps = left.number_input("买入 bp", 0.0, 100.0, 10.0, 1.0)
    sell_bps = right.number_input("卖出 bp", 0.0, 100.0, 12.0, 1.0)

    st.divider()
    st.subheader("回测区间")
    date_left, date_right = st.columns(2)
    start_date = date_left.date_input("开始日期", value=default_start,
                                      min_value=date(2015, 1, 1), max_value=date(2030, 12, 31))
    end_date = date_right.date_input("结束日期", value=default_end,
                                     min_value=date(2015, 1, 1), max_value=date(2030, 12, 31))

    snapshot_slot = st.empty()  # 数据载入后补充数据源说明
    st.divider()
    st.caption("首屏需要载入价格 + 换手率快照并构建因子面板（首次约 10–20 秒），之后走缓存。")
    if st.button("重新计算", **STRETCH,
                 help="清空 Streamlit 数据缓存并重新载入快照。"):
        st.cache_data.clear()
        st.rerun()

selection = {
    "factor": factor, "rebalance": rebalance, "top_n": top_n,
    "buy_bps": buy_bps, "sell_bps": sell_bps,
    "start_date": start_date, "end_date": end_date,
}


# ---------------------------------------------------------------------------
# 主标题 + 标签页骨架（先画出来，重计算放在后面）
# ---------------------------------------------------------------------------
st.title("Project 3 · 换手率因子")
st.caption("统一量化投研平台 · 从复现到新想法：换手率因子是否在既有基准之外提供增量信息")
data_slot = st.empty()
st.caption(LIMITATION)

tabs = st.tabs(["总览", "假设卡与因子卡", "A/B/C 对照", "增量检验", "稳健性", "候选与复现"])


# ---------------------------------------------------------------------------
# 轻量页：不依赖面板，先渲染（假设卡与因子卡 / 候选与复现）
# ---------------------------------------------------------------------------
def render_cards(factor: str) -> None:
    card = FACTOR_CARDS.get(factor, {})
    candidate = next((item for item in frozen.get("candidates", [])
                      if item.get("factor") == factor), {})

    st.markdown("### 假设卡")
    st.markdown(f"""
- **研究假设**：{card.get('hypothesis', '—')}
- **经济机制**：{MECHANISM.get(factor, '—')}
- **预测方向**：{card.get('direction', '+')} → 高分预期高收益，预测未来 5 个观测日复权收盘收益
- **否定条件**：{card.get('failure', '—')}；{FALSIFICATION_NOTE}
""")

    st.markdown("### 因子卡")
    factor_card = pd.DataFrame([
        {"字段": "因子名称", "内容": card.get("name", FACTOR_LABELS.get(factor, factor))},
        {"字段": "因子公式", "内容": card.get("formula", "—")},
        {"字段": "所需字段", "内容": FIELD_TEXT.get(factor, "—")},
        {"字段": "回看窗口", "内容": f"{card.get('window', '—')} 个交易日"},
        {"字段": "预期方向", "内容": "高分 → 预期高收益（+），分值与未来收益同向"},
        {"字段": "信息可得时间", "内容": AVAILABILITY},
        {"字段": "相对 P1 / P2 的新增贡献", "内容": NEW_CONTRIB.get(factor, "—")},
        {"字段": "预处理", "内容": PREPROCESS_NOTE},
        {"字段": "缺失 / 异常值处理", "内容": MISSING_NOTE},
        {"字段": "评价协议", "内容": (f"标签 {frozen_design.get('label', 'fwd5 = close_adj[t+5]/close_adj[t]-1')}；"
                                     f"推断 {frozen_design.get('inference', 'Newey-West t, lag=5')}；"
                                     "每日五分组，Q5−Q1 平均未来收益。")},
    ])
    st.dataframe(factor_card, hide_index=True, **STRETCH)

    st.markdown("### 冻结记录与候选决策")
    if candidate:
        decision = pd.DataFrame([{
            "编号": candidate.get("id"), "族": candidate.get("family"),
            "角色": candidate.get("role"), "参数": candidate.get("params"),
            "决策": candidate.get("decision"), "理由": candidate.get("reason"),
        }])
        st.dataframe(decision, hide_index=True, **STRETCH)
        dev = pd.DataFrame([{
            "开发区间 IC 均值": candidate.get("ic_mean"),
            "开发区间 Rank IC": candidate.get("rank_ic_mean"),
            "Rank IC NW t": candidate.get("rank_ic_nw_t"),
            "Q5−Q1": candidate.get("q5_minus_q1"),
            "价差 NW t": candidate.get("spread_nw_t"),
            "有效天数": candidate.get("days"),
        }])
        metric_cards([
            ("开发区间 IC 均值", _num(candidate.get("ic_mean"), 3), None),
            ("开发区间 Rank IC", _num(candidate.get("rank_ic_mean"), 3), None),
            ("Rank IC NW t", _num(candidate.get("rank_ic_nw_t"), 2), "Newey-West 滞后 5 期"),
            ("Q5−Q1（未来 5 日）", _pct(candidate.get("q5_minus_q1"), 2), None),
            ("有效天数", _num(candidate.get("days"), 0), None),
        ])
        st.caption("以上为开发区间（截至 2024-12-31）的冻结数值；留出区间结果只在 output/ 全样本中报告。")
    else:
        st.info("config/p3_frozen.json 中没有该因子的候选记录。")

    st.markdown("### 冻结设计（config/p3_frozen.json）")
    design_rows = [
        {"项目": "冻结时间（UTC）", "设定": frozen.get("frozen_at_utc", "—")},
        {"项目": "冻结阶段", "设定": frozen.get("phase", "—")},
        {"项目": "是否查看留出区间", "设定": "否" if not frozen.get("holdout_seen", True) else "是"},
        {"项目": "A / B / C", "设定": f"{frozen_design.get('A', '—')} / {frozen_design.get('B', '—')} / {frozen_design.get('C', '—')}"},
        {"项目": "C 的公式", "设定": frozen_design.get("C_formula", "—")},
        {"项目": "标签", "设定": frozen_design.get("label", "—")},
        {"项目": "预处理", "设定": frozen_design.get("preprocess", "—")},
        {"项目": "推断", "设定": frozen_design.get("inference", "—")},
    ]
    backtest_design = frozen_design.get("backtest", {}) or {}
    design_rows.append({"项目": "回测参数", "设定": (
        f"调仓 {backtest_design.get('rebalance', '—')} 日，持仓 {backtest_design.get('top_n', '—')} 只，"
        f"买 {backtest_design.get('buy_bps', '—')} bp / 卖 {backtest_design.get('sell_bps', '—')} bp，"
        f"执行：{backtest_design.get('execution', '—')}")})
    design_rows.append({"项目": "样本", "设定": (
        f"{frozen_data.get('start', '—')} ~ {frozen_data.get('end', '—')}，"
        f"{frozen_data.get('assets', '—')} 只，{frozen_data.get('trading_days', '—')} 个交易日；"
        f"共同有效样本 {frozen_data.get('common_sample', ['—', '—'])[0]} ~ {frozen_data.get('common_sample', ['—', '—'])[-1]}")})
    st.dataframe(pd.DataFrame(design_rows), hide_index=True, **STRETCH)
    st.caption("以上内容摘自 quantlab.research.FACTOR_CARDS 与 config/p3_frozen.json；"
               "完整冻结记录见 docs/FREEZE.md。")


def render_reproduction() -> None:
    st.markdown("### 候选实验清单与决策")
    candidate_log = _out("candidate_log.csv")
    if candidate_log is not None:
        st.dataframe(candidate_log, hide_index=True, **STRETCH)
    elif frozen.get("candidates"):
        st.warning("未找到 output/candidate_log.csv（run.py 尚未完成全流程），下面显示冻结文件中的开发区间记录。")
        st.dataframe(pd.DataFrame(frozen["candidates"]), hide_index=True, **STRETCH)
    else:
        empty_hint("暂无候选记录：请先运行 python run.py 生成 output/candidate_log.csv。")

    st.markdown("### 因子覆盖率")
    coverage = _out("coverage.csv")
    if coverage is not None:
        display = _fmt_table(coverage, {"coverage": "pct2"})
        st.dataframe(display, hide_index=True, **STRETCH)
    else:
        checks = _read_json(str(OUTPUT / "checks.json"), OUTPUT_STAMP) or frozen.get("checks") or {}
        factors = (checks.get("coverage") or {}).get("factors") or []
        if factors:
            st.warning("未找到 output/coverage.csv，下面显示核验记录中的覆盖率。")
            st.dataframe(pd.DataFrame(factors), hide_index=True, **STRETCH)
        else:
            empty_hint("暂无覆盖率数据：请先运行 python run.py。")

    st.markdown("### 实现核验")
    checks = _read_json(str(OUTPUT / "checks.json"), OUTPUT_STAMP) or frozen.get("checks") or {}
    if checks:
        passed = bool(checks.get("passed"))
        if passed:
            st.success("全部核验通过：数据完整性、因子手算、未来信息隔离、标签对齐、覆盖率、合成一致性、可重复性。")
        else:
            st.error("存在未通过的核验项，请先检查数据与实现，再解读绩效。")
        rows = []
        for key, label in CHECK_LABELS.items():
            value = checks.get(key)
            if value is None:
                continue
            if isinstance(value, list):
                status = "通过" if all(bool(item.get("pass")) for item in value) else "未通过"
            elif isinstance(value, dict) and "pass" in value:
                status = "通过" if value.get("pass") else "未通过"
            else:
                status = "记录"
            rows.append({"核验项": label, "结果": status})
        st.dataframe(pd.DataFrame(rows), hide_index=True, **STRETCH)
        common = checks.get("common_sample") or {}
        if common:
            st.caption(f"共同有效样本：{common.get('start', '—')} ~ {common.get('end', '—')}，"
                       f"{common.get('rows', '—')} 行 / {common.get('dates', '—')} 个交易日。")
        with st.expander("查看核验明细（checks.json）"):
            st.json(checks)
    else:
        empty_hint("暂无核验结果：请先运行 python run.py 生成 output/checks.json。")

    st.markdown("### 复现方式")
    st.code(
        "cd p3\n"
        "C:\\ProgramData\\Anaconda3\\python.exe run.py              # 全流程：核验 + 全样本分析 + 表格 + PDF\n"
        "C:\\ProgramData\\Anaconda3\\python.exe run.py --dev-only   # 只复现开发区间（2023-01-03 ~ 2024-12-31）筛选\n"
        "C:\\ProgramData\\Anaconda3\\python.exe run.py --no-report  # 全流程但不生成 PDF",
        language="bash")
    st.markdown(
        "`run.py` 会把本页使用的全部表格写入 `output/`：`summary.json`、`checks.json`、"
        "`candidate_log.csv`、`coverage.csv`、`abc_metrics.csv`、`nav_abc.csv`、`ic_daily.csv`、"
        "`correlation_daily.csv`、`residual_daily.csv`、`fama_macbeth.csv`、`period_analysis.csv`、"
        "`cost_sensitivity.csv`、`state_ic.csv` / `state_perf.csv`、`window_sensitivity.csv`。"
        "本页优先读取这些文件；文件缺失时现场计算或给出提示，不会中断。")

    st.markdown("### 冻结设计说明")
    st.markdown(
        f"- 冻结时间：`{frozen.get('frozen_at_utc', '—')}`，阶段：`{frozen.get('phase', '—')}`；"
        f"截至冻结，代码尚未计算或查看任何留出区间评价（holdout_seen = {frozen.get('holdout_seen', '—')}）。\n"
        "- 主因子 B 的 20 日窗口在见结果前固定，不因开发区间的窗口比较而切换；"
        "C6（异常换手）方向为负也不翻转符号，作为反例报告。\n"
        "- 冻结后若修改因子、窗口、符号或样本，必须在 `docs/experiment_log.md` 逐条登记；"
        "不显著或失败的结果同样完整保留（见 `docs/FREEZE.md` §8）。")
    st.caption(f"冻结记录文件：{FREEZE_DOC.relative_to(ROOT).as_posix()}；机器可读版本：config/p3_frozen.json")


with tabs[1]:
    render_cards(factor)
with tabs[5]:
    render_reproduction()


# ---------------------------------------------------------------------------
# 载入面板（首屏主要耗时点），然后补齐数据源说明
# ---------------------------------------------------------------------------
data_ok = True
try:
    with st.spinner("正在载入价格与换手率快照并构建因子面板（首次约 10–20 秒）..."):
        panel, price_quality, turnover_quality, price_metadata, turnover_metadata = load_page_data(DATA_STAMP)
except Exception as exc:  # 数据缺失时页面降级
    data_ok = False
    panel = None
    st.error(f"数据载入失败：{exc}")
    snapshot_slot.caption("数据快照不可用。")
    data_slot.caption("数据快照不可用：请检查 data/seed 下的价格与换手率快照。")

if data_ok:
    snapshot_slot.markdown(
        f"<span class='subtle'>价格快照：{price_quality['start']} ~ {price_quality['end']}"
        f"<br>{price_quality['assets']} 只资产 · {price_quality['dates']} 个交易日"
        f"<br>换手率快照：{turnover_metadata.get('start', '—')} ~ {turnover_metadata.get('end', '—')}"
        f"<br>换手率覆盖率：{turnover_quality['coverage']:.2%}</span>",
        unsafe_allow_html=True)
    data_slot.caption(
        f"数据：价格快照 {price_quality['start']} ~ {price_quality['end']} · {price_quality['assets']} 只 · "
        f"{price_quality['dates']} 个交易日；换手率快照覆盖率 {turnover_quality['coverage']:.2%} · "
        f"自由流通口径（turnover_rate_f）")


# ---------------------------------------------------------------------------
# 总览
# ---------------------------------------------------------------------------
def render_overview(params: dict) -> None:
    factor_key = params["factor"]
    card = FACTOR_CARDS.get(factor_key, {})
    st.markdown(f"#### {FACTOR_LABELS[factor_key]}")
    st.caption(f"因子公式：{card.get('formula', '—')} · 回看窗口：{card.get('window', '—')} 日 · 高分 → 预期高收益")
    if params["start_date"] >= params["end_date"]:
        st.warning("开始日期必须早于结束日期，请调整侧边栏的区间。")
        return
    start_text = str(params["start_date"])
    end_text = str(params["end_date"])
    try:
        with st.spinner("正在按侧边栏参数回测所选因子..."):
            ledger, trades, positions, stats = run_custom_backtest(
                DATA_STAMP, factor_key, params["rebalance"], params["top_n"],
                params["buy_bps"], params["sell_bps"], start_text, end_text)
    except Exception as exc:
        st.error(f"回测失败：{exc}")
        return
    if ledger.empty:
        st.warning("所选区间内没有可回测的交易日。")
        return
    st.caption(f"回测区间 {start_text} ~ {end_text} · 调仓 {params['rebalance']} 日 · "
               f"持仓 {params['top_n']} 只 · 买 {params['buy_bps']:.0f} bp / 卖 {params['sell_bps']:.0f} bp")

    metric_cards([
        ("区间收益", _pct(stats.get("total_return"), 2), None),
        ("年化收益", _pct(stats.get("annual_return"), 2), "按 252 个交易日年化"),
        ("年化波动", _pct(stats.get("annual_volatility"), 2), None),
        ("Sharpe · rf=0", _num(stats.get("sharpe"), 2), "日收益均值 / 标准差 × √252"),
        ("最大回撤", _pct(stats.get("max_drawdown"), 2), None),
    ])

    wealth = ledger["nav"] / ledger["nav"].iloc[0]
    figure = go.Figure()
    figure.add_trace(go.Scatter(x=ledger["date"], y=wealth, name="策略净值（扣费后）",
                                line=dict(color=GREEN, width=2.3)))
    figure.add_trace(go.Scatter(x=ledger["date"], y=ledger["benchmark"], name="等权基准",
                                line=dict(color=ORANGE, width=1.7, dash="dot")))
    st.plotly_chart(chart_layout(figure, height=400, title="净值曲线 vs 等权基准"),
                    **STRETCH)

    left, right = st.columns([2, 1])
    with left:
        drawdown = wealth / wealth.cummax() - 1
        dd = px.area(x=ledger["date"], y=drawdown, labels={"x": "日期", "y": "回撤"},
                     color_discrete_sequence=[ORANGE])
        dd.update_layout(height=260, margin=dict(l=0, r=0, t=25, b=0),
                         template="plotly_white", showlegend=False)
        st.plotly_chart(dd, **STRETCH)
    with right:
        st.markdown("**成本与交易**")
        st.metric("累计交易费用", f"¥{stats.get('total_cost', 0):,.0f}")
        st.metric("累计费用 / 初始净值", _pct(stats.get("cost_ratio"), 2))
        st.metric("日均换手", _pct(stats.get("avg_daily_turnover"), 2))
        st.caption("费用按开盘成交金额计提（买卖分别计费）；不含滑点、冲击成本与税费细分。")

    hold_col, trade_col = st.columns(2)
    with hold_col:
        st.markdown("**最新持仓**")
        if positions is not None and not positions.empty:
            latest_date = positions["date"].max()
            latest = (positions[positions["date"] == latest_date]
                      .sort_values("weight", ascending=False)
                      .rename(columns={"date": "日期", "asset": "代码", "units": "股数（复权）",
                                       "price": "收盘复权价", "value": "市值", "weight": "权重"}))
            latest["股数（复权）"] = latest["股数（复权）"].map(lambda v: _num(v, 0))
            latest["收盘复权价"] = latest["收盘复权价"].map(lambda v: _num(v, 2))
            latest["市值"] = latest["市值"].map(lambda v: _num(v, 0))
            latest["权重"] = latest["权重"].map(lambda v: _pct(v, 2))
            st.caption(f"持仓日期：{pd.Timestamp(latest_date).date()}")
            st.dataframe(latest, hide_index=True, **STRETCH)
        else:
            st.info("区间内没有形成持仓。")
    with trade_col:
        st.markdown("**近期成交（最近 20 笔）**")
        if trades is not None and not trades.empty:
            recent = trades.tail(20).iloc[::-1].copy()
            recent["date"] = pd.to_datetime(recent["date"]).dt.date
            recent["side"] = recent["side"].map({"buy": "买入", "sell": "卖出"}).fillna(recent["side"])
            recent = recent.rename(columns={"date": "日期", "asset": "代码", "side": "方向",
                                            "amount": "成交金额", "fee": "费用"})
            recent["成交金额"] = recent["成交金额"].map(lambda v: _num(v, 0))
            recent["费用"] = recent["费用"].map(lambda v: _num(v, 2))
            st.dataframe(recent, hide_index=True, **STRETCH)
        else:
            st.info("区间内没有成交记录（首个交易日仅观察、不交易）。")

    left_dl, right_dl = st.columns(2)
    left_dl.download_button("导出净值 CSV",
                            ledger.to_csv(index=False).encode("utf-8-sig"),
                            f"nav_{factor_key}.csv", "text/csv", **STRETCH)
    right_dl.download_button("导出成交 CSV",
                             trades.to_csv(index=False).encode("utf-8-sig"),
                             f"trades_{factor_key}.csv", "text/csv", **STRETCH)


# ---------------------------------------------------------------------------
# A/B/C 对照
# ---------------------------------------------------------------------------
def _abc_from_files(metric_file: pd.DataFrame, nav_file: pd.DataFrame,
                    ic_file: pd.DataFrame, group_file: pd.DataFrame) -> dict:
    nav = nav_file.copy()
    nav["date"] = pd.to_datetime(nav["date"])
    spreads = {variant: C.quintile_summary(sub)
               for variant, sub in group_file.groupby("variant")}
    rows = []
    for variant, sub in ic_file.groupby("variant"):
        ic = C.summarize_ic(sub)
        spread = spreads.get(variant, {})
        rows.append({"variant": variant, "label": C.BENCH_REFERENCE.get(variant, variant),
                     "ic_mean": ic["ic_mean"], "ic_nw_t": ic["ic_nw_t"],
                     "rank_ic_mean": ic["rank_ic_mean"], "rank_ic_nw_t": ic["rank_ic_nw_t"],
                     "q5_minus_q1": spread.get("q5_minus_q1"), "spread_nw_t": spread.get("spread_nw_t"),
                     "days": ic["days"]})
    return {"metrics": metric_file, "nav": nav, "ic": pd.DataFrame(rows),
            "groups": group_file, "window": None, "source": "output/ 文件"}


def _abc_from_summary(summary: dict) -> dict:
    blocks = summary.get("abc") or {}
    metric_rows, ic_rows, group_rows = [], [], []
    for variant in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C):
        block = blocks.get(variant) or {}
        metric = block.get("metrics")
        if metric:
            metric_rows.append(metric)
        ic = block.get("ic") or {}
        quintiles = block.get("quintiles") or {}
        ic_rows.append({"variant": variant, "label": C.BENCH_REFERENCE.get(variant, variant),
                        "ic_mean": ic.get("ic_mean"), "ic_nw_t": ic.get("ic_nw_t"),
                        "rank_ic_mean": ic.get("rank_ic_mean"),
                        "rank_ic_nw_t": ic.get("rank_ic_nw_t"),
                        "q5_minus_q1": quintiles.get("q5_minus_q1"),
                        "spread_nw_t": quintiles.get("spread_nw_t"), "days": ic.get("days")})
        for group, value in (quintiles.get("group_returns") or {}).items():
            group_rows.append({"variant": variant, "group": int(group), "return": value})
    return {"metrics": pd.DataFrame(metric_rows), "nav": None, "ic": pd.DataFrame(ic_rows),
            "groups": pd.DataFrame(group_rows), "window": None, "source": "output/summary.json"}


def _ordered_abc(frame: pd.DataFrame) -> pd.DataFrame:
    order = {variant: index for index, variant in enumerate(
        (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C))}
    out = frame.copy()
    out["_order"] = out["variant"].map(order).fillna(99)
    return out.sort_values("_order").drop(columns="_order")


def render_abc(summary: dict | None) -> None:
    nav_file = _out("nav_abc.csv")
    metric_file = _out("abc_metrics.csv")
    ic_file = _out("ic_daily.csv")
    group_file = _out("groups.csv")
    if summary and summary.get("abc"):
        # 优先读取 run.py 的 summary.json（体积远小于逐日表，免重复计算）；
        # 净值曲线需要逐日序列，从 nav_abc.csv 补齐。
        data = _abc_from_summary(summary)
        if nav_file is not None:
            nav = nav_file.copy()
            nav["date"] = pd.to_datetime(nav["date"])
            data["nav"] = nav
    elif all(item is not None for item in (metric_file, nav_file, ic_file, group_file)):
        data = _abc_from_files(metric_file, nav_file, ic_file, group_file)
    else:
        with st.spinner("未找到 output/ 结果文件，正在现场计算 A/B/C 对照（首次约 20 秒）..."):
            try:
                data = compute_abc(DATA_STAMP)
            except Exception as exc:
                st.error(f"现场计算失败：{exc}（可先运行 python run.py 生成 output/ 表格）")
                return

    window = data.get("window") or (summary or {}).get("design", {}).get("common_window")
    if window:
        st.caption(f"A/B/C 共同有效样本：{window}；同一套标签、截尾、分组与 5 日调仓口径。")
    else:
        st.caption("A/B/C 共同有效样本：三因子与未来 5 日标签同时可得的交易日。")
    st.caption(f"结果来源：{data.get('source', '—')}")

    st.markdown("#### 组合绩效对照")
    metrics_frame = _ordered_abc(data["metrics"])
    columns = ["label", "total_return", "annual_return", "annual_volatility", "sharpe",
               "max_drawdown", "avg_daily_turnover", "total_cost", "trades"]
    display = metrics_frame[[column for column in columns if column in metrics_frame.columns]].rename(
        columns={"label": "方案", "total_return": "区间收益", "annual_return": "年化收益",
                 "annual_volatility": "年化波动", "sharpe": "Sharpe", "max_drawdown": "最大回撤",
                 "avg_daily_turnover": "日均换手", "total_cost": "累计费用（元）", "trades": "调仓日数"})
    display = _fmt_table(display, {"区间收益": "pct2", "年化收益": "pct2", "年化波动": "pct2",
                                   "Sharpe": "num2", "最大回撤": "pct2", "日均换手": "pct1",
                                   "累计费用（元）": "money", "调仓日数": "int"})
    st.dataframe(display, hide_index=True, **STRETCH)

    st.markdown("#### IC / Rank IC 对照")
    ic_frame = _ordered_abc(data["ic"])
    ic_display = ic_frame[["label", "ic_mean", "rank_ic_mean", "ic_nw_t", "rank_ic_nw_t",
                           "q5_minus_q1", "spread_nw_t", "days"]].rename(
        columns={"label": "方案", "ic_mean": "IC 均值", "rank_ic_mean": "Rank IC 均值",
                 "ic_nw_t": "IC NW t", "rank_ic_nw_t": "Rank IC NW t",
                 "q5_minus_q1": "Q5−Q1", "spread_nw_t": "价差 NW t", "days": "有效天数"})
    ic_display = _fmt_table(ic_display, {"IC 均值": "num4", "Rank IC 均值": "num4",
                                         "IC NW t": "num2", "Rank IC NW t": "num2",
                                         "Q5−Q1": "pct2", "价差 NW t": "num2", "有效天数": "int"})
    st.dataframe(ic_display, hide_index=True, **STRETCH)
    st.caption("IC 为逐日截面 Pearson；Rank IC 为 Spearman；NW t 使用 Newey-West 滞后 5 期（5 日重叠标签）。")

    chart_rows = [{"方案": ABC_LABELS.get(row["variant"], row["variant"]),
                   "指标": "IC 均值", "数值": row["ic_mean"]}
                  for _, row in ic_frame.iterrows() if pd.notna(row["ic_mean"])]
    chart_rows += [{"方案": ABC_LABELS.get(row["variant"], row["variant"]),
                    "指标": "Rank IC 均值", "数值": row["rank_ic_mean"]}
                   for _, row in ic_frame.iterrows() if pd.notna(row["rank_ic_mean"])]
    if chart_rows:
        charm = px.bar(pd.DataFrame(chart_rows), x="方案", y="数值", color="指标", barmode="group",
                       color_discrete_sequence=[GREEN, ORANGE])
        charm.update_layout(height=300, template="plotly_white",
                            margin=dict(l=0, r=0, t=25, b=0), legend=dict(orientation="h", y=1.15))
        st.plotly_chart(charm, **STRETCH)

    groups = data.get("groups")
    if groups is not None and not groups.empty:
        st.markdown("#### 五分组平均未来 5 日收益")
        chart = groups.groupby(["variant", "group"], as_index=False)["return"].mean()
        figure = go.Figure()
        for variant in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C):
            part = chart[chart["variant"] == variant].sort_values("group")
            if part.empty:
                continue
            figure.add_trace(go.Bar(x=[f"Q{int(group)}" for group in part["group"]],
                                    y=part["return"],
                                    name=ABC_LABELS.get(variant, variant),
                                    marker_color=ABC_COLORS.get(variant, GRAY)))
        figure.update_layout(barmode="group", height=330, template="plotly_white",
                             margin=dict(l=0, r=0, t=25, b=0),
                             legend=dict(orientation="h", y=1.15),
                             yaxis_title="平均未来 5 日收益")
        st.plotly_chart(figure, **STRETCH)

    st.markdown("#### 累计净值（A / B / C）")
    nav = data.get("nav")
    if nav is None or nav.empty:
        st.info("缺少 output/nav_abc.csv；可点击下方按钮现场回放三条净值曲线。")
        if st.button("现场回放 A/B/C 净值", key="abc_nav_live"):
            with st.spinner("正在现场回放 A/B/C 净值（约 20 秒）..."):
                try:
                    data = compute_abc(DATA_STAMP)
                    nav = data["nav"]
                except Exception as exc:
                    st.error(f"回放失败：{exc}")
                    nav = None
    if nav is not None and not nav.empty:
        figure = go.Figure()
        for variant in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C):
            part = nav[nav["variant"] == variant].sort_values("date")
            if part.empty:
                continue
            wealth = part["nav"] / part["nav"].iloc[0]
            figure.add_trace(go.Scatter(x=part["date"], y=wealth,
                                        name=ABC_LABELS.get(variant, variant),
                                        line=dict(color=ABC_COLORS.get(variant, GRAY), width=2)))
        st.plotly_chart(chart_layout(figure, height=360, title="起始净值 = 1"), **STRETCH)
        st.caption("净值为扣费后（买 10 bp / 卖 12 bp 主口径），t+1 开盘成交、收盘估值。")


# ---------------------------------------------------------------------------
# 增量检验
# ---------------------------------------------------------------------------
def _fama_from_summary(summary: dict) -> pd.DataFrame:
    rows = []
    for spec, block in (summary.get("fama_macbeth") or {}).items():
        for term in block.get("terms", []):
            rows.append({"spec": spec, "term": term.get("term"), "mean": term.get("mean"),
                         "nw_t": term.get("nw_t"),
                         "positive_share": term.get("positive_share"),
                         "days": block.get("days"), "avg_r2": block.get("avg_r2")})
    return pd.DataFrame(rows)


def render_incremental(summary: dict | None) -> None:
    correlation = _out("correlation_daily.csv")
    residual = _out("residual_daily.csv")
    fama = _out("fama_macbeth.csv")
    corr_summary = None
    resid_summary = None
    source = "output/ 文件"
    if correlation is None and residual is None and fama is None:
        if summary and any(key in summary for key in ("correlation", "residual", "fama_macbeth")):
            source = "output/summary.json"
            corr_summary = summary.get("correlation") or {}
            resid_summary = summary.get("residual") or {}
            fama = _fama_from_summary(summary)
        else:
            st.warning("未找到 output/correlation_daily.csv、residual_daily.csv、fama_macbeth.csv；"
                       "可现场计算增量检验（约 20 秒）。")
            if st.button("现场计算增量检验", key="incremental_live"):
                with st.spinner("正在计算相关性、残差诊断与 Fama-MacBeth..."):
                    try:
                        live = compute_incremental(DATA_STAMP)
                    except Exception as exc:
                        st.error(f"现场计算失败：{exc}")
                        return
                correlation = live["correlation"]
                residual = live["residual"]
                corr_summary = live["correlation_summary"]
                resid_summary = live["residual_summary"]
                fama = live["fama_macbeth"]
                source = "现场计算"
            else:
                return
    if correlation is not None:
        correlation["date"] = pd.to_datetime(correlation["date"])
        corr_summary = C.correlation_summary(correlation)
    if residual is not None:
        residual["date"] = pd.to_datetime(residual["date"])
        resid_summary = {
            "resid_ic_mean": float(residual["resid_ic"].mean()),
            "resid_ic_nw_t": C.nw_tstat(residual["resid_ic"]),
            "resid_rank_ic_mean": float(residual["resid_rank_ic"].mean()),
            "resid_rank_ic_nw_t": C.nw_tstat(residual["resid_rank_ic"]),
            "raw_ic_mean": float(residual["raw_ic"].mean()),
            "raw_rank_ic_mean": float(residual["raw_rank_ic"].mean()),
            "beta_on_A_mean": float(residual["beta_on_A"].mean()),
            "avg_r2": float(residual["r2"].mean()),
            "days": int(len(residual))}
    st.caption(f"增量检验结果来源：{source}。")

    st.markdown("#### 1. A 与 B 的每日截面相关性")
    if corr_summary:
        metric_cards([
            ("平均 Spearman", _num(corr_summary.get("spearman_mean"), 4), "A/B 逐日截面排序相关"),
            ("平均 Pearson", _num(corr_summary.get("pearson_mean"), 4), None),
            ("正相关占比", _pct(corr_summary.get("positive_share"), 1), None),
            ("|ρ| > 0.5 占比", _pct(corr_summary.get("high_corr_share"), 1), None),
            ("有效天数", _num(corr_summary.get("days"), 0), None),
        ])
        st.caption(f"Spearman 范围 {_num(corr_summary.get('min'), 3)} ~ {_num(corr_summary.get('max'), 3)}；"
                   "相关性越低，两因子信息越独立。")
    if correlation is not None and not correlation.empty:
        figure = go.Figure()
        figure.add_trace(go.Scatter(x=correlation["date"], y=correlation["spearman"],
                                    name="逐日 Spearman", line=dict(color=GREEN, width=1.1),
                                    opacity=0.5))
        rolling = correlation.set_index("date")["spearman"].rolling(60, min_periods=20).mean()
        figure.add_trace(go.Scatter(x=rolling.index, y=rolling, name="60 日均值",
                                    line=dict(color=ORANGE, width=2.2)))
        st.plotly_chart(chart_layout(figure, height=320, title="A 与 B 的日度截面相关性"),
                        **STRETCH)
        yearly = (correlation.assign(year=correlation["date"].dt.year)
                  .groupby("year")[["pearson", "spearman"]].mean().reset_index())
        yearly["year"] = yearly["year"].astype(str)
        st.dataframe(_fmt_table(yearly.rename(columns={"year": "年份", "pearson": "Pearson 均值",
                                                      "spearman": "Spearman 均值"}),
                                {"Pearson 均值": "num3", "Spearman 均值": "num3"}),
                     hide_index=True, **STRETCH)

    st.markdown("#### 2. B 对 A 的残差 IC（剔除基准线性暴露）")
    if resid_summary:
        metric_cards([
            ("原始 Rank IC（B）", _num(resid_summary.get("raw_rank_ic_mean"), 4), None),
            ("残差 Rank IC", _num(resid_summary.get("resid_rank_ic_mean"), 4), "剔除对 A 的线性暴露后"),
            ("残差 Rank IC NW t", _num(resid_summary.get("resid_rank_ic_nw_t"), 2), "Newey-West 滞后 5 期"),
            ("对 A 的 β 均值", _num(resid_summary.get("beta_on_A_mean"), 3), None),
            ("平均 R²", _num(resid_summary.get("avg_r2"), 3), None),
        ])
        compare = pd.DataFrame([
            {"口径": "原始 B", "Rank IC 均值": resid_summary.get("raw_rank_ic_mean"),
             "IC 均值": resid_summary.get("raw_ic_mean")},
            {"口径": "残差 B⊥A", "Rank IC 均值": resid_summary.get("resid_rank_ic_mean"),
             "IC 均值": resid_summary.get("resid_ic_mean")},
        ])
        chart = pd.melt(compare, id_vars="口径", var_name="指标", value_name="数值")
        figure = px.bar(chart, x="口径", y="数值", color="指标", barmode="group",
                        color_discrete_sequence=[GREEN, ORANGE])
        figure.update_layout(height=300, template="plotly_white",
                             margin=dict(l=0, r=0, t=25, b=0), legend=dict(orientation="h", y=1.15))
        st.plotly_chart(figure, **STRETCH)
        if residual is not None and not residual.empty:
            figure = go.Figure()
            figure.add_trace(go.Scatter(x=residual["date"], y=residual["raw_rank_ic"],
                                        name="原始 Rank IC", line=dict(color=GRAY, width=1)))
            rolling = residual.set_index("date")["resid_rank_ic"].rolling(60, min_periods=20).mean()
            figure.add_trace(go.Scatter(x=rolling.index, y=rolling, name="残差 Rank IC（60 日均值）",
                                        line=dict(color=GREEN, width=2.2)))
            st.plotly_chart(chart_layout(figure, height=320, title="原始 vs 残差 Rank IC"),
                            **STRETCH)
        st.caption("残差 B⊥A 只剔除与基准的线性暴露，是“是否提供增量信息”的直接检验之一。")
    else:
        empty_hint("暂无残差诊断结果。")

    st.markdown("#### 3. Fama-MacBeth 截面回归系数")
    if fama is not None and not fama.empty:
        fama = fama.copy()
        fama["spec"] = fama["spec"].astype(str)
        fama["term"] = fama["term"].astype(str)
        required = [spec for spec in REQUIRED_FM_SPECS if spec in set(fama["spec"])]
        ordered = required + [spec for spec in fama["spec"].unique() if spec not in required]
        table = fama[fama["spec"].isin(ordered)].copy()
        table["规范"] = table["spec"].map(SPEC_LABELS).fillna(table["spec"])
        table["变量"] = table["term"].map(TERM_LABELS).fillna(table["term"])
        table["系数（均值 ± NW t）"] = table.apply(
            lambda row: f"{_num(row['mean'], 5)}（t={_num(row['nw_t'], 2)}）", axis=1)
        table["正系数占比"] = table["positive_share"].map(lambda value: _pct(value, 1))
        table["有效天数"] = table["days"].map(lambda value: _num(value, 0))
        table["平均 R²"] = table["avg_r2"].map(lambda value: _num(value, 3))
        main = table[table["spec"].isin(required)]
        st.dataframe(main[["规范", "变量", "系数（均值 ± NW t）", "正系数占比", "有效天数", "平均 R²"]],
                     hide_index=True, **STRETCH)
        others = table[~table["spec"].isin(required)]
        if not others.empty:
            with st.expander("其他控制变量设定"):
                st.dataframe(others[["规范", "变量", "系数（均值 ± NW t）", "正系数占比",
                                     "有效天数", "平均 R²"]],
                             hide_index=True, **STRETCH)
        st.caption("被解释变量为未来 5 日复权收益；逐日截面回归后对系数做 Newey-West（滞后 5 期）t 检验。"
                   "A_plus_B 中 B 的系数若显著为正，说明换手率在基准之外仍有解释力。")
    else:
        empty_hint("暂无 Fama-MacBeth 结果。")


# ---------------------------------------------------------------------------
# 稳健性
# ---------------------------------------------------------------------------
def render_robustness(summary: dict | None) -> None:
    st.caption("四个稳健性维度来自 run.py 全流程；优先读取 output/ 表格，缺失时可现场计算。")
    choice = st.radio("选择要查看的稳健性维度",
                      ["时间子区间", "成本情景", "市场状态", "参数窗口"],
                      horizontal=True, key="robust_choice")

    if choice == "时间子区间":
        frame = _out("period_analysis.csv")
        if frame is None and summary:
            frame = pd.DataFrame(summary.get("periods") or [])
            if frame.empty:
                frame = None
        if frame is None:
            st.warning("未找到 output/period_analysis.csv。")
            if st.button("现场计算时间子区间稳健性", key="live_periods"):
                with st.spinner("正在计算开发/留出与分年度子区间..."):
                    try:
                        frame = compute_periods(DATA_STAMP)
                    except Exception as exc:
                        st.error(f"现场计算失败：{exc}")
                        frame = None
            if frame is None:
                return
        display = frame.rename(columns={
            "period": "区间", "label": "方案", "annual_return": "年化收益", "sharpe": "Sharpe",
            "max_drawdown": "最大回撤", "rank_ic_mean": "Rank IC", "rank_ic_nw_t": "Rank IC NW t",
            "q5_minus_q1": "Q5−Q1", "spread_nw_t": "价差 NW t", "days": "有效天数"})
        keep = [column for column in ["区间", "方案", "年化收益", "Sharpe", "最大回撤",
                                      "Rank IC", "Rank IC NW t", "Q5−Q1", "价差 NW t", "有效天数"]
                if column in display.columns]
        display = _fmt_table(display[keep],
                             {"年化收益": "pct2", "Sharpe": "num2", "最大回撤": "pct2",
                              "Rank IC": "num4", "Rank IC NW t": "num2", "Q5−Q1": "pct2",
                              "价差 NW t": "num2", "有效天数": "int"})
        st.dataframe(display, hide_index=True, **STRETCH)
        st.caption("开发区间 2023-01-03 ~ 2024-12-31；留出区间 2025-01-01 ~ 2026-11-27。回测口径与主表一致。")

    elif choice == "成本情景":
        frame = _out("cost_sensitivity.csv")
        if frame is None and summary:
            frame = pd.DataFrame(summary.get("cost") or [])
            if frame.empty:
                frame = None
        if frame is None:
            st.warning("未找到 output/cost_sensitivity.csv。")
            if st.button("现场计算成本情景", key="live_cost"):
                with st.spinner("正在跑 0 / 10-12 / 30 bp 三组成本情景..."):
                    try:
                        frame = compute_cost(DATA_STAMP)
                    except Exception as exc:
                        st.error(f"现场计算失败：{exc}")
                        frame = None
            if frame is None:
                return
        figure = px.bar(frame, x="cost_scenario", y="annual_return", color="label", barmode="group",
                        labels={"cost_scenario": "成本情景", "annual_return": "年化收益", "label": "方案"},
                        color_discrete_sequence=SERIES)
        figure.update_layout(height=320, template="plotly_white", margin=dict(l=0, r=0, t=25, b=0),
                             legend=dict(orientation="h", y=1.15))
        st.plotly_chart(figure, **STRETCH)
        display = frame[["label", "cost_scenario", "total_return", "annual_return", "sharpe",
                         "max_drawdown", "avg_daily_turnover", "total_cost"]].rename(columns={
            "label": "方案", "cost_scenario": "成本情景", "total_return": "区间收益",
            "annual_return": "年化收益", "sharpe": "Sharpe", "max_drawdown": "最大回撤",
            "avg_daily_turnover": "日均换手", "total_cost": "累计费用（元）"})
        display = _fmt_table(display, {"区间收益": "pct2", "年化收益": "pct2", "Sharpe": "num2",
                                       "最大回撤": "pct2", "日均换手": "pct1",
                                       "累计费用（元）": "money"})
        st.dataframe(display, hide_index=True, **STRETCH)
        st.caption("主口径买入 10 bp / 卖出 12 bp；0 bp 为无摩擦上界，30 bp 为压力情景。")

    elif choice == "市场状态":
        state_ic = _out("state_ic.csv")
        state_perf = _out("state_perf.csv")
        if state_ic is None and summary:
            candidate = pd.DataFrame(summary.get("state_ic") or [])
            state_ic = candidate if not candidate.empty else None
        if state_perf is None and summary:
            candidate = pd.DataFrame(summary.get("state_perf") or [])
            state_perf = candidate if not candidate.empty else None
        if state_ic is None and state_perf is None:
            st.warning("未找到 output/state_ic.csv 与 state_perf.csv。")
            if st.button("现场计算市场状态稳健性", key="live_state"):
                with st.spinner("正在按等权指数 20 日涨跌划分市场状态..."):
                    try:
                        state_ic, state_perf = compute_state(DATA_STAMP)
                    except Exception as exc:
                        st.error(f"现场计算失败：{exc}")
                        state_ic = state_perf = None
            if state_ic is None and state_perf is None:
                return
        st.caption("市场状态按 20 只股票等权组合的 20 日累计收益划分：> 0 为上涨，否则为下跌。")
        if state_ic is not None and not state_ic.empty:
            st.markdown("**因子有效性（分市场状态）**")
            display = state_ic.rename(columns={
                "label": "方案", "state": "市场状态", "rank_ic_mean": "Rank IC",
                "rank_ic_nw_t": "Rank IC NW t", "q5_minus_q1": "Q5−Q1",
                "spread_nw_t": "价差 NW t", "days": "有效天数"})
            keep = [column for column in ["市场状态", "方案", "Rank IC", "Rank IC NW t",
                                          "Q5−Q1", "价差 NW t", "有效天数"] if column in display.columns]
            st.dataframe(_fmt_table(display[keep],
                                    {"Rank IC": "num4", "Rank IC NW t": "num2", "Q5−Q1": "pct2",
                                     "价差 NW t": "num2", "有效天数": "int"}),
                         hide_index=True, **STRETCH)
        if state_perf is not None and not state_perf.empty:
            st.markdown("**组合绩效（分市场状态）**")
            display = state_perf.rename(columns={
                "label": "方案", "state": "市场状态", "days": "天数", "annual_return": "年化收益",
                "annual_volatility": "年化波动", "sharpe": "Sharpe",
                "total_return_share": "状态内区间收益"})
            keep = [column for column in ["市场状态", "方案", "天数", "年化收益", "年化波动",
                                          "Sharpe", "状态内区间收益"] if column in display.columns]
            st.dataframe(_fmt_table(display[keep],
                                    {"年化收益": "pct2", "年化波动": "pct2", "Sharpe": "num2",
                                     "状态内区间收益": "pct2", "天数": "int"}),
                         hide_index=True, **STRETCH)

    else:
        frame = _out("window_sensitivity.csv")
        if frame is None and summary:
            frame = pd.DataFrame(summary.get("windows") or [])
            if frame.empty:
                frame = None
        if frame is None:
            st.warning("未找到 output/window_sensitivity.csv。")
            if st.button("现场计算参数窗口稳健性", key="live_windows"):
                with st.spinner("正在计算 5/20/60/120 日与总股本口径..."):
                    try:
                        frame = compute_windows(DATA_STAMP)
                    except Exception as exc:
                        st.error(f"现场计算失败：{exc}")
                        frame = None
            if frame is None:
                return
        display = frame.rename(columns={
            "window": "窗口", "period": "区间", "rank_ic_mean": "Rank IC",
            "rank_ic_nw_t": "Rank IC NW t", "q5_minus_q1": "Q5−Q1",
            "spread_nw_t": "价差 NW t", "days": "有效天数"}).drop(columns=["factor"], errors="ignore")
        keep = [column for column in ["窗口", "区间", "Rank IC", "Rank IC NW t",
                                      "Q5−Q1", "价差 NW t", "有效天数"] if column in display.columns]
        st.dataframe(_fmt_table(display[keep],
                                {"Rank IC": "num4", "Rank IC NW t": "num2", "Q5−Q1": "pct2",
                                 "价差 NW t": "num2", "有效天数": "int"}),
                     hide_index=True, **STRETCH)
        st.caption("20 日窗口为主因子冻结设定；其余窗口仅作参数稳健性报告，不据此切换主因子。")


# ---------------------------------------------------------------------------
# 渲染依赖数据的标签页
# ---------------------------------------------------------------------------
summary = _read_json(str(OUTPUT / "summary.json"), OUTPUT_STAMP)
if data_ok:
    with tabs[0]:
        render_overview(selection)
    with tabs[2]:
        render_abc(summary)
    with tabs[3]:
        render_incremental(summary)
    with tabs[4]:
        render_robustness(summary)
else:
    with tabs[0]:
        st.error("无法载入价格 / 换手率快照，总览不可用。")
    with tabs[2]:
        st.error("无法载入数据，A/B/C 对照不可用。")
    with tabs[3]:
        st.error("无法载入数据，增量检验不可用。")
    with tabs[4]:
        st.error("无法载入数据，稳健性不可用。")

st.divider()
st.caption(LIMITATION)
