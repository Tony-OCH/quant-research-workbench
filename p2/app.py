from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from fxhedge.data import data_quality_summary, load_weekly_prices, weekly_log_returns
from fxhedge.model import ORIGINAL_EUROPE, expected_shortfall, rolling_backtest, run_core_replication

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "output" / "pdf" / "CF2026_Project2_Replication_Report.pdf"

st.set_page_config(page_title="衡量 | 汇率对冲复现工作台", layout="wide")
st.markdown(
    """
<style>
  .block-container {max-width: 1480px; padding-top: 1.2rem; padding-bottom: 3rem;}
  [data-testid="stSidebar"] {background:#f4f7f6; border-right:1px solid #dfe6e3;}
  h1,h2,h3 {letter-spacing:0; color:#16282a;}
  h1 {font-size:1.9rem!important;} h2 {font-size:1.28rem!important; margin-top:1rem;}
  [data-testid="stMetric"] {background:#f5f7f7; border-top:2px solid #147d70; padding:11px;}
  .eyebrow {font-size:.78rem; text-transform:uppercase; color:#147d70; font-weight:700;}
  .note {border-left:3px solid #d29a2e; padding:.55rem .8rem; background:#fbf8ef; color:#4d493e;}
  .formula {font-family:monospace; background:#f1f4f3; padding:.75rem; border:1px solid #dce4e1;}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_research():
    prices = load_weekly_prices()
    return prices, weekly_log_returns(prices), data_quality_summary()


@st.cache_data(show_spinner=False)
def calculate(alpha: float):
    _, returns, _ = load_research()
    return run_core_replication(returns, alpha=alpha)


@st.cache_data(show_spinner=False)
def rolling(alpha: float, investor: str, cost_bps: float):
    _, returns, _ = load_research()
    base, base_w = rolling_backtest(
        returns, investor=investor, alpha=alpha, lookback_weeks=156, cost_bps=cost_bps
    )
    improved, improved_w = rolling_backtest(
        returns, investor=investor, alpha=alpha, lookback_weeks=104, cost_bps=cost_bps
    )
    return base, base_w, improved, improved_w


prices, returns, quality = load_research()

with st.sidebar:
    st.title("衡量")
    st.caption("汇率对冲复现工作台 · Project 2")
    alpha = st.slider("尾部概率 α", 0.05, 0.20, 0.10, 0.01, help="论文基准为 10%。")
    investor_label = st.radio("投资者计价口径", ["非美国投资者", "美国投资者"], horizontal=False)
    investor = "non_us" if investor_label == "非美国投资者" else "us"
    cost_bps = st.number_input("滚动策略单边成本（bps）", 0.0, 50.0, 10.0, 1.0)
    st.divider()
    st.caption("公开页面无需登录；数据、参数、结果与限制均可直接查看。")
    if REPORT.exists():
        st.download_button(
            "下载研究报告 PDF",
            REPORT.read_bytes(),
            file_name=REPORT.name,
            mime="application/pdf",
            use_container_width=True,
        )

replication = calculate(alpha)
section = replication["investors"][investor]
benefit_train = section["two"]["train_es"] - section["three"]["train_es"]
benefit_test = section["two"]["test_es"] - section["three"]["test_es"]

st.markdown('<div class="eyebrow">CF2026 · Paper Replication</div>', unsafe_allow_html=True)
st.title("忘记汇率的对冲成本")
st.caption("复现 de la Flor、Ojea-Ferreiro 与 Ferreira 的核心结论：把汇率作为独立资产，是否降低黄金-股票组合的尾部风险？")

metric_top = st.columns(2)
metric_bottom = st.columns(2)
metric_top[0].metric("样本内 ES 改善", f"{benefit_train*100:.2f} 个百分点")
metric_top[1].metric("样本外 ES 改善", f"{benefit_test*100:.2f} 个百分点")
metric_bottom[0].metric("样本外两资产 ES", f"{section['two']['test_es']*100:.2f}%")
metric_bottom[1].metric("样本外三资产 ES", f"{section['three']['test_es']*100:.2f}%")

tabs = st.tabs(["研究总览", "核心复现", "权重与压力风险", "滚动扩展", "数据与复现", "操作指南"])

with tabs[0]:
    st.subheader("研究问题与可比边界")
    left, right = st.columns([1.05, 1])
    with left:
        st.markdown(
            """
**论文核心结论**  
传统黄金-股票组合隐含承担汇率风险。将汇率作为第三项独立资产并以 10% Expected Shortfall 最小化权重，欧洲组合的尾部损失明显下降。

**本项目复现对象**  
论文 Exhibit 4 中欧洲市场的两资产与三资产最小 ES 对照，同时分别观察非美国与美国投资者的计价口径。

**我们能够严格对齐的部分**  
周频对数收益、黄金/股票/汇率三变量、两类投资者公式、长期-only且权重和为 1、10% ES、样本内估计与样本外检验。
"""
        )
    with right:
        st.markdown(
            """
<div class="note"><b>不是完全复刻。</b> 原文使用 Datastream 数据、边际波动模型和未公开的 vine copula 代码；本项目用公开冻结数据与历史模拟 ES。因而重点检验“方向是否复现”，绝不把数值接近当作模型完全一致。</div>
""",
            unsafe_allow_html=True,
        )
        scope = pd.DataFrame(
            {
                "项目": ["市场", "频率", "训练期", "样本外", "风险度量"],
                "本复现": ["欧洲", "周频", "2014-2019", "2020-2024-02", f"历史模拟 ES, α={alpha:.0%}"],
                "原论文": ["欧洲/日本/巴西/英国", "周频", "2000-2019", "2020-2026-06", "vine-copula ES, α=10%"],
            }
        )
        st.dataframe(scope, hide_index=True, use_container_width=True)

    st.subheader("资产关系")
    st.markdown(
        '<div class="formula">非美国三资产: rₚ = w₁(r_gold + r_fx) + w₂r_fx + (1-w₁-w₂)r_stock<br>美国三资产: rₚ = w₁r_gold - w₂r_fx + (1-w₁-w₂)(r_stock-r_fx)</div>',
        unsafe_allow_html=True,
    )

with tabs[1]:
    rows = []
    for inv, inv_label in (("non_us", "非美国投资者"), ("us", "美国投资者")):
        result = replication["investors"][inv]
        original = ORIGINAL_EUROPE[inv]
        for model, model_label in (("two", "两资产"), ("three", "三资产")):
            rows.append(
                {
                    "投资者": inv_label,
                    "组合": model_label,
                    "论文 ES": original[f"{model}_asset_es"] * 100,
                    "复现样本内 ES": result[model]["train_es"] * 100,
                    "复现样本外 ES": result[model]["test_es"] * 100,
                }
            )
    comparison = pd.DataFrame(rows)
    fig = go.Figure()
    for column, color in (
        ("论文 ES", "#405b78"),
        ("复现样本内 ES", "#147d70"),
        ("复现样本外 ES", "#c48a27"),
    ):
        fig.add_bar(
            x=[comparison["投资者"], comparison["组合"]],
            y=comparison[column],
            name=column,
            marker_color=color,
        )
    fig.update_layout(
        barmode="group",
        yaxis_title=f"{alpha:.0%} Expected Shortfall (%)",
        legend_orientation="h",
        margin=dict(l=20, r=20, t=25, b=30),
        height=450,
    )
    st.plotly_chart(fig, use_container_width=True)
    st.dataframe(comparison.style.format({c: "{:.2f}%" for c in comparison.columns if "ES" in c}), hide_index=True, use_container_width=True)
    ci = section["test_benefit_ci"]
    st.success(
        f"{investor_label}样本外 ES 改善为 {benefit_test*100:.2f} 个百分点；"
        f"配对 bootstrap 95% 区间为 [{ci[0]*100:.2f}, {ci[1]*100:.2f}]，下界仍大于 0。"
    )
    st.markdown(
        "**结论：** 核心方向得到复现，而且在 COVID-19 冲击所在的样本外区间仍成立。数值与论文不同主要来自样本区间、数据供应商，以及历史 ES 对 vine-copula ES 的替代。"
    )

with tabs[2]:
    weight_rows = []
    for model, label in (("two", "两资产"), ("three", "三资产")):
        for asset, weight in section[model]["weights"].items():
            weight_rows.append({"组合": label, "资产": asset, "权重": weight * 100})
    weights = pd.DataFrame(weight_rows)
    left, right = st.columns([1.15, 1])
    with left:
        fig = px.bar(
            weights,
            x="组合",
            y="权重",
            color="资产",
            barmode="stack",
            color_discrete_map={"Gold": "#d3a12e", "FX": "#147d70", "Equity": "#405b78"},
        )
        fig.update_layout(yaxis_title="最优权重 (%)", margin=dict(l=20, r=20, t=20, b=20), height=410)
        st.plotly_chart(fig, use_container_width=True)
    with right:
        risk = pd.DataFrame(
            [
                {"组合": "两资产", "样本内 ES": section["two"]["train_es"]*100, "样本外 ES": section["two"]["test_es"]*100, "样本外 CoES": section["two"]["test_coes"]*100},
                {"组合": "三资产", "样本内 ES": section["three"]["train_es"]*100, "样本外 ES": section["three"]["test_es"]*100, "样本外 CoES": section["three"]["test_coes"]*100},
            ]
        )
        st.dataframe(risk.style.format({c:"{:.2f}%" for c in risk.columns if c != "组合"}), hide_index=True, use_container_width=True)
        st.caption("CoES：只在欧洲股票落入最差 10% 状态时，再度量组合尾部损失。它回答市场受压时汇率对冲是否仍有效。")

with tabs[3]:
    base, base_w, improved, improved_w = rolling(alpha, investor, cost_bps)
    wealth = pd.concat(
        [base["wealth"].rename("156 周基准"), improved["wealth"].rename("104 周响应型")], axis=1
    ).dropna()
    fig = px.line(wealth, y=wealth.columns, color_discrete_sequence=["#405b78", "#147d70"])
    fig.update_layout(yaxis_title="财富指数", xaxis_title=None, legend_title=None, height=420, margin=dict(l=20,r=20,t=20,b=20))
    st.plotly_chart(fig, use_container_width=True)
    extension = pd.DataFrame(
        [
            {"策略": "156 周基准", "样本外 ES": expected_shortfall(base["return"], alpha)*100, "年化对数收益": base["return"].mean()*52*100, "累计换手": base_w["turnover"].sum(), "期末财富": base["wealth"].iloc[-1]},
            {"策略": "104 周响应型", "样本外 ES": expected_shortfall(improved["return"], alpha)*100, "年化对数收益": improved["return"].mean()*52*100, "累计换手": improved_w["turnover"].sum(), "期末财富": improved["wealth"].iloc[-1]},
        ]
    )
    st.dataframe(extension.style.format({"样本外 ES":"{:.2f}%", "年化对数收益":"{:.2f}%", "累计换手":"{:.2f}", "期末财富":"{:.3f}"}), hide_index=True, use_container_width=True)
    st.markdown(
        f"**受控扩展：** 只把风险估计窗口从 156 周改为 104 周，其余设定不变，且两者都扣除每次调仓 {cost_bps:.0f} bps 成本。响应型窗口在本样本中降低 ES 并提高期末财富，但换手更高，说明改进不是免费的。"
    )

with tabs[4]:
    st.subheader("冻结数据与校验")
    st.dataframe(quality, hide_index=True, use_container_width=True)
    st.caption(f"对齐后周频样本：{returns.index.min().date()} 至 {returns.index.max().date()}，共 {len(returns)} 周。")
    st.code("python acquire_data.py\npython reproduce.py\npython -m unittest discover -s tests -v\nstreamlit run app.py", language="bash")
    st.markdown(
        """
**数据版本**：`data/seed/market_daily.csv` 与 `metadata.json` 一起冻结，元数据记录下载地址、SHA-256 和汇率倒数变换。  
**随机性**：bootstrap 固定随机种子 `2026`。  
**无前视**：静态样本外权重只使用 2019 年底以前数据；滚动实验每次只使用调仓日前历史窗口。  
**主要限制**：公开数据仅覆盖 2014-2024；黄金使用期货价格代理现货；没有复现原文未公开的边际模型与 vine copula。
"""
    )
    st.download_button("下载核心结果 CSV", comparison.to_csv(index=False).encode("utf-8-sig"), "core_comparison.csv", "text/csv")

with tabs[5]:
    st.subheader("课堂演示顺序")
    st.markdown(
        """
1. 在左侧保持论文基准 `α=10%`，选择“非美国投资者”。
2. 打开“核心复现”，先读论文柱，再比较样本内和 2020 年后的样本外柱。
3. 指出三资产 ES 小于两资产 ES，并展示 bootstrap 区间下界大于 0。
4. 打开“权重与压力风险”，解释汇率不是预测变量，而是可单独配置的风险暴露。
5. 切换到“美国投资者”，说明汇率符号因计价货币改变，但核心方向不变。
6. 打开“滚动扩展”，展示 104 周窗口的改善及更高换手这一代价。
7. 最后在“数据与复现”说明公开代理、冻结快照、无前视设计和无法完全复刻的边界。
"""
    )
    st.subheader("一句话结论")
    st.info("本项目不是预测欧股涨跌，而是验证：当组合跨币种时，把汇率从隐含风险拆成可管理资产，可以显著降低尾部损失。")
