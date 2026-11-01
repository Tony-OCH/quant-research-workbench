from __future__ import annotations

import json
import os
from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from quantlab.data import (DEFAULT_CODES, RAW, ROOT, clean_prices, load_saved_token,
                           load_snapshot, save_token, sync_tushare, test_token)
from quantlab.auth import password_matches
from quantlab.research import FACTOR_CARDS, Config, backtest, diagnose, factor_panel, metrics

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


@st.cache_data(show_spinner=False)
def prepare(version: str):
    raw, metadata = load_snapshot()
    prices, quality = clean_prices(raw, metadata)
    return factor_panel(prices), metadata, quality


def secret(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default))
    except (FileNotFoundError, KeyError):
        return default


cloud_mode = secret("DEPLOYMENT_MODE").lower() == "cloud"


with st.sidebar:
    st.title("衡量")
    st.caption("统一量化投研平台 · A股因子研究")
    if cloud_mode:
        token = secret("TUSHARE_TOKEN")
        expected_password = secret("ADMIN_PASSWORD")
        with st.expander("管理员数据更新"):
            supplied_password = st.text_input("管理员密码", type="password")
            admin_ok = password_matches(supplied_password, expected_password)
            st.caption("在线访客只能查看和调整研究参数；数据更新需要管理员密码。")
    else:
        saved_token = load_saved_token()
        token = st.text_input("Tushare token", value=os.getenv("TUSHARE_TOKEN", saved_token), type="password",
                              help="保存在本项目 .streamlit/secrets.toml；该文件已被 Git 忽略，不进入报告。")
        token_left, token_right = st.columns(2)
        if token_left.button("测试连接", use_container_width=True, disabled=not bool(token)):
            try:
                with st.spinner("正在验证 token..."):
                    result = test_token(token)
                st.success(f"连接成功：{result['api']} 返回 {result['rows']} 行。")
            except Exception as exc:
                st.error(str(exc))
        if token_right.button("保存到本机", use_container_width=True, disabled=not bool(token)):
            try:
                save_token(token)
                st.success("已保存到本项目私密配置。")
            except Exception as exc:
                st.error(str(exc))
        if saved_token:
            st.caption("已检测到本机私密 token。")
        else:
            st.caption("尚未保存 token。登录 Tushare 后，在个人中心复制 token 并粘贴到上方。")
        admin_ok = True
    with st.expander("数据同步", expanded=not (RAW / "tushare_daily.csv").exists() and not cloud_mode):
        start = st.date_input("开始日期", date(2023, 1, 1))
        end = st.date_input("结束日期", date.today())
        codes = st.text_area("A 股代码（逗号或换行分隔）", ", ".join(DEFAULT_CODES), height=100)
        parsed_codes = [c.strip().upper() for c in codes.replace("\n", ",").split(",") if c.strip()]
        st.caption(f"预计 {1 + 2 * len(parsed_codes)} 次 API 请求；基础会员建议先用 5–20 只股票测试。")
        if st.button("从 Tushare 同步", type="primary", use_container_width=True,
                     disabled=not admin_ok or not bool(token)):
            try:
                progress_bar = st.progress(0, text="准备同步...")
                def update_progress(done, total, code):
                    progress_bar.progress(done / max(1, total), text=f"{done}/{total} · {code}")
                sync_tushare(token, str(start), str(end), parsed_codes, progress=update_progress)
                progress_bar.progress(1.0, text="同步完成")
                st.cache_data.clear()
                st.success("快照已保存。")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    st.divider()
    factor = st.selectbox("研究因子", list(FACTOR_CARDS), format_func=lambda x: FACTOR_CARDS[x]["name"])
    frequency = st.segmented_control("调仓周期", ["每 5 日", "每 20 日"], default="每 5 日")
    top_n = st.slider("持仓数量", 2, 15, 5)
    buy_bps = st.number_input("买入费用（bp）", 0.0, 100.0, 10.0, 1.0)
    sell_bps = st.number_input("卖出费用（bp）", 0.0, 100.0, 12.0, 1.0)

version = str((RAW / "metadata.json").stat().st_mtime_ns) if (RAW / "metadata.json").exists() else "demo"
try:
    panel, metadata, quality = prepare(version)
    config = Config(factor=factor, rebalance=5 if frequency == "每 5 日" else 20,
                    top_n=top_n, buy_bps=buy_bps, sell_bps=sell_bps)
    ledger, trades, positions = backtest(panel, config)
    other, _, _ = backtest(panel, Config(factor=factor, rebalance=20 if config.rebalance == 5 else 5,
                                       top_n=top_n, buy_bps=buy_bps, sell_bps=sell_bps))
    ic, buckets, diagnostics = diagnose(panel, factor)
    stats = metrics(ledger)
except Exception as exc:
    st.error(f"计算失败：{exc}")
    st.stop()

st.title("量化投研工作台")
mode_label = "在线只读快照" if cloud_mode else "本地研究环境"
st.caption(f"{mode_label} · A 股日频 · {quality['start']} 至 {quality['end']} · {quality['assets']} 只资产 · {metadata['source']}")
if metadata["sample"]:
    st.warning("当前为确定性模拟样例，仅供功能演示。图表和绩效不代表真实市场表现；输入 Tushare token 并同步后再撰写实证结论。")
else:
    snapshot_end = pd.Timestamp(quality["end"]).date()
    snapshot_age = max(0, (date.today() - snapshot_end).days)
    freshness = f"行情截至 {snapshot_end.isoformat()}，距今天 {snapshot_age} 个自然日。"
    message = (
        f"{freshness} 快照下载时间：{metadata.get('downloaded_at_utc', '未知时间')} UTC。"
        "固定样本名单可能存在幸存者偏差；本平台不构成投资建议。"
    )
    if snapshot_age > 7:
        st.warning(f"数据可能已经过期：{message}")
    else:
        st.info(message)

overview, factors_tab, strategy_tab, data_tab, help_tab = st.tabs(["总览", "因子研究", "策略与交易", "数据与复现", "操作指南"])
with overview:
    a, b, c, d, e = st.columns(5)
    a.metric("区间收益", f"{stats['total_return']:.1%}")
    b.metric("年化收益", f"{stats['annual_return']:.1%}")
    c.metric("年化波动", f"{stats['annual_volatility']:.1%}")
    d.metric("Sharpe · rf=0", f"{stats['sharpe']:.2f}")
    e.metric("最大回撤", f"{stats['max_drawdown']:.1%}")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ledger["date"], y=ledger["nav"] / config.initial_cash,
                             name=f"{frequency} · 净值", line=dict(color="#158477", width=2.5)))
    fig.add_trace(go.Scatter(x=other["date"], y=other["nav"] / config.initial_cash,
                             name="对照周期 · 净值", line=dict(color="#d17835", width=1.7)))
    fig.add_trace(go.Scatter(x=ledger["date"], y=ledger["benchmark"], name="等权基准",
                             line=dict(color="#658395", width=1.4, dash="dot")))
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=25, b=0), hovermode="x unified",
                      legend=dict(orientation="h", y=1.08), yaxis_title="起始净值 = 1", template="plotly_white")
    st.plotly_chart(fig, use_container_width=True)
    left, right = st.columns([2, 1])
    with left:
        drawdown = ledger["nav"] / ledger["nav"].cummax() - 1
        dd = px.area(x=ledger["date"], y=drawdown, labels={"x": "日期", "y": "回撤"}, color_discrete_sequence=["#d17835"])
        dd.update_layout(height=250, margin=dict(l=0, r=0, t=20, b=0), template="plotly_white")
        st.plotly_chart(dd, use_container_width=True)
    with right:
        st.subheader("交易概况")
        st.metric("累计交易费用", f"¥{stats['total_cost']:,.0f}")
        st.metric("日均换手", f"{stats['avg_daily_turnover']:.1%}")
        st.metric("调仓日", f"{stats['trades']} 天")
        st.caption("收益按开盘成交、收盘估值计算；不含滑点、冲击成本与税务细分。")

with factors_tab:
    card = FACTOR_CARDS[factor]
    st.subheader(card["name"])
    st.caption(f"假设：{card['hypothesis']} · 公式：{card['formula']} · 窗口：{card['window']} 日 · 高分预期高收益 · 失效场景：{card['failure']}")
    a, b, c = st.columns(3)
    a.metric("平均 IC", f"{diagnostics['ic_mean']:.3f}")
    b.metric("平均 Rank IC", f"{diagnostics['rank_ic_mean']:.3f}")
    c.metric("有效截面", str(diagnostics["observations"]))
    st.caption("未来 5 日复权收盘收益标签；重叠窗口的 IC 和分组收益仅为描述性诊断。")
    left, right = st.columns(2)
    with left:
        fig = px.line(ic, x="date", y=["ic", "rank_ic"], labels={"date": "日期", "value": "相关系数", "variable": "指标"},
                      color_discrete_sequence=["#158477", "#d17835"])
        fig.update_layout(title="逐日相关性", height=330, template="plotly_white", margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig, use_container_width=True)
    with right:
        grouped = buckets.groupby("group", as_index=False)["return"].mean()
        fig = px.bar(grouped, x="group", y="return", labels={"group": "因子分组（低 → 高）", "return": "平均未来 5 日收益"},
                     color_discrete_sequence=["#158477"])
        fig.update_layout(title="五分组收益", height=330, template="plotly_white", margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(ic.tail(30).sort_values("date", ascending=False), hide_index=True, use_container_width=True)

with strategy_tab:
    st.subheader("策略对照")
    compare = pd.DataFrame([{"周期": frequency, **metrics(ledger)},
                            {"周期": "每 20 日" if config.rebalance == 5 else "每 5 日", **metrics(other)}])
    st.dataframe(compare, hide_index=True, use_container_width=True)
    left, right = st.columns(2)
    with left:
        st.subheader("最新持仓")
        latest = positions[positions["date"] == positions["date"].max()] if not positions.empty else positions
        st.dataframe(latest.sort_values("weight", ascending=False), hide_index=True, use_container_width=True)
    with right:
        st.subheader("近期成交")
        st.dataframe(trades.tail(30).iloc[::-1], hide_index=True, use_container_width=True)
    st.download_button("导出净值 CSV", ledger.to_csv(index=False).encode("utf-8-sig"), "nav.csv", "text/csv")
    st.download_button("导出交易 CSV", trades.to_csv(index=False).encode("utf-8-sig"), "trades.csv", "text/csv")

with data_tab:
    st.subheader("数据质量")
    a, b, c, d = st.columns(4)
    a.metric("有效记录", f"{quality['clean_rows']:,}")
    b.metric("覆盖率", f"{quality['coverage']:.1%}")
    c.metric("重复键", str(quality["duplicate_keys"]))
    d.metric("非法/缺失行", str(quality["invalid_rows"]))
    st.json({"质量报告": quality, "快照元数据": metadata})
    st.caption("原始行情和清洗结果分开保存。停牌缺失不填零；持仓无报价时沿用最近估值且不交易，可能低估风险。")
    st.caption("固定样本从研究区间之前手工确定；若以当前仍上市股票作为历史资产池，存在幸存者偏差。复权因子统一到快照末日，金额和单位为理论复权单位。")
    st.download_button("导出质量报告 JSON", json.dumps(quality, ensure_ascii=False, indent=2).encode("utf-8"), "quality.json", "application/json")
    st.divider()
    st.subheader("研究报告")
    report_path = ROOT / "output" / "research_report.pdf"
    if st.button("按当前参数生成 PDF", type="primary"):
        try:
            from quantlab.report import create_report
            result = {"metadata": metadata, "quality": quality, "config": vars(config),
                      "metrics": stats, "comparison": metrics(other), "diagnostics": diagnostics}
            report_path.parent.mkdir(exist_ok=True)
            create_report(report_path, result, ledger, other, ic, buckets, trades)
            st.success("报告已生成。")
        except Exception as exc:
            st.error(f"报告生成失败：{exc}")
    if report_path.exists():
        st.download_button("下载 8 页研究报告", report_path.read_bytes(), "research_report.pdf", "application/pdf")

with help_tab:
    st.subheader("五步完成一次研究")
    st.markdown("""
1. **配置凭证**：登录 Tushare，在个人主页复制最新 token；粘贴到左侧后先点“测试连接”，成功后点“保存到本机”。
2. **同步数据**：选日期、检查股票池，点击“从 Tushare 同步”。第一次建议 5–20 只股票、两年左右日线。
3. **设置实验**：选择因子、5/20 日调仓、持仓数和双边费用。每次改参数，图表会自动重算。
4. **阅读结果**：先看“数据与复现”的质量，再看因子 IC/分组，最后看策略净值、回撤、成本和持仓。
5. **导出交付**：下载 CSV；在“数据与复现”点“按当前参数生成 PDF”，再下载 8 页报告。
""")
    st.subheader("结果解释顺序")
    st.markdown("""
- **先数据后收益**：真实快照、覆盖率和异常行不合格时，不解释绩效。
- **IC 不是收益率**：IC 衡量因子排序和未来收益的截面相关；Rank IC 看排序关系。
- **对照只改一个变量**：本平台默认比较 5 日和 20 日调仓，其余参数保持一致。
- **费用不可忽略**：净值已扣买卖费，但尚未纳入滑点、冲击、涨跌停和完整税费。
- **模拟数据不能交作实证**：页面出现黄色模拟提示时，应先同步 Tushare，再生成最终报告。
""")
    st.info("更详细的命令行、研究口径和故障处理见项目根目录 USER_GUIDE.md 与 README.md。")
