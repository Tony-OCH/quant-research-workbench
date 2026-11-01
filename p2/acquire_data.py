from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
SEED = ROOT / "data" / "seed"

GITHUB_BASE = "https://raw.githubusercontent.com/kennethpwall1/LHL-Final-Project-Stock-Price-Prediction/main/data/raw"
SOURCES = {
    "equity_local": f"{GITHUB_BASE}/index/Euro%20Stoxx%2050%20Historical%20Data.csv",
    "gold_usd": f"{GITHUB_BASE}/commodity/Gold%20Futures%20Historical%20Data.csv",
}
ECB_URL = "https://api.db.nomics.world/v22/series/ECB/EXR/D.USD.EUR.SP00.A?observations=1"


def download(url: str, path: Path) -> bytes:
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(total=5, backoff_factor=1.0)))
    try:
        response = session.get(url, timeout=90)
        response.raise_for_status()
        path.write_bytes(response.content)
        return response.content
    except requests.RequestException:
        if path.exists() and path.stat().st_size > 1000:
            return path.read_bytes()
        raise


def parse_investing_csv(path: Path, asset: str, source: str) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame["date"] = pd.to_datetime(frame["Date"], errors="raise")
    frame["price"] = pd.to_numeric(frame["Price"].astype(str).str.replace(",", "", regex=False))
    return frame[["date", "price"]].assign(asset=asset, source=source)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    SEED.mkdir(parents=True, exist_ok=True)
    frames = []
    metadata = {"snapshot_created": pd.Timestamp.utcnow().isoformat(), "files": {}}
    for asset, url in SOURCES.items():
        path = RAW / f"{asset}.csv"
        payload = download(url, path)
        frames.append(parse_investing_csv(path, asset, url))
        metadata["files"][asset] = {
            "url": url,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "license_note": "Publicly accessible educational GitHub dataset; original vendor provenance is Investing.com.",
        }

    response = requests.get(ECB_URL, timeout=90)
    response.raise_for_status()
    payload = response.content
    (RAW / "eurusd_dbnomics.json").write_bytes(payload)
    series = response.json()["series"]["docs"][0]
    fx = pd.DataFrame({"date": pd.to_datetime(series["period"]), "usd_per_eur": series["value"]})
    fx["usd_per_eur"] = pd.to_numeric(fx["usd_per_eur"], errors="coerce")
    fx = fx.dropna(subset=["usd_per_eur"])
    fx["price"] = 1.0 / fx["usd_per_eur"]
    frames.append(
        fx[["date", "price"]].assign(
            asset="fx_local_per_usd",
            source="ECB EXR D.USD.EUR.SP00.A via DBnomics; inverted to EUR per USD",
        )
    )
    metadata["files"]["fx_local_per_usd"] = {
        "url": ECB_URL,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "license_note": "ECB reference exchange rate redistributed by DBnomics.",
        "transformation": "1 / (USD per EUR) = EUR per USD",
    }

    daily = pd.concat(frames, ignore_index=True).sort_values(["asset", "date"])
    daily.to_csv(SEED / "market_daily.csv", index=False, date_format="%Y-%m-%d")
    metadata["normalized_sha256"] = hashlib.sha256((SEED / "market_daily.csv").read_bytes()).hexdigest()
    (SEED / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(daily.groupby("asset").agg(start=("date", "min"), end=("date", "max"), rows=("price", "size")))


if __name__ == "__main__":
    main()
