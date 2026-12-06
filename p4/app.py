"""Project 4 · 我怎样理解股市 —— Streamlit page for the unified platform.

Run standalone:
    python -m streamlit run app.py

The page reads the frozen evidence in ``output/`` and ``data/seed/``; it never
touches the network.  Q3 lets the visitor replace the reconstructed trade with
their own entry/sell dates and trailing-stop parameter and see the comparison
recomputed on the real price series.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

_P4 = Path(__file__).resolve().parent
if str(_P4) not in sys.path:
    sys.path.insert(0, str(_P4))

from marketlab import data as D  # noqa: E402
from marketlab import research as R  # noqa: E402

try:
    st.set_page_config(page_title="Project 4 · 我怎样理解股市", page_icon="📉",
                       layout="wide", initial_sidebar_state="expanded")
except Exception:  # pragma: no cover - embedded in the unified entry
    pass

st.markdown("""
<style>
  .block-container {max-width: 1440px; padding-top: 1.4rem;}
  [data-testid="stSidebar"] {background:#f5f7f7;}
  h1,h2,h3 {letter-spacing:0; color:#16282a;}
  h1 {font-size:1.9rem!important;} h2 {font-size:1.3rem!important;}
  [data-testid="stMetric"] {background:#f5f7f7; border-top:2px solid #158477; padding:12px;}
  .subtle {color:#5e7274;font-size:.9rem;}
  .callout {background:#f3f7f6; border-left:3px solid #158477; padding:.7rem .9rem; color:#27484a;}
  .warn {background:#fbf4ea; border-left:3px solid #d17835; padding:.7rem .9rem; color:#5a4630;}
</style>
""", unsafe_allow_html=True)


def _stretch_kwargs() -> dict:
    try:
        major, minor = (int(part) for part in st.__version__.split(".")[:2])
    except (AttributeError, TypeError, ValueError):
        return {"use_container_width": True}
    return {"width": "stretch"} if (major, minor) >= (1, 49) else {"use_container_width": True}


STRETCH = _stretch_kwargs()
GREEN, ORANGE, RED, BLUE, GRAY = "#158477", "#d17835", "#b5483b", "#3f6f9f", "#658395"
SERIES = [GREEN, BLUE, ORANGE, "#7a4f9e", "#a34a4a", "#2f6f9f", "#8e6c3a"]

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
SUMMARY_PATH = OUTPUT / "summary.json"


@st.cache_data(show_spinner=False)
def load_summary() -> dict:
    return json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_index() -> pd.DataFrame:
    return D.load_index()


@st.cache_data(show_spinner=False)
def load_breadth() -> pd.DataFrame:
    return D.load_breadth()


@st.cache_data(show_spinner=False)
def load_stock_returns() -> pd.DataFrame:
    return pd.read_csv(OUTPUT / "stock_returns.csv", encoding="utf-8-sig")


@st.cache_data(show_spinner=False)
def load_sector_perf() -> pd.DataFrame:
    return pd.read_csv(OUTPUT / "sector_performance.csv", encoding="utf-8-sig")


@st.cache_data(show_spinner=False)
def load_events() -> pd.DataFrame:
    return pd.read_csv(OUTPUT / "event_study.csv", encoding="utf-8-sig")


@st.cache_data(show_spinner=False)
def load_sources() -> list[dict]:
    return D.load_sources()


@st.cache_data(show_spinner=False)
def load_case(code: str, entry: str, sell: str, end: str, stop: float) -> dict:
    config = D.load_config()
    config["case"].update({"code": code, "entry": entry, "sell": sell, "end": end,
                           "trailing_stop": stop})
    return R.case_study(D.load_case_stocks(), config)


def chart_layout(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    fig.update_layout(template="plotly_white", height=height, title=title,
                      margin=dict(l=10, r=10, t=48 if title else 20, b=10),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                      font=dict(color="#2b4a4c", size=12))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e4ecea")
    return fig


if not SUMMARY_PATH.exists():
    st.error("缺少 output/summary.json。请先在 p4/ 目录运行 `python run.py` 生成证据与报告。")
    st.stop()

summary = load_summary()
q1, q2, q3 = summary["q1"], summary["q2"], summary["q3"]
meta = summary["meta"]

# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("股市观察")
    st.caption("统一量化投研平台 · Project 4")
    st.divider()
    st.markdown(f"**数据截至** {meta['as_of']}")
    st.caption(f"{len(q1['indices'])} 个指数 · {len(load_sources())} 份公开材料 · 5,500+ 只个股")
    st.divider()
    st.markdown("**三问导航**")
    st.caption("① 为什么会跌  ② 怎样理解“趋势”  ③ 卖早之后怎么改")
    st.divider()
    st.caption("行情与资金：Tushare Pro；一手材料：国家统计局、上交所、公司公告、国常会。")

st.title("我怎样理解股市")
st.caption("Project 4 · 2026 年 9 月 4 日 — 12 月 4 日：一次三个月的下跌，三种看它的方式")

tabs = st.tabs(["总览", "Q1 现象与证据", "Q1 解释与判断", "Q2 收益与波动率",
                "Q3 模拟交易", "方法与复现"])

# ---------------------------------------------------------------------------
# 1. overview
# ---------------------------------------------------------------------------
with tabs[0]:
    cols = st.columns(4)
    sse = next(item for item in q1["indices"] if item["name"] == "上证综指")
    cyb = next(item for item in q1["indices"] if item["name"] == "创业板指")
    damage = q1["damage"]
    cols[0].metric("上证综指 · 3 个月", f"{sse['period_return']*100:.1f}%", "较 6 月峰值 -18.1%")
    cols[1].metric("创业板指 · 3 个月", f"{cyb['period_return']*100:.1f}%", "较 6 月峰值 -50.1%")
    cols[2].metric("个股中位数", f"{damage['median_return']*100:.1f}%", f"{damage['down_share']*100:.1f}% 下跌")
    cols[3].metric("上证漂移 t 值", f"{q2['estimates'][0]['t_stat']:.2f}", "不显著（p=0.27）")

    paths = pd.read_csv(OUTPUT / "index_paths.csv", encoding="utf-8-sig")
    paths["date"] = pd.to_datetime(paths["date"])
    keep = ["上证综指", "沪深300", "创业板指", "科创50", "中证1000"]
    fig = px.line(paths[paths["name"].isin(keep)], x="date", y="value", color="name",
                  color_discrete_sequence=SERIES, labels={"value": "2026-09-04 = 100", "name": ""})
    fig.add_hline(y=100, line_color=GRAY, line_width=1)
    for day, label in [("2026-09-17", "美联储加息"), ("2026-10-22", "创业板新低"),
                       ("2026-11-16", "英伟达冲击"), ("2026-11-27", "国常会"), ("2026-12-04", "微盘急跌")]:
        fig.add_vline(x=pd.Timestamp(day), line_dash="dot", line_color="#b9c9c5")
        fig.add_annotation(x=pd.Timestamp(day), y=108, text=label, showarrow=False,
                           font=dict(size=10, color=GRAY), textangle=-90)
    chart_layout(fig, "三个月的三段式下行：9 月走弱 → 10 月杀跌 → 11 月政策反弹 → 12 月再回落", 420)
    st.plotly_chart(fig, **STRETCH)

    st.markdown("""
<div class="callout">
<b>Q1 的判断</b>：这是一次“估值重置”，不是“增长崩塌”。全球加息抬升贴现率（9 月美联储加息、美债 2Y +42bp）、
两融与固收+赎回的去杠杆、高估值成长/周期股的拥挤交易解除，三者叠加；PMI 49.4% 说明国内增长并未失速。
指数跌幅被银行/权重掩盖：上证 -7.9%，但个股中位数 -18.5%、88.2% 下跌。
</div>
""", unsafe_allow_html=True)
    st.markdown("""
<div class="callout">
<b>Q2 的判断</b>：把三个月收益拆成漂移与波动后，四个指数的年化漂移都不显著（t = -1.58 ~ -0.56），
95% 置信区间宽到无法排除零漂移。真正可识别的是波动率抬升与回撤。不要把三个月下跌外推成长期趋势。
</div>
""", unsafe_allow_html=True)
    st.markdown("""
<div class="callout">
<b>Q3 的判断</b>：原操作（+19.4%）并不差，无条件持有（-6.1%）才差；持有 + 8% 移动止损（+23.3%）、
分批止盈（+22.0%）更好；换仓到“看起来更强”的股票（+8.3%）反而更差。改进是给平台增加条件单与机会成本面板。
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 2. Q1 evidence
# ---------------------------------------------------------------------------
with tabs[1]:
    st.subheader("现象：指数跌 8%，个股跌 18%")
    perf = pd.DataFrame(q1["indices"])
    show = perf[["name", "period_return", "sep", "oct", "nov", "dec", "drawdown_from_peak"]].copy()
    show.columns = ["指数", "3 个月", "9 月", "10 月", "11 月", "12 月初", "较峰值"]
    for column in show.columns[1:]:
        show[column] = (show[column] * 100).map(lambda value: f"{value:.1f}%")
    st.dataframe(show, hide_index=True, **STRETCH)

    left, right = st.columns([1.05, 0.95])
    with left:
        returns = load_stock_returns()
        hist = px.histogram(returns, x="ret", nbins=60, color_discrete_sequence=[BLUE],
                            labels={"ret": "区间收益"})
        hist.add_vline(x=returns["ret"].median(), line_color=RED, line_dash="dash",
                       annotation_text=f"中位数 {returns['ret'].median()*100:.1f}%",
                       annotation_position="top right")
        hist.update_xaxes(tickformat=".0%")
        chart_layout(hist, "5,541 只个股的三个月收益分布", 360)
        st.plotly_chart(hist, **STRETCH)
    with right:
        breadth = load_breadth()
        window = breadth[(breadth["date"] >= R.START) & (breadth["date"] <= R.END)].copy()
        window["up_ratio"] = window["n_up"] / window["n_stocks"] * 100
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(x=window["date"], y=window["up_ratio"], name="上涨占比",
                             marker_color=[GREEN if value >= 50 else RED for value in window["up_ratio"]]),
                      secondary_y=False)
        fig.add_trace(go.Scatter(x=window["date"], y=window["pct_above_ma20"], name="站上 20 日线",
                                 line=dict(color=BLUE, width=1.6)), secondary_y=True)
        fig.add_hline(y=50, line_color=GRAY, line_width=1)
        chart_layout(fig, "宽度：60 天里只有 23 天上涨家数过半", 360)
        st.plotly_chart(fig, **STRETCH)

    st.subheader("结构：银行是唯一上涨的行业")
    sector = load_sector_perf()
    sector = sector[["l1_name", "period_return", "avg_up_ratio", "ret_09", "ret_10", "ret_11", "ret_12"]].copy()
    sector.columns = ["行业", "3 个月", "平均上涨占比", "9 月", "10 月", "11 月", "12 月"]
    for column in ["3 个月", "9 月", "10 月", "11 月", "12 月"]:
        sector[column] = (sector[column] * 100).map(lambda value: f"{value:.1f}%")
    sector["平均上涨占比"] = sector["平均上涨占比"].map(lambda value: f"{value:.1f}%")
    st.dataframe(sector, hide_index=True, **STRETCH)

    st.subheader("资金与外部：两融去杠杆，美债上行")
    flows = q1["flows"]
    cols = st.columns(4)
    cols[0].metric("两融余额", f"{flows['margin']['end_tn']:.2f} 万亿",
                   f"较峰值 {flows['margin']['from_peak_yi']:,.0f} 亿")
    cols[1].metric("美债 2Y", f"{flows['rates']['us2_end']:.2f}%",
                   f"{flows['rates']['us2_end']-flows['rates']['us2_start']:+.2f}pp")
    cols[2].metric("美债 10Y", f"{flows['rates']['us10_end']:.2f}%",
                   f"{flows['rates']['us10_end']-flows['rates']['us10_start']:+.2f}pp")
    cols[3].metric("USDCNH", f"{flows['rates']['usdcnh_end']:.2f}",
                   f"{(flows['rates']['usdcnh_end']/flows['rates']['usdcnh_start']-1)*100:+.1f}%")

    margin = D.load_margin()
    yields = D.load_us_yields()
    fig = make_subplots(rows=1, cols=2, subplot_titles=("两融余额（万亿元）", "美国 2Y / 10Y 收益率（%）"))
    fig.add_trace(go.Scatter(x=margin["date"], y=margin["rzye_tn"], name="两融余额",
                             line=dict(color=RED, width=1.8)), row=1, col=1)
    fig.add_trace(go.Scatter(x=yields["date"], y=yields["y2"], name="美国 2Y",
                             line=dict(color=ORANGE, width=1.6)), row=1, col=2)
    fig.add_trace(go.Scatter(x=yields["date"], y=yields["y10"], name="美国 10Y",
                             line=dict(color=BLUE, width=1.6)), row=1, col=2)
    chart_layout(fig, "两融：2.63 → 2.20 万亿；美债：2Y +42bp、10Y +23bp", 380)
    st.plotly_chart(fig, **STRETCH)

    st.subheader("时间线：从 9 月加息到 11 月国常会")
    events = load_events()
    events = events[["date", "effective_date", "category", "event", "sse", "创业板指", "银行", "电子"]].copy()
    events.columns = ["日期", "生效日", "类别", "事件", "上证 (%)", "创业板 (%)", "银行 (%)", "电子 (%)"]
    st.dataframe(events, hide_index=True, **STRETCH)

# ---------------------------------------------------------------------------
# 3. Q1 interpretations
# ---------------------------------------------------------------------------
with tabs[2]:
    st.subheader("四种解释：证据、反例与判断")
    hypotheses = [
        ("H1 全球利率冲击 → 主因之一",
         "9/17 美联储加息；2Y +42bp、10Y +23bp；KOSPI -21.6%、HSI -13.2%、Nasdaq -8.8%；高估值成长跌幅最大。",
         "A 股 9—10 月已先跌；银行/红利 +4.8%；与纳指日相关仅 0.37。", "抬升贴现率的主因之一，但不是全部。"),
        ("H2 内部去杠杆 / 赎回 → 放大器",
         "两融较峰值 -4,252 亿；固收+赎回；成交缩量；小盘/微盘跌幅最深。",
         "SHIBOR 下行 5bp；北向净流入；ETF 份额大增。", "把估值冲击变成流动性负反馈的放大器。"),
        ("H3 基本面 / 盈利 → 局部、次要",
         "宁德时代增收不增利；PPI 代理 46.3；PMI 49.4 < 50。",
         "PMI 仅小幅走弱；非制造业 49.7；政策后快速反弹。", "不是增长崩塌，分子只是局部拖累。"),
        ("H4 政策与结构切换 → 决定反弹形态",
         "11/27 国常会；11/30 上证 +1.89%；11 月科创50 +22.5%。",
         "12/04 微盘股再跌；反弹窄、脆弱。", "改变反弹的形态，不改变估值约束。"),
    ]
    for title, support, against, verdict in hypotheses:
        with st.expander(title, expanded=True):
            st.markdown(f"**支持**：{support}")
            st.markdown(f"**反例/疑点**：{against}")
            st.markdown(f"**判断**：<span style='color:#158477'>{verdict}</span>", unsafe_allow_html=True)

    st.markdown("""
<div class="callout">
<b>结论</b>：这是一次估值重置，不是增长崩塌。起点是全球加息周期（9 月）与拥挤的 AI/成长交易；10 月的两融去杠杆、
赎回与宁德时代业绩杀把回撤放大；11 月的美国 CPI、英伟达、日韩科技股冲击触发最后一轮急跌；11 月 27 日国常会与
汇金类“平准基金”预期带来 V 型反弹，但 12 月 4 日微盘股急跌说明反弹是窄的、脆弱的。
</div>
""", unsafe_allow_html=True)

    st.subheader("什么会改变我的判断")
    st.markdown("""
- **从估值重置转为基本面下行**：12 月 PMI/PPI 继续下滑、盈利下修扩散、ETF 转为净流出、两融跌破 1.8 万亿、美债 10Y 再上破 5.3%。
- **修复延续**：ETF 持续流入、两融企稳、美债回落、PMI 回到 50 以上。
""")

    st.subheader("数据说明")
    st.markdown("""
- 指数与个股：Tushare Pro 日频快照（截至 2026-12-04），复权后计算。
- 一手材料：国家统计局 11 月 PMI（2026-12-01 09:30）、上交所周度运行数据（2026-12-04 18:51）、
  英伟达公告（2026-11-12 22:00）、国常会（2026-11-27 20:15）。
- 二手材料：华创证券、东吴证券、财联社、金融界、新浪财经等，完整列表见“方法与复现”。
""")

# ---------------------------------------------------------------------------
# 4. Q2 SDE
# ---------------------------------------------------------------------------
with tabs[3]:
    st.subheader("把三个月收益拆成“漂移 + 扩散”")
    st.markdown(r"""
把指数对数价格写成 $dX_t = \mu\,dt + \sigma\,dW_t$，其中 $\mu$ 是漂移（趋势），$\sigma$ 是波动率（扩散）。
用日对数收益 $r_t$ 估计 $\hat\mu=\mathrm{mean}(r_t)$、$\hat\sigma=\mathrm{std}(r_t)$，
标准误 $\mathrm{SE}(\hat\mu)=\hat\sigma/\sqrt{n}$，$t=\hat\mu/\mathrm{SE}$。
""")
    estimates = pd.DataFrame(q2["estimates"])
    table = estimates[["name", "total_return", "mu_ann", "sigma_ann", "t_stat", "p_value",
                       "ci_low", "ci_high", "mdd"]].copy()
    table.columns = ["指数", "3 月收益", "年化 μ", "年化 σ", "t", "p", "CI 下界", "CI 上界", "最大回撤"]
    for column in ["3 月收益", "年化 μ", "年化 σ", "CI 下界", "CI 上界", "最大回撤"]:
        table[column] = (table[column] * 100).map(lambda value: f"{value:.1f}%")
    table["t"] = table["t"].map(lambda value: f"{value:.2f}")
    table["p"] = table["p"].map(lambda value: f"{value:.2f}")
    st.dataframe(table, hide_index=True, **STRETCH)

    cols = st.columns(4)
    cols[0].metric("t 值（上证 / 创业板）", "-1.10 / -1.48", "均不显著")
    cols[1].metric("μ 的 95% CI（创业板）", "[-332%, +47%]", "年化")
    cols[2].metric("零漂移下 P(≤实际)", "14% / 7%", "上证 / 创业板")
    cols[3].metric("20 日 μ 翻转", "-265% → -58%", "10 月 → 11 月（创业板）")

    rolling = pd.read_csv(OUTPUT / "sde_rolling.csv", encoding="utf-8-sig")
    rolling["date"] = pd.to_datetime(rolling["date"])
    left, right = st.columns(2)
    with left:
        fig = px.line(rolling[rolling["name"].isin(["上证综指", "创业板指"])], x="date", y="sigma_ann",
                      color="name", color_discrete_sequence=[GREEN, RED],
                      labels={"sigma_ann": "年化波动率", "name": ""})
        fig.update_yaxes(tickformat=".0%")
        chart_layout(fig, "20 日滚动年化波动率：11 月显著抬升", 340)
        st.plotly_chart(fig, **STRETCH)
    with right:
        fig = px.line(rolling[rolling["name"].isin(["上证综指", "创业板指"])], x="date", y="mu_ann",
                      color="name", color_discrete_sequence=[GREEN, RED],
                      labels={"mu_ann": "年化漂移", "name": ""})
        fig.add_hline(y=0, line_color=GRAY, line_width=1)
        fig.update_yaxes(tickformat=".0%")
        chart_layout(fig, "20 日滚动年化漂移：方向极不稳定", 340)
        st.plotly_chart(fig, **STRETCH)

    st.subheader("零漂移下的 60 日收益分布")
    sim = q2["simulation"]
    rng = np.random.default_rng(20261204)
    estimates_index = estimates.set_index("name")
    fig = make_subplots(rows=1, cols=2, subplot_titles=("上证综指", "创业板指"))
    for column, name in enumerate(("上证综指", "创业板指"), start=1):
        sigma = float(estimates_index.loc[name, "sigma_daily"])
        n = int(estimates_index.loc[name, "n_days"])
        terminal = (rng.normal(0.0, sigma, size=(20000, n)).cumsum(axis=1)[:, -1])
        fig.add_trace(go.Histogram(x=np.exp(terminal) - 1, nbinsx=70, name=name,
                                   marker_color=BLUE, opacity=0.75, showlegend=False), row=1, col=column)
        observed = sim[name]["observed_return"]
        fig.add_vline(x=observed, line_color=RED, line_dash="dash", row=1, col=column,
                      annotation_text=f"实际 {observed*100:.1f}%", annotation_position="top right")
    fig.update_xaxes(tickformat=".0%")
    chart_layout(fig, "零漂移、按估计波动率模拟 2 万条路径", 360)
    st.plotly_chart(fig, **STRETCH)

    st.markdown("""
<div class="callout">
<b>Q2 的判断</b>：三个月的数据几乎不能告诉你“趋势”是什么，但能告诉你“波动率变了”。
从“预测趋势”转向“管理状态”：看波动率、杠杆、资金流与政策，用波动率缩放仓位、用规则管理风险，
而不是用叙事管理情绪。
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 5. Q3 case
# ---------------------------------------------------------------------------
with tabs[4]:
    st.subheader("一次“卖早”：卖出后又涨 16.7%，然后跌回去")
    config = D.load_config()
    meta_stock = D.load_stock_meta().set_index("ts_code")
    universe = config["case_universe"]
    names = {code: meta_stock.loc[code, "name"] if code in meta_stock.index else code for code in universe}

    control_cols = st.columns(5)
    code = control_cols[0].selectbox("股票", universe, index=universe.index(config["case"]["code"]),
                                     format_func=lambda item: f"{names[item]}（{item}）")
    entry = control_cols[1].date_input("买入日", value=pd.Timestamp(config["case"]["entry"]).date(),
                                       min_value=pd.Timestamp("2026-03-02").date(),
                                       max_value=pd.Timestamp("2026-11-30").date())
    sell = control_cols[2].date_input("卖出日", value=pd.Timestamp(config["case"]["sell"]).date(),
                                      min_value=pd.Timestamp("2026-03-02").date(),
                                      max_value=pd.Timestamp("2026-12-04").date())
    end = control_cols[3].date_input("评价日", value=pd.Timestamp(config["case"]["end"]).date(),
                                     min_value=pd.Timestamp("2026-06-01").date(),
                                     max_value=pd.Timestamp("2026-12-04").date())
    stop = control_cols[4].slider("移动止损（%）", 3, 20, int(config["case"]["trailing_stop"] * 100), 1) / 100

    if not (pd.Timestamp(entry) < pd.Timestamp(sell) < pd.Timestamp(end)):
        st.warning("请保证：买入日 < 卖出日 < 评价日。下面仍显示默认案例。")
        case = load_case(config["case"]["code"], config["case"]["entry"], config["case"]["sell"],
                         config["case"]["end"], float(config["case"]["trailing_stop"]))
    else:
        case = load_case(code, str(entry), str(sell), str(end), float(stop))

    trade = case["trade"]
    cols = st.columns(4)
    cols[0].metric("卖出收益", f"{trade['gain_to_sell']*100:.1f}%", f"{trade['sell_price']:.2f}")
    cols[1].metric("卖出后又涨", f"{trade['missed_gain']*100:.1f}%", f"高点 {trade['peak_price']:.2f}")
    cols[2].metric("持有到期末", f"{trade['hold_return']*100:.1f}%", f"期末 {trade['end_price']:.2f}")
    cols[3].metric("期末较卖出价", f"{(trade['end_price']/trade['sell_price']-1)*100:.1f}%", "回吐")

    price = D.load_case_stocks()
    stock = price[price["ts_code"] == trade["code"]].set_index("date")["close_adj"]
    part = stock.loc[pd.Timestamp(trade["entry"]) - pd.Timedelta(60, unit="D"):pd.Timestamp(trade["end"])]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=part.index, y=part.values, name="复权价", line=dict(color="#183037", width=1.6)))
    markers = [("买入", trade["entry"], trade["entry_price"], GREEN),
               ("卖出（原操作）", trade["sell"], trade["sell_price"], ORANGE),
               ("卖出后高点", trade["peak_date"], trade["peak_price"], RED),
               ("移动止损出场", trade["exit_date"], trade["exit_price"], BLUE)]
    for label, day, value, color in markers:
        fig.add_trace(go.Scatter(x=[day], y=[value], mode="markers", name=label,
                                 marker=dict(size=12, color=color)))
    chart_layout(fig, "价格路径与交易节点", 380)
    st.plotly_chart(fig, **STRETCH)

    strategies = pd.DataFrame(case["strategies"])
    show = strategies[["strategy", "total_return", "mdd", "final_value", "trades", "days_held"]].copy()
    show.columns = ["处理方式", "区间收益", "最大回撤", "期末净值", "交易次数", "持仓天数"]
    show["区间收益"] = (show["区间收益"] * 100).map(lambda value: f"{value:.1f}%")
    show["最大回撤"] = (show["最大回撤"] * 100).map(lambda value: f"{value:.1f}%")
    st.dataframe(show, hide_index=True, **STRETCH)

    curve = case["curve"]
    fig = go.Figure()
    for column, color in (("S0 原操作", GRAY), ("S1 一直持有", RED), ("S2 持有+8%移动止损", GREEN),
                          ("S3 换仓强势股", BLUE), ("S4 分批止盈", ORANGE)):
        label = column.replace("+8%", f"+{stop*100:.0f}%")
        fig.add_trace(go.Scatter(x=curve["date"], y=(curve[column] - 1) * 100, name=label,
                                 line=dict(color=color, width=1.8 if "S2" in column else 1.3)))
    fig.add_hline(y=0, line_color=GRAY, line_width=1)
    fig.update_yaxes(title="累计收益（%）")
    chart_layout(fig, "同一笔交易的五种处理：无条件持有最差，带规则地“继续持有”最好", 380)
    st.plotly_chart(fig, **STRETCH)

    st.markdown(f"""
<div class="callout">
<b>改进</b>：模拟平台增加<b>条件单</b>（移动止损、分批止盈、时间止损）与<b>持仓机会成本面板</b>
（继续持有 vs 换仓到前 3 名候选的预期收益/波动/相关性、T+1 资金可用时间、历史胜率）。
<b>取舍</b>：继续持有短期收益更高（峰值 +{case['peak_gain']*100:.1f}%），但资金被占用、回撤更大；
条件单保留上行但承担滑点/跳空；机会成本面板减少“卖早/换错”，但可能诱发过度交易。
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 6. method & sources
# ---------------------------------------------------------------------------
with tabs[5]:
    st.subheader("数据与材料")
    st.markdown(f"""
- 行情与资金：Tushare Pro（index_daily / daily / daily_basic / margin / moneyflow_hsgt / fund_share / index_member_all），
  快照截至 **{meta['as_of']}**；原始全市场日数据不入库，只保留 `data/seed/` 的聚合结果。
- 一手材料：国家统计局 11 月 PMI（2026-12-01 09:30）、上交所周度运行数据（2026-12-04 18:51）、
  英伟达公告（2026-11-12 22:00）、国常会（2026-11-27 20:15）。
- 二手材料：华创证券、东吴证券、财联社、金融界、新浪财经、网易财经等。
""")
    sources = load_sources()
    table = pd.DataFrame(sources)[["type", "title", "publisher", "first_public", "url"]]
    table.columns = ["类型", "标题", "来源", "首次公开", "链接"]
    st.dataframe(table, hide_index=True, **STRETCH)

    st.subheader("复现")
    st.code("cd p4\npython run.py            # 证据 + 图表 + 17 页 PDF\npython run.py --no-report", language="powershell")
    st.markdown("""
- `run.py` 读取 `data/seed/` → 写 `output/*.csv`、`summary.json`、`checks.json`、`figures/*.png`、`research_report_p4.pdf`。
- 刷新数据：`python scripts/acquire_market.py`（需要 Tushare token，写入被 git 忽略的 `data/raw/`）。
- 页面只读 `output/` 与 `data/seed/`，不访问网络；首次打开约 1 秒。
""")

    checks = summary.get("checks", {})
    st.subheader("数据核验")
    st.json(checks)

    st.subheader("局限")
    st.markdown("""
- 样本：2026-09-04 至 12-04 的 60 个交易日、一个市场；不能直接外推到更长周期。
- 数据：日频，未使用日内、逐笔、ETF 申赎明细；北向资金“全为正”说明该口径可能有毛流入/模拟成分。
- 案例：Q3 的万科A交易是按给定条件重建的代表性案例，不是账户逐笔记录；参数可替换重算。
- 模型：SDE 假设 iid 正态，低估跳跃、涨跌停、波动率聚集与结构断点；因此“不显著”是偏保守的证据。
""")
