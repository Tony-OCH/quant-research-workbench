"""Project 3: construct and test the turnover factor — one-command reproduction.

    python run.py --dev-only     # screening on the development interval only
    python run.py                # full study, figures and PDF report
    python run.py --no-report    # full study without PDF/figures

The script writes every table used by the report and the Streamlit page into
``output/`` and a machine-readable ``output/summary.json``.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from quantlab import compare as C
from quantlab.checks import run_checks
from quantlab.data import (ROOT, clean_prices, load_snapshot, load_turnover_snapshot,
                           merge_turnover)
from quantlab.research import FACTOR_CARDS, factor_panel, preprocess

OUTPUT = ROOT / "output"
FIGURES = OUTPUT / "figures"
HORIZON = C.HORIZON

CANDIDATES = [
    {"id": "A1", "family": "基准", "factor": "reversal5", "role": "基准 A",
     "formula": "-(C[t]/C[t-5]-1)", "params": "窗口 5 日", "direction": "高分→高收益"},
    {"id": "A2", "family": "参考基准", "factor": "momentum20", "role": "参考基准",
     "formula": "C[t]/C[t-20]-1", "params": "窗口 20 日", "direction": "高分→高收益"},
    {"id": "A3", "family": "参考基准", "factor": "lowvol20", "role": "参考基准（机制对照）",
     "formula": "-std(r[t-19:t])", "params": "窗口 20 日", "direction": "高分→高收益"},
    {"id": "C1", "family": "换手率水平", "factor": "tol20", "role": "主因子 B",
     "formula": "-mean(turnover_rate_f[t-19:t])", "params": "自由流通口径，20 日",
     "direction": "低换手→预期高收益"},
    {"id": "C2", "family": "换手率水平", "factor": "tol5", "role": "窗口诊断",
     "formula": "-mean(turnover_rate_f[t-4:t])", "params": "5 日", "direction": "同 C1"},
    {"id": "C3", "family": "换手率水平", "factor": "tol60", "role": "窗口诊断",
     "formula": "-mean(turnover_rate_f[t-59:t])", "params": "60 日", "direction": "同 C1"},
    {"id": "C4", "family": "换手率水平", "factor": "tol120", "role": "窗口诊断",
     "formula": "-mean(turnover_rate_f[t-119:t])", "params": "120 日", "direction": "同 C1"},
    {"id": "C5", "family": "换手率水平", "factor": "tol20_total", "role": "口径诊断",
     "formula": "-mean(turnover_rate[t-19:t])", "params": "总股本口径，20 日", "direction": "同 C1"},
    {"id": "C6", "family": "换手率变化", "factor": "toa20", "role": "变体 1（异常换手）",
     "formula": "-log(turnover_rate_f[t]/mean(turnover_rate_f[t-19:t]))",
     "params": "20 日基准", "direction": "换手率突增→预期低收益"},
    {"id": "C7", "family": "换手率条件反转", "factor": "toc5", "role": "变体 2（slide 设计）",
     "formula": "z(-(C[t]/C[t-5]-1))*(1-pct_rank(mean(turnover_rate_f[t-19:t])))",
     "params": "换手率 20 日百分位", "direction": "低换手下反转更强"},
    {"id": "C8", "family": "换手率条件反转", "factor": "toc5_hi", "role": "反例",
     "formula": "z(-(C[t]/C[t-5]-1))*pct_rank(mean(turnover_rate_f[t-19:t]))",
     "params": "20 日百分位", "direction": "高换手下反转更强（反向设定）"},
    {"id": "C9", "family": "换手率波动", "factor": "tov20", "role": "机制诊断",
     "formula": "-std(turnover_rate_f[t-19:t])", "params": "20 日", "direction": "低换手波动→高收益"},
    {"id": "C10", "family": "换手率残差", "factor": "tol20_resid", "role": "增量诊断",
     "formula": "TOL20 对 log(circ_mv)、20 日波动逐日截面回归的残差",
     "params": "20 日", "direction": "剔除规模/波动后仍有信息"},
    {"id": "X1", "family": "合成", "factor": "combo_ab", "role": "合成 C",
     "formula": "0.5*z(reversal5)+0.5*z(tol20)", "params": "等权", "direction": "两因子信息互补"},
]

DECISIONS = {
    "A1": ("基准", "slide 示例中的经典基准，用于 A/B/C 公平对照。"),
    "A2": ("参考基准", "P1 原有因子，仅作横向参照，不进入 A/B/C。"),
    "A3": ("参考基准", "与换手率机制最接近的 P1 因子，用于检验是否只是低波动代理。"),
    "C1": ("保留为主因子", "机制与 slide 一致，20 日窗口在见结果前固定，不随开发区间微调。"),
    "C2": ("窗口诊断", "只改变窗口，属于同一维度，不参与主因子选择。"),
    "C3": ("窗口诊断", "开发区间 Rank IC 高于 20 日，但按预先规则不切换，避免追逐开发区间的噪声优势。"),
    "C4": ("窗口诊断", "覆盖日更少、开发区间表现强于 20 日，同样不切换。"),
    "C5": ("口径诊断", "总股本口径混入流通比例差异，作为对照保留。"),
    "C6": ("淘汰（方向相反）", "开发区间 Rank IC 为负：换手率突增更像短期动量而非过度反应；不改符号。"),
    "C7": ("淘汰（无调节效应）", "slide 设计的直接检验：低换手下反转并未更强，Rank IC 接近 0。"),
    "C8": ("反例", "与 C7 互为反例，高换手条件下反转同样没有改善。"),
    "C9": ("机制诊断", "换手率波动与低波动高度重叠，用于解释 C1 的风格来源。"),
    "C10": ("增量诊断", "只剔除规模/波动线性暴露，用于判断 C1 是否仍有独立信息。"),
    "X1": ("合成方案", "A/B/C 中的 C；等权前先统一到同一 Z 分数尺度。"),
}


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, float):
        return None if np.isnan(value) else value
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return value


def load_all():
    raw, metadata = load_snapshot()
    prices, price_quality = clean_prices(raw, metadata)
    turnover, turnover_metadata = load_turnover_snapshot()
    _, turnover_quality = merge_turnover(prices, turnover)
    panel = factor_panel(prices, turnover)
    return prices, turnover, panel, price_quality, turnover_quality, metadata, turnover_metadata


def candidate_metrics(panel: pd.DataFrame, period: str,
                      start: str | None = None, end: str | None = None) -> pd.DataFrame:
    labels = C.add_labels(panel)[["date", "asset", "fwd5"]]
    rows = []
    for candidate in CANDIDATES:
        factor = candidate["factor"]
        score = C.factor_score(panel, factor)
        frame = labels.merge(score, on=["date", "asset"], how="inner")
        if start:
            frame = frame[frame["date"] >= start]
        if end:
            frame = frame[frame["date"] <= end]
        ic = C.summarize_ic(C.ic_table(frame, "score"))
        spread = C.quintile_summary(C.quintile_table(frame, "score"))
        rows.append({"period": period, "id": candidate["id"], "family": candidate["family"],
                     "factor": factor, "name": FACTOR_CARDS[factor]["name"],
                     "role": candidate["role"], "formula": candidate["formula"],
                     "params": candidate["params"], "direction": candidate["direction"],
                     "ic_mean": ic["ic_mean"], "ic_nw_t": ic["ic_nw_t"],
                     "rank_ic_mean": ic["rank_ic_mean"], "rank_ic_nw_t": ic["rank_ic_nw_t"],
                     "q5_minus_q1": spread["q5_minus_q1"],
                     "spread_nw_t": spread["spread_nw_t"], "days": ic["days"]})
    return pd.DataFrame(rows)


def build_tables(panel: pd.DataFrame, common: pd.DataFrame, aligned: pd.DataFrame,
                 full: bool) -> dict:
    tables: dict[str, pd.DataFrame] = {}
    factors = (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C)
    start, end = C.common_window(aligned)
    print(f"  A/B/C 回测（{start} ~ {end}）...", flush=True)
    ledgers, stats = {}, {}
    for factor in factors:
        ledger, _, stat, _ = C.run_backtest(panel, factor, start=start, end=end)
        ledgers[factor] = ledger
        stats[factor] = stat
    tables["abc_metrics"] = C.metrics_table(
        {factor: (ledgers[factor], None, stats[factor], None) for factor in factors})
    tables["nav"] = pd.concat([
        ledger.assign(variant=factor, label=C.BENCH_REFERENCE.get(factor, factor))
        for factor, ledger in ledgers.items()], ignore_index=True)

    ic_rows, group_rows = [], []
    summaries = {}
    for factor in factors:
        ic = C.ic_table(common, {"reversal5": "zA", "tol20": "zB", "combo_ab": "zC"}[factor])
        ic_rows.append(ic.assign(variant=factor))
        group_rows.append(C.quintile_table(common, {"reversal5": "zA", "tol20": "zB",
                                                    "combo_ab": "zC"}[factor]).assign(variant=factor))
        summaries[factor] = {"ic": C.summarize_ic(ic),
                             "quintiles": C.quintile_summary(
                                 C.quintile_table(common, {"reversal5": "zA", "tol20": "zB",
                                                           "combo_ab": "zC"}[factor]))}
    tables["ic_daily"] = pd.concat(ic_rows, ignore_index=True)
    tables["groups"] = pd.concat(group_rows, ignore_index=True)

    correlation = C.correlation_table(common)
    tables["correlation_daily"] = correlation
    residual, residual_summary = C.residual_diagnostics(common)
    tables["residual_daily"] = residual
    print(f"  相关性均值={C.correlation_summary(correlation).get('spearman_mean'):.4f}；"
          f"残差 IC 均值={residual_summary.get('resid_ic_mean'):.4f}", flush=True)

    specs = {
        "A_only": ["zA"], "B_only": ["zB"], "C_only": ["zC"],        "A_plus_B": ["zA", "zB"],
        "B_plus_lowvol": ["zB", "zLow"],
        "B_plus_controls": ["zB", "z_log_size", "z_vol20", "zMom"],
        "A_plus_B_plus_controls": ["zA", "zB", "z_log_size", "z_vol20", "zMom"],
        "C_plus_controls": ["zC", "z_log_size", "z_vol20", "zMom"],
    }
    fm = C.fama_macbeth(common, specs)
    fm_rows = []
    for spec, result in fm.items():
        terms = result["terms"].assign(spec=spec, days=result["days"], avg_r2=result["avg_r2"])
        fm_rows.append(terms)
    tables["fama_macbeth"] = pd.concat(fm_rows, ignore_index=True)[
        ["spec", "term", "mean", "nw_t", "positive_share", "days", "avg_r2"]]

    if full:
        print("  时间子区间稳健性...", flush=True)
        tables["period_analysis"] = C.period_analysis(panel, aligned, C.period_bounds(aligned))
        print("  成本情景稳健性...", flush=True)
        tables["cost_sensitivity"] = C.cost_sensitivity(panel, start, end)
        print("  市场状态稳健性...", flush=True)
        state_ic, state_perf = C.state_analysis(panel, aligned, ledgers)
        tables["state_ic"], tables["state_perf"] = state_ic, state_perf
        print("  参数窗口稳健性...", flush=True)
        tables["window_sensitivity"] = C.window_sensitivity(panel)
        tables["size_groups"] = C.size_group_analysis(common)
        print("  候选实验清单...", flush=True)
        tables["candidates"] = pd.concat([
            candidate_metrics(panel, "全样本"),
            candidate_metrics(panel, "开发区间", end=C.DEV_END),
            candidate_metrics(panel, "留出区间", start=C.HOLDOUT_START)], ignore_index=True)
    else:
        tables["candidates"] = candidate_metrics(panel, "开发区间", end=C.DEV_END)
    tables["coverage"] = C.coverage_table(
        panel, list(dict.fromkeys([item["factor"] for item in CANDIDATES] + ["tol20_resid"])))

    context = {
        "start": start, "end": end, "ledgers": ledgers, "ic_summaries": summaries,
        "correlation_summary": C.correlation_summary(correlation),
        "residual_summary": residual_summary, "fm": fm, "common": common,
    }
    return tables, context


def candidate_log(candidates: pd.DataFrame) -> pd.DataFrame:
    pivot = candidates.pivot_table(index=["id", "family", "factor", "name", "role",
                                          "formula", "params", "direction"],
                                   columns="period",
                                   values=["rank_ic_mean", "rank_ic_nw_t", "q5_minus_q1",
                                           "spread_nw_t", "ic_mean"], aggfunc="first").reset_index()
    pivot.columns = ["_".join([str(part) for part in column if part]).strip("_")
                     if isinstance(column, tuple) else column for column in pivot.columns]
    rows = []
    for _, row in pivot.iterrows():
        decision, reason = DECISIONS.get(row["id"], ("记录", ""))
        rows.append({**row.to_dict(), "decision": decision, "reason": reason})
    frame = pd.DataFrame(rows)
    ordered = ["id", "family", "factor", "name", "role", "formula", "params", "direction",
               "ic_mean_开发区间", "rank_ic_mean_开发区间", "rank_ic_nw_t_开发区间",
               "q5_minus_q1_开发区间", "spread_nw_t_开发区间",
               "ic_mean_留出区间", "rank_ic_mean_留出区间", "rank_ic_nw_t_留出区间",
               "q5_minus_q1_留出区间", "spread_nw_t_留出区间",
               "ic_mean_全样本", "rank_ic_mean_全样本", "q5_minus_q1_全样本",
               "decision", "reason"]
    ordered = [column for column in ordered if column in frame.columns]
    return frame[ordered]


def save_tables(tables: dict, checks: dict) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    tables["coverage"].to_csv(OUTPUT / "coverage.csv", index=False, encoding="utf-8-sig")
    tables["abc_metrics"].to_csv(OUTPUT / "abc_metrics.csv", index=False, encoding="utf-8-sig")
    tables["nav"].to_csv(OUTPUT / "nav_abc.csv", index=False, encoding="utf-8-sig")
    tables["ic_daily"].to_csv(OUTPUT / "ic_daily.csv", index=False, encoding="utf-8-sig")
    tables["groups"].to_csv(OUTPUT / "groups.csv", index=False, encoding="utf-8-sig")
    tables["correlation_daily"].to_csv(OUTPUT / "correlation_daily.csv", index=False, encoding="utf-8-sig")
    tables["residual_daily"].to_csv(OUTPUT / "residual_daily.csv", index=False, encoding="utf-8-sig")
    tables["fama_macbeth"].to_csv(OUTPUT / "fama_macbeth.csv", index=False, encoding="utf-8-sig")
    tables["candidates"].to_csv(OUTPUT / "candidates_by_period.csv", index=False, encoding="utf-8-sig")
    for key in ("period_analysis", "cost_sensitivity", "state_ic", "state_perf",
                "window_sensitivity", "size_groups"):
        if key in tables:
            tables[key].to_csv(OUTPUT / f"{key}.csv", index=False, encoding="utf-8-sig")
    if "candidate_log" in tables:
        tables["candidate_log"].to_csv(OUTPUT / "candidate_log.csv", index=False, encoding="utf-8-sig")
    (OUTPUT / "checks.json").write_text(
        json.dumps(_jsonable(checks), ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="CF2026 Project 3 · 换手率因子")
    parser.add_argument("--dev-only", action="store_true", help="只在开发区间做候选筛选")
    parser.add_argument("--no-report", action="store_true", help="不生成图表和 PDF")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    prices, turnover, panel, price_quality, turnover_quality, metadata, turnover_metadata = load_all()
    print(f"数据载入：{panel['date'].min().date()} ~ {panel['date'].max().date()}，"
          f"{panel['asset'].nunique()} 只，{panel['date'].nunique()} 个交易日；"
          f"换手率覆盖率 {turnover_quality['coverage']:.2%}", flush=True)
    aligned, common = C.build_aligned(panel)
    print(f"共同有效样本：{common['date'].min().date()} ~ {common['date'].max().date()}，"
          f"{len(common)} 行", flush=True)
    checks = run_checks(prices, turnover, panel, common, turnover_quality,
                        price_quality, turnover_metadata)
    print(f"实现核验：{'通过' if checks['passed'] else '未通过'}", flush=True)

    if args.dev_only:
        dev = candidate_metrics(panel, "开发区间", end=C.DEV_END)
        per = pd.DataFrame([
            {"variant": factor,
             "ic": C.summarize_ic(C.ic_table(common[common["date"] <= C.DEV_END],
                                             {"reversal5": "zA", "tol20": "zB", "combo_ab": "zC"}[factor])),
             "quintiles": C.quintile_summary(C.quintile_table(
                 common[common["date"] <= C.DEV_END],
                 {"reversal5": "zA", "tol20": "zB", "combo_ab": "zC"}[factor]))}
            for factor in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C)])
        payload = {"generated_at_utc": datetime.now(timezone.utc).isoformat(),
                   "phase": "dev-only", "common_window": C.common_window(aligned),
                   "checks": _jsonable(checks),
                   "dev_abc": _jsonable(per.to_dict("records")),
                   "dev_candidates": _jsonable(dev.to_dict("records"))}
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / "dev_screening.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("开发区间筛选完成 -> output/dev_screening.json")
        print(dev[["id", "factor", "ic_mean", "rank_ic_mean", "rank_ic_nw_t",
                   "q5_minus_q1", "spread_nw_t", "days"]].round(4).to_string(index=False))
        print("\nA/B/C（开发区间）")
        for row in per.to_dict("records"):
            print(row["variant"], {key: round(row["ic"][key], 4) for key in
                                   ("ic_mean", "rank_ic_mean", "ic_nw_t", "rank_ic_nw_t", "days")},
                  {key: round(row["quintiles"][key], 4) for key in ("q5_minus_q1", "spread_nw_t")})
        if not checks["passed"]:
            raise SystemExit("实现核验未通过，见 output/dev_screening.json")
        return

    tables, context = build_tables(panel, common, aligned, full=True)
    print("候选日志与输出...", flush=True)
    tables["candidate_log"] = candidate_log(tables["candidates"])

    sample_columns = ["date", "asset", "close_adj", "turnover_rate_f", "reversal5", "tol20",
                      "combo_ab", "fwd5"]
    C.add_labels(panel)[sample_columns].to_csv(
        OUTPUT / "factor_panel_sample.csv", index=False, encoding="utf-8-sig")
    save_tables(tables, checks)

    summary = {
        "project": "CF2026 Project 3 · 从复现到新想法：换手率因子",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data": {
            "prices": metadata, "turnover": turnover_metadata,
            "price_quality": price_quality, "turnover_quality": turnover_quality,
        },
        "design": {
            "A": C.PRIMARY_A, "B": C.PRIMARY_B, "C": C.PRIMARY_C,
            "label_horizon": HORIZON, "rebalance_days": 5, "top_n": 5,
            "cost_bps": {"buy": 10, "sell": 12}, "initial_cash": 1_000_000,
            "dev_end": C.DEV_END, "holdout_start": C.HOLDOUT_START,
            "common_window": context["start"] + " ~ " + context["end"],
            "preprocessing": "每日截面 2.5%/97.5% 缩尾 + Z 分数；高分预期高收益",
            "execution": "t 日收盘信号，t+1 开盘成交，收盘估值；买卖分别计入 bp 费用",
        },
        "checks": _jsonable(checks),
        "abc": {factor: {"metrics": _jsonable(tables["abc_metrics"]
                                             [tables["abc_metrics"]["variant"] == factor]
                                             .to_dict("records")[0]),
                         "ic": _jsonable(context["ic_summaries"][factor]["ic"]),
                         "quintiles": _jsonable(context["ic_summaries"][factor]["quintiles"])}
                for factor in (C.PRIMARY_A, C.PRIMARY_B, C.PRIMARY_C)},
        "correlation": _jsonable(context["correlation_summary"]),
        "residual": _jsonable(context["residual_summary"]),
        "fama_macbeth": {spec: {"days": result["days"], "avg_r2": result["avg_r2"],
                                "terms": _jsonable(result["terms"].to_dict("records"))}
                         for spec, result in context["fm"].items()},
        "periods": _jsonable(tables["period_analysis"].to_dict("records")),
        "cost": _jsonable(tables["cost_sensitivity"].to_dict("records")),
        "state_ic": _jsonable(tables["state_ic"].to_dict("records")),
        "state_perf": _jsonable(tables["state_perf"].to_dict("records")),
        "windows": _jsonable(tables["window_sensitivity"].to_dict("records")),
        "size_groups": _jsonable(tables["size_groups"].to_dict("records")),
        "coverage": _jsonable(tables["coverage"].to_dict("records")),
        "candidates": _jsonable(tables["candidate_log"].to_dict("records")),
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                         encoding="utf-8")

    if not args.no_report:
        from quantlab.report import build as build_report
        path = build_report(summary, OUTPUT / "research_report_p3.pdf")
        print(f"报告：{path}")

    print("\n=== A/B/C 全样本（共同窗口）===")
    print(tables["abc_metrics"].round(4).to_string(index=False))
    print("\n=== 相关性 ===")
    print(json.dumps(_jsonable(context["correlation_summary"]), ensure_ascii=False, indent=1))
    print("\n=== 残差诊断 ===")
    print(json.dumps(_jsonable(context["residual_summary"]), ensure_ascii=False, indent=1))
    print("\n=== Fama-MacBeth ===")
    print(tables["fama_macbeth"].round(5).to_string(index=False))
    print(f"\n核验通过={checks['passed']}；输出目录：{OUTPUT}")


if __name__ == "__main__":
    main()
