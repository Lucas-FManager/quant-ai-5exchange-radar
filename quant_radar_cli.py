#!/usr/bin/env python3
"""Quant AI · 5-Exchange Microstructure & Dynamic-Interval Funding Arbitrage CLI.

Self-contained, zero-dependency Python 3 stdlib scanner (no API keys or secrets).
Queries public perpetual futures REST endpoints across:
  - Binance Futures (fapi.binance.com)
  - Bybit Global Linear (api.bybitglobal.com)
  - Bitget USDT-FUTURES (api.bitget.com)
  - Gate.io USDT Perpetuals (api.gateio.ws)

Normalizes dynamic funding intervals (1h/2h/4h/8h -> 8h-equivalent rate & APR)
to avoid misleading raw-rate comparisons across venues.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import sys
import urllib.request
from typing import Any

USER_AGENT = "QuantAI-5ExchangeRadar/1.0 (https://github.com/Lucas-FManager/quant-ai-5exchange-radar)"


def _get_json(url: str, timeout: float = 7.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _fetch_binance() -> tuple[str, list[tuple[str, float, float, float]]]:
    prem = _get_json("https://fapi.binance.com/fapi/v1/premiumIndex")
    finfo = _get_json("https://fapi.binance.com/fapi/v1/fundingInfo")
    t24 = _get_json("https://fapi.binance.com/fapi/v1/ticker/24hr")
    vol_map = {x.get("symbol"): float(x.get("quoteVolume") or 0) for x in (t24 or []) if isinstance(x, dict)}
    int_map = {
        x.get("symbol"): float(x.get("fundingIntervalHours") or 8.0)
        for x in (finfo or [])
        if isinstance(x, dict)
    }
    rows: list[tuple[str, float, float, float]] = []
    for r in prem or []:
        sym = str(r.get("symbol") or "")
        if not sym.endswith("USDT"):
            continue
        ih = int_map.get(sym, 8.0) or 8.0
        f8 = float(r.get("lastFundingRate") or 0) * 100.0 * (8.0 / ih)
        rows.append((sym[:-4], f8, float(r.get("markPrice") or 0), vol_map.get(sym, 0.0)))
    return "Binance", rows


def _fetch_bybit() -> tuple[str, list[tuple[str, float, float, float]]]:
    res = _get_json("https://api.bybitglobal.com/v5/market/tickers?category=linear")
    items = ((res or {}).get("result") or {}).get("list") or []
    rows: list[tuple[str, float, float, float]] = []
    for r in items:
        sym = str(r.get("symbol") or "")
        if not sym.endswith("USDT") or r.get("fundingRate") in (None, ""):
            continue
        ih = float(r.get("fundingIntervalHour") or 8.0) or 8.0
        f8 = float(r.get("fundingRate") or 0) * 100.0 * (8.0 / ih)
        rows.append((sym[:-4], f8, float(r.get("markPrice") or r.get("lastPrice") or 0), float(r.get("turnover24h") or 0)))
    return "BybitGlobal", rows


def _fetch_bitget() -> tuple[str, list[tuple[str, float, float, float]]]:
    res = _get_json("https://api.bitget.com/api/v2/mix/market/tickers?productType=USDT-FUTURES")
    contracts = _get_json("https://api.bitget.com/api/v2/mix/market/contracts?productType=USDT-FUTURES")
    int_map = {
        x.get("symbol"): float(x.get("fundInterval") or 8.0)
        for x in ((contracts or {}).get("data") or [])
        if isinstance(x, dict)
    }
    rows: list[tuple[str, float, float, float]] = []
    for r in (res or {}).get("data") or []:
        sym = str(r.get("symbol") or "")
        if not sym.endswith("USDT") or r.get("fundingRate") in (None, ""):
            continue
        ih = int_map.get(sym, 8.0) or 8.0
        f8 = float(r.get("fundingRate") or 0) * 100.0 * (8.0 / ih)
        rows.append((sym[:-4], f8, float(r.get("markPrice") or r.get("lastPr") or 0), float(r.get("usdtVolume") or 0)))
    return "Bitget", rows


def _fetch_gate() -> tuple[str, list[tuple[str, float, float, float]]]:
    tickers = _get_json("https://api.gateio.ws/api/v4/futures/usdt/tickers")
    contracts = _get_json("https://api.gateio.ws/api/v4/futures/usdt/contracts")
    int_map = {
        x.get("name"): (float(x.get("funding_interval") or 28800.0) / 3600.0)
        for x in (contracts or [])
        if isinstance(x, dict)
    }
    rows: list[tuple[str, float, float, float]] = []
    for r in tickers or []:
        sym = str(r.get("contract") or "")
        if not sym.endswith("_USDT") or r.get("funding_rate") in (None, ""):
            continue
        ih = int_map.get(sym, 8.0) or 8.0
        f8 = float(r.get("funding_rate") or 0) * 100.0 * (8.0 / ih)
        vol = float(r.get("volume_24h_settle") or r.get("volume_24h_quote") or 0)
        rows.append((sym[:-5], f8, float(r.get("mark_price") or r.get("last") or 0), vol))
    return "Gate", rows


def scan_funding_spreads(min_vol_usd: float = 4_000_000.0, min_apr_pct: float = 45.0, max_price_spread_pct: float = 3.5, limit: int = 5) -> dict[str, Any]:
    matrix: dict[str, dict[str, dict[str, float]]] = {}
    venues_ok: list[str] = []
    contracts_total = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(fn) for fn in (_fetch_binance, _fetch_bybit, _fetch_bitget, _fetch_gate)]
        for fut in concurrent.futures.as_completed(futs):
            try:
                venue, rows = fut.result()
                venues_ok.append(venue)
                contracts_total += len(rows)
                for base, f8, mark, vol in rows:
                    if not base or not base.isalnum() or mark <= 0:
                        continue
                    matrix.setdefault(base, {})[venue] = {
                        "funding_8h_pct": f8,
                        "mark": mark,
                        "vol_usd": vol,
                    }
            except Exception as exc:
                sys.stderr.write(f"[warn] venue fetch failed: {exc}\n")

    btc_venues = matrix.get("BTC", {})
    btc_prices = [v["mark"] for v in btc_venues.values() if v["mark"] > 0]
    btc_ref = round(sum(btc_prices) / len(btc_prices), 2) if btc_prices else 0.0

    spreads: list[dict[str, Any]] = []
    for base, vmap in matrix.items():
        liquid = {v: d for v, d in vmap.items() if d["vol_usd"] >= min_vol_usd}
        if len(liquid) < 2:
            continue
        ranked = sorted(liquid.items(), key=lambda kv: kv[1]["funding_8h_pct"])
        lv, ld = ranked[0]
        sv, sd = ranked[-1]
        net_8h = sd["funding_8h_pct"] - ld["funding_8h_pct"]
        apr = net_8h * 3.0 * 365.0
        px_spread = ((sd["mark"] - ld["mark"]) / ld["mark"]) * 100.0 if ld["mark"] else 0.0
        if apr >= min_apr_pct and abs(px_spread) <= max_price_spread_pct:
            spreads.append({
                "asset": base,
                "long_venue": lv,
                "short_venue": sv,
                "long_funding_8h_pct": round(ld["funding_8h_pct"], 4),
                "short_funding_8h_pct": round(sd["funding_8h_pct"], 4),
                "net_8h_spread_pct": round(net_8h, 4),
                "annualized_apr_pct": round(apr, 1),
                "price_spread_pct": round(px_spread, 3),
                "min_leg_vol_24h_usd_m": round(min(ld["vol_usd"], sd["vol_usd"]) / 1e6, 2),
            })

    spreads.sort(key=lambda x: x["annualized_apr_pct"], reverse=True)
    return {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "venues": sorted(venues_ok),
        "contracts_scanned": contracts_total,
        "btc_reference_usd": btc_ref,
        "btc_by_venue": {k: {"mark": round(v["mark"], 2), "funding_8h_pct": round(v["funding_8h_pct"], 4)} for k, v in sorted(btc_venues.items())},
        "top_spreads": spreads[:limit],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Quant AI · Cross-Exchange Normalized Funding Arbitrage Scanner")
    parser.add_argument("--limit", type=int, default=5, help="Number of top spreads to display (default: 5)")
    parser.add_argument("--min-vol", type=float, default=4_000_000.0, help="Min 24h USD volume per leg (default: 4000000)")
    parser.add_argument("--min-apr", type=float, default=45.0, help="Min annualized APR %% spread (default: 45)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    args = parser.parse_args()

    result = scan_funding_spreads(min_vol_usd=args.min_vol, min_apr_pct=args.min_apr, limit=args.limit)
    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Quant AI · 5-Exchange Radar ({result['timestamp_utc']})")
    print(f"Venues: {', '.join(result['venues'])} | Contracts scanned: {result['contracts_scanned']:,}")
    print(f"BTC Reference Price: ${result['btc_reference_usd']:,.2f}")
    print("-" * 92)
    print(f"{'ASSET':<8} {'LONG -> SHORT':<26} {'NET 8H':>9} {'EST APR':>10} {'PX GAP':>9} {'MIN VOL':>10}")
    print("-" * 92)
    for row in result["top_spreads"]:
        pair = f"{row['long_venue']} -> {row['short_venue']}"
        print(
            f"${row['asset']:<7} {pair:<26} "
            f"{row['net_8h_spread_pct']:>+8.4f}% "
            f"{row['annualized_apr_pct']:>9.1f}% "
            f"{row['price_spread_pct']:>+8.3f}% "
            f"${row['min_leg_vol_24h_usd_m']:>8.1f}M"
        )
    if not result["top_spreads"]:
        print("No delta-neutral spreads met current liquidity and APR filters.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
