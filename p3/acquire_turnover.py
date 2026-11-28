"""Acquire free-float turnover-rate fields from Tushare Pro ``daily_basic``.

Project 3 reuses the Project 1 A-share panel (20 fixed codes, daily bars).
The P1 snapshot only carries OHLC, volume and adjustment factor, so a true
turnover rate is impossible to compute from it.  This script downloads the
missing field family once and freezes it as a second read-only snapshot:

    data/seed/daily_basic.csv          # ts_code, trade_date, turnover_rate,
                                       # turnover_rate_f, volume_ratio,
                                       # float_share, free_share, circ_mv, total_mv

The token is read from ``.streamlit/secrets.toml`` (git-ignored) or the
``TUSHARE_TOKEN`` environment variable and is never written to disk.

Usage (offline reproduction does NOT need this script; the frozen CSV ships
with the submission):

    python acquire_turnover.py                # refresh from Tushare
    python acquire_turnover.py --from-prices  # only codes/dates in P1 snapshot
    python acquire_turnover.py --check        # validate the frozen CSV only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
SEED = ROOT / "data" / "seed"
SECRETS = ROOT / ".streamlit" / "secrets.toml"
PRICES = SEED / "tushare_daily.csv"
OUTPUT = SEED / "daily_basic.csv"
METADATA = SEED / "daily_basic_metadata.json"

API = "daily_basic"
FIELDS = ("ts_code,trade_date,turnover_rate,turnover_rate_f,volume_ratio,"
          "float_share,free_share,circ_mv,total_mv")
NUMERIC = ["turnover_rate", "turnover_rate_f", "volume_ratio",
           "float_share", "free_share", "circ_mv", "total_mv"]


def load_token() -> str:
    token = os.getenv("TUSHARE_TOKEN", "").strip()
    if token:
        return token
    if SECRETS.exists():
        match = re.search(r'^TUSHARE_TOKEN\s*=\s*["\']([^"\']+)["\']\s*$',
                          SECRETS.read_text(encoding="utf-8"), re.MULTILINE)
        if match:
            return match.group(1).strip()
    return ""


def tushare_call(token: str, api: str, params: dict, fields: str = "",
                 retries: int = 4) -> pd.DataFrame:
    error: Exception | None = None
    for attempt in range(retries):
        try:
            response = requests.post(
                "https://api.tushare.pro",
                json={"api_name": api, "token": token,
                      "params": params, "fields": fields},
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("code") != 0:
                raise RuntimeError(f"Tushare {api}: {payload.get('msg', 'unknown error')}")
            data = payload.get("data") or {}
            return pd.DataFrame(data.get("items") or [],
                                columns=data.get("fields") or [])
        except (requests.RequestException, ValueError) as exc:
            error = exc
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Tushare {api} 请求失败：{error}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def price_bounds() -> tuple[list[str], str, str]:
    prices = pd.read_csv(PRICES, dtype={"trade_date": str})
    dates = prices["trade_date"].astype(str)
    return (sorted(prices["ts_code"].unique()), dates.min(), dates.max())


def acquire(start: str, end: str, codes: list[str]) -> Path:
    token = load_token()
    if not token:
        raise SystemExit("缺少 TUSHARE_TOKEN：请写入 .streamlit/secrets.toml 或设置环境变量。")
    frames = []
    for index, code in enumerate(codes, start=1):
        frame = tushare_call(token, API,
                             {"ts_code": code, "start_date": start, "end_date": end},
                             FIELDS)
        print(f"[{index:>2}/{len(codes)}] {code}: {len(frame)} rows")
        frames.append(frame)
        time.sleep(0.35)  # stay under the per-minute request quota
    raw = pd.concat(frames, ignore_index=True)
    missing = set(FIELDS.split(",")) - set(raw.columns)
    if missing:
        raise SystemExit(f"返回字段缺失：{sorted(missing)}")
    for column in NUMERIC:
        raw[column] = pd.to_numeric(raw[column], errors="coerce")
    raw = raw.dropna(subset=["ts_code", "trade_date"])
    raw["trade_date"] = raw["trade_date"].astype(str).str.zfill(8)
    raw = raw.drop_duplicates(["ts_code", "trade_date"], keep="last")
    raw = raw.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)

    if raw.empty:
        raise SystemExit("daily_basic 返回空表，未写入快照。")

    # Validate against the P1 price panel: every price row should have turnover.
    prices = pd.read_csv(PRICES, dtype={"trade_date": str})
    keys = pd.MultiIndex.from_frame(raw[["ts_code", "trade_date"]])
    price_keys = pd.MultiIndex.from_frame(prices[["ts_code", "trade_date"]])
    matched = int(price_keys.isin(keys).sum())
    coverage = matched / len(prices)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".tmp")
    raw.to_csv(temporary, index=False)
    os.replace(temporary, OUTPUT)

    metadata = {
        "source": "Tushare Pro daily_basic",
        "sample": False,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "api": API,
        "fields": FIELDS.split(","),
        "units": {
            "turnover_rate": "%（总股本换手率）",
            "turnover_rate_f": "%（自由流通股本换手率）",
            "volume_ratio": "倍（量比）",
            "float_share": "万股（流通股本）",
            "free_share": "万股（自由流通股本）",
            "circ_mv": "万元（流通市值）",
            "total_mv": "万元（总市值）",
        },
        "start": start, "end": end,
        "codes": codes, "rows": len(raw),
        "price_rows": len(prices),
        "price_rows_matched": matched,
        "price_coverage": round(float(coverage), 6),
        "null_turnover_rate_f": int(raw["turnover_rate_f"].isna().sum()),
        "data_version": "tushare-daily-basic-v1",
        "sha256": sha256(OUTPUT),
    }
    METADATA.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已保存 {OUTPUT}\n行数 {len(raw)}；与 P1 价格面板匹配 {matched}/{len(prices)} "
          f"（{coverage:.2%}）\n元数据 {METADATA}")
    return OUTPUT


def check() -> None:
    if not OUTPUT.exists() or not METADATA.exists():
        raise SystemExit("缺少冻结快照，请先运行 python acquire_turnover.py。")
    frame = pd.read_csv(OUTPUT, dtype={"trade_date": str})
    metadata = json.loads(METADATA.read_text(encoding="utf-8"))
    prices = pd.read_csv(PRICES, dtype={"trade_date": str})
    keys = pd.MultiIndex.from_frame(frame[["ts_code", "trade_date"]])
    covered = pd.MultiIndex.from_frame(prices[["ts_code", "trade_date"]]).isin(keys)
    print(f"rows={len(frame)} codes={frame['ts_code'].nunique()} "
          f"dates={frame['trade_date'].nunique()} "
          f"price-coverage={covered.mean():.4%}")
    print(f"turnover_rate_f null={frame['turnover_rate_f'].isna().sum()} "
          f"min={frame['turnover_rate_f'].min():.4f} "
          f"max={frame['turnover_rate_f'].max():.2f}")
    print(f"sha256={sha256(OUTPUT)}")
    if sha256(OUTPUT) != metadata.get("sha256"):
        raise SystemExit("快照哈希与元数据不一致：文件被修改过。")
    if covered.mean() < 0.99:
        raise SystemExit("价格面板覆盖率低于 99%，拒绝使用该快照。")
    print("CHECK OK")


def main() -> None:
    parser = argparse.ArgumentParser(description="下载并冻结 Tushare daily_basic 换手率快照")
    parser.add_argument("--start", default=None, help="默认取 P1 快照最早交易日")
    parser.add_argument("--end", default=None, help="默认取 P1 快照最晚交易日")
    parser.add_argument("--codes", default=None, help="逗号分隔；默认取 P1 快照股票池")
    parser.add_argument("--check", action="store_true", help="只校验已有快照")
    args = parser.parse_args()
    if args.check:
        check()
        return
    default_codes, default_start, default_end = price_bounds()
    codes = ([c.strip().upper() for c in args.codes.split(",") if c.strip()]
             if args.codes else default_codes)
    acquire(args.start or default_start, args.end or default_end, codes)
    check()


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
