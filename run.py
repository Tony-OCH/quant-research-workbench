from __future__ import annotations

import argparse
import json
import os

from quantlab.data import DEFAULT_CODES, ROOT, clean_prices, load_snapshot, sync_tushare
from quantlab.research import Config, backtest, diagnose, factor_panel, metrics


def main():
    parser = argparse.ArgumentParser(description="Project 1 可复现量化研究")
    sub = parser.add_subparsers(dest="command", required=True)
    sync = sub.add_parser("sync", help="从 Tushare 下载固定股票池的行情快照")
    sync.add_argument("--start", default="2024-01-01")
    sync.add_argument("--end", default="2025-12-31")
    sync.add_argument("--codes", default=",".join(DEFAULT_CODES))
    study = sub.add_parser("study", help="清洗、研究、回测并导出数据及 PDF")
    study.add_argument("--factor", choices=["momentum20", "reversal5", "lowvol20"], default="momentum20")
    study.add_argument("--rebalance", type=int, choices=[5, 20], default=5)
    study.add_argument("--top-n", type=int, default=5)
    study.add_argument("--buy-bps", type=float, default=10)
    study.add_argument("--sell-bps", type=float, default=12)
    args = parser.parse_args()
    if args.command == "sync":
        path = sync_tushare(os.getenv("TUSHARE_TOKEN", ""), args.start, args.end,
                            [x.strip().upper() for x in args.codes.split(",") if x.strip()])
        print(f"快照已保存：{path}")
        return
    raw, metadata = load_snapshot()
    prices, quality = clean_prices(raw, metadata)
    panel = factor_panel(prices)
    cfg = Config(factor=args.factor, rebalance=args.rebalance, top_n=args.top_n,
                 buy_bps=args.buy_bps, sell_bps=args.sell_bps)
    ledger, trades, positions = backtest(panel, cfg)
    other, _, _ = backtest(panel, Config(factor=cfg.factor, rebalance=20 if cfg.rebalance == 5 else 5,
                                        top_n=cfg.top_n, buy_bps=cfg.buy_bps, sell_bps=cfg.sell_bps))
    ic, groups, diagnostics = diagnose(panel, cfg.factor)
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    for name, df in [("nav", ledger), ("trades", trades), ("positions", positions),
                     ("ic", ic), ("groups", groups)]:
        df.to_csv(output / f"{name}.csv", index=False, encoding="utf-8-sig")
    result = {"metadata": metadata, "quality": quality, "config": vars(cfg),
              "metrics": metrics(ledger), "comparison": metrics(other), "diagnostics": diagnostics}
    (output / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    from quantlab.report import create_report
    pdf = create_report(output / "research_report.pdf", result, ledger, other, ic, groups, trades)
    print(f"研究结果：{output}\n报告：{pdf}\n数据类型：{'模拟演示' if metadata['sample'] else 'Tushare 真实快照'}")


if __name__ == "__main__":
    main()
