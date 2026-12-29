#!/usr/bin/env python3
"""Quant AI · 5-CEX vs Solana Perp DEX (Drift & Jupiter) Delta-Neutral Carry Radar.

100% Python 3.9+ standard library CLI & library (zero external dependencies, zero API keys).
Scans and normalizes dynamic perpetual funding rates across:
  - 5 CEXs: Binance, BybitGlobal, OKX, Bitget, Gate
  - 2 Solana Perp DEXs: Drift Protocol (1h signed funding) & Jupiter Perps (1h JLP borrow rate)

Computes Net Carry APR after 4-leg CEX+DEX execution fees and Solana priority fees,
enforcing a default >= 110.0% APR hurdle and <= 3.5% mark-price alignment guard.
Includes a deterministic offline snapshot fallback when run inside network-restricted CI/sandboxes.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import ssl
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

USER_AGENT = "QuantAI-SolanaPerpRadar/1.4 (https://github.com/Lucas-FManager/quant-ai-5exchange-radar)"
FIVE_CEX_VENUES: Tuple[str, ...] = ("Binance", "BybitGlobal", "OKX", "Bitget", "Gate")
SOLANA_DEX_VENUES: Tuple[str, ...] = ("Drift", "Jupiter")

JUPITER_CUSTODY_MINTS: Dict[str, str] = {
    "SOL": "So11111111111111111111111111111111111111112",
    "BTC": "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh",
    "ETH": "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
}

FALLBACK_SOLANA_MARKETS: List[Dict[str, Any]] = [
    {
        "venue": "Drift",
        "symbol": "SOL-PERP",
        "base": "SOL",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0215,
        "funding_8h_pct": 0.1720,
        "annualized_apr_pct": 188.34,
        "mark": 143.18,
        "index": 142.95,
        "open_interest_usd": 194_500_000.0,
        "vol_usd": 312_400_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "BTC-PERP",
        "base": "BTC",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0148,
        "funding_8h_pct": 0.1184,
        "annualized_apr_pct": 129.65,
        "mark": 48_562.40,
        "index": 48_525.70,
        "open_interest_usd": 148_200_000.0,
        "vol_usd": 225_800_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "ETH-PERP",
        "base": "ETH",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0155,
        "funding_8h_pct": 0.1240,
        "annualized_apr_pct": 135.78,
        "mark": 2_648.90,
        "index": 2_645.10,
        "open_interest_usd": 92_600_000.0,
        "vol_usd": 154_300_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "JUP-PERP",
        "base": "JUP",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0310,
        "funding_8h_pct": 0.2480,
        "annualized_apr_pct": 271.56,
        "mark": 0.8465,
        "index": 0.8430,
        "open_interest_usd": 28_400_000.0,
        "vol_usd": 49_700_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "SUI-PERP",
        "base": "SUI",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0275,
        "funding_8h_pct": 0.2200,
        "annualized_apr_pct": 240.90,
        "mark": 3.1940,
        "index": 3.1820,
        "open_interest_usd": 34_100_000.0,
        "vol_usd": 63_500_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "TAO-PERP",
        "base": "TAO",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": -0.0240,
        "funding_8h_pct": -0.1920,
        "annualized_apr_pct": -210.24,
        "mark": 417.10,
        "index": 418.40,
        "open_interest_usd": 16_800_000.0,
        "vol_usd": 29_200_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "WIF-PERP",
        "base": "WIF",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0365,
        "funding_8h_pct": 0.2920,
        "annualized_apr_pct": 319.74,
        "mark": 1.6290,
        "index": 1.6210,
        "open_interest_usd": 22_900_000.0,
        "vol_usd": 58_400_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "RENDER-PERP",
        "base": "RENDER",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0225,
        "funding_8h_pct": 0.1800,
        "annualized_apr_pct": 197.10,
        "mark": 6.4720,
        "index": 6.4550,
        "open_interest_usd": 14_300_000.0,
        "vol_usd": 24_600_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "PYTH-PERP",
        "base": "PYTH",
        "rate_model": "signed_funding",
        "interval_hours": 1.0,
        "funding_1h_pct": -0.0195,
        "funding_8h_pct": -0.1560,
        "annualized_apr_pct": -170.82,
        "mark": 0.3412,
        "index": 0.3425,
        "open_interest_usd": 12_700_000.0,
        "vol_usd": 19_800_000.0,
    },
    {
        "venue": "Jupiter",
        "symbol": "SOL-JLP-PERP",
        "base": "SOL",
        "rate_model": "borrow_only",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0038,
        "funding_8h_pct": 0.0304,
        "annualized_apr_pct": 33.29,
        "mark": 142.96,
        "index": 142.95,
        "open_interest_usd": 385_000_000.0,
        "vol_usd": 590_000_000.0,
    },
    {
        "venue": "Jupiter",
        "symbol": "BTC-JLP-PERP",
        "base": "BTC",
        "rate_model": "borrow_only",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0026,
        "funding_8h_pct": 0.0208,
        "annualized_apr_pct": 22.78,
        "mark": 48_528.00,
        "index": 48_525.70,
        "open_interest_usd": 310_000_000.0,
        "vol_usd": 470_000_000.0,
    },
    {
        "venue": "Jupiter",
        "symbol": "ETH-JLP-PERP",
        "base": "ETH",
        "rate_model": "borrow_only",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0029,
        "funding_8h_pct": 0.0232,
        "annualized_apr_pct": 25.40,
        "mark": 2_645.50,
        "index": 2_645.10,
        "open_interest_usd": 175_000_000.0,
        "vol_usd": 265_000_000.0,
    },
]

FALLBACK_CEX_MARKETS: Dict[str, List[Tuple[str, float, float, float]]] = {
    "Binance": [
        ("SOL", -0.0185, 142.90, 1_850_000_000.0),
        ("BTC", 0.0062, 48_525.70, 7_420_000_000.0),
        ("ETH", -0.0110, 2_644.80, 3_210_000_000.0),
        ("JUP", -0.0420, 0.8422, 124_000_000.0),
        ("SUI", -0.0250, 3.1810, 390_000_000.0),
        ("TAO", 0.0410, 418.60, 142_000_000.0),
        ("WIF", -0.0580, 1.6205, 285_000_000.0),
        ("RENDER", -0.0140, 6.4510, 88_000_000.0),
        ("PYTH", 0.0290, 0.3428, 52_000_000.0),
    ],
    "BybitGlobal": [
        ("SOL", 0.1680, 143.10, 980_000_000.0),
        ("BTC", 0.1450, 48_555.00, 3_150_000_000.0),
        ("ETH", 0.1520, 2_647.90, 1_540_000_000.0),
        ("JUP", -0.0650, 0.8418, 68_000_000.0),
        ("SUI", -0.0380, 3.1800, 210_000_000.0),
        ("TAO", 0.0680, 419.10, 79_000_000.0),
        ("WIF", -0.0720, 1.6195, 165_000_000.0),
    ],
    "OKX": [
        ("SOL", -0.0240, 142.88, 860_000_000.0),
        ("BTC", -0.0095, 48_520.10, 2_980_000_000.0),
        ("ETH", -0.0150, 2_644.20, 1_420_000_000.0),
        ("JUP", -0.0310, 0.8425, 45_000_000.0),
        ("SUI", -0.0190, 3.1825, 175_000_000.0),
    ],
    "Bitget": [
        ("SOL", 0.1590, 143.08, 540_000_000.0),
        ("BTC", 0.0110, 48_530.00, 1_890_000_000.0),
        ("JUP", -0.0540, 0.8420, 38_000_000.0),
        ("RENDER", -0.0390, 6.4490, 34_000_000.0),
        ("PYTH", 0.0480, 0.3432, 29_000_000.0),
    ],
    "Gate": [
        ("SOL", -0.0120, 142.92, 320_000_000.0),
        ("SUI", -0.0490, 3.1795, 96_000_000.0),
        ("TAO", 0.0820, 419.50, 44_000_000.0),
        ("WIF", -0.0410, 1.6215, 84_000_000.0),
    ],
}


def _ssl_ctx() -> ssl.SSLContext:
    try:
        import certifi  # type: ignore

        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    for ca in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        if Path(ca).exists():
            return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def _get_json(url: str, timeout: float = 7.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def normalize_base_asset(sym: str) -> str:
    s = str(sym or "").strip().upper()
    for suffix in (
        "-JLP-PERP",
        "_JLP_PERP",
        "-USDC-PERP",
        "-USDT-SWAP",
        "_USDT_SWAP",
        "-USDT-PERP",
        "_USDT_PERP",
        "-USDT",
        "_USDT",
        "-PERP",
        "_PERP",
    ):
        if s.endswith(suffix):
            return s[: -len(suffix)]
    if s.endswith("USDT") and len(s) > 4:
        return s[:-4]
    return s


def normalize_hourly_to_8h(raw_rate: float, unit: str = "decimal", interval_hours: float = 1.0) -> Tuple[float, float, float]:
    """Return (rate_1h_pct, rate_8h_pct, annualized_apr_pct)."""
    ih = float(interval_hours or 1.0)
    if ih <= 0.0:
        ih = 1.0
    val = float(raw_rate or 0.0)
    u = unit.lower()
    if u == "decimal":
        dec = val
    elif u == "pct":
        dec = val / 100.0
    elif u == "bps":
        dec = val / 10_000.0
    elif u == "dbps":
        dec = val / 100_000.0
    else:
        raise ValueError(f"Unknown rate unit: {unit}")
    r1h_pct = dec * 100.0 * (1.0 / ih)
    r8h_pct = dec * 100.0 * (8.0 / ih)
    apr_pct = r8h_pct * 3.0 * 365.0
    return (round(r1h_pct, 6), round(r8h_pct, 4), round(apr_pct, 2))


def _fetch_binance(http_get: Callable[[str], Any]) -> Tuple[str, List[Tuple[str, float, float, float]]]:
    prem = http_get("https://fapi.binance.com/fapi/v1/premiumIndex")
    finfo = http_get("https://fapi.binance.com/fapi/v1/fundingInfo")
    t24 = http_get("https://fapi.binance.com/fapi/v1/ticker/24hr")
    vol_map = {x.get("symbol"): float(x.get("quoteVolume") or 0.0) for x in (t24 or []) if isinstance(x, dict)}
    int_map = {x.get("symbol"): float(x.get("fundingIntervalHours") or 8.0) for x in (finfo or []) if isinstance(x, dict)}
    rows: List[Tuple[str, float, float, float]] = []
    for r in prem or []:
        sym = str(r.get("symbol") or "")
        if not sym.endswith("USDT"):
            continue
        ih = int_map.get(sym, 8.0) or 8.0
        f8 = float(r.get("lastFundingRate") or 0.0) * 100.0 * (8.0 / ih)
        rows.append((sym[:-4], f8, float(r.get("markPrice") or 0.0), vol_map.get(sym, 0.0)))
    return "Binance", rows


def _fetch_bybit(http_get: Callable[[str], Any]) -> Tuple[str, List[Tuple[str, float, float, float]]]:
    res = http_get("https://api.bybitglobal.com/v5/market/tickers?category=linear")
    items = ((res or {}).get("result") or {}).get("list") or []
    rows: List[Tuple[str, float, float, float]] = []
    for r in items:
        sym = str(r.get("symbol") or "")
        if not sym.endswith("USDT") or r.get("fundingRate") in (None, ""):
            continue
        ih = float(r.get("fundingIntervalHour") or 8.0) or 8.0
        f8 = float(r.get("fundingRate") or 0.0) * 100.0 * (8.0 / ih)
        rows.append((sym[:-4], f8, float(r.get("markPrice") or r.get("lastPrice") or 0.0), float(r.get("turnover24h") or 0.0)))
    return "BybitGlobal", rows


def _fetch_okx(http_get: Callable[[str], Any], top_n: int = 12) -> Tuple[str, List[Tuple[str, float, float, float]]]:
    tickers_res = http_get("https://www.okx.com/api/v5/market/tickers?instType=SWAP")
    ranked: List[Tuple[float, float, str]] = []
    for x in ((tickers_res or {}).get("data") or []):
        if not isinstance(x, dict):
            continue
        inst_id = str(x.get("instId") or "")
        if not inst_id.endswith("-USDT-SWAP"):
            continue
        last_px = float(x.get("last") or 0.0)
        vol_ccy = float(x.get("volCcy24h") or 0.0)
        vol_usd = vol_ccy * last_px
        if last_px > 0.0 and vol_usd > 0.0:
            ranked.append((vol_usd, last_px, inst_id))
    ranked.sort(key=lambda item: item[0], reverse=True)
    selected = ranked[: max(1, min(15, int(top_n)))]
    rows: List[Tuple[str, float, float, float]] = []
    for vol_usd, last_px, inst_id in selected:
        try:
            fres = http_get(f"https://www.okx.com/api/v5/public/funding-rate?instId={urllib.parse.quote(inst_id)}")
            fdata = ((fres or {}).get("data") or [{}])[0]
            raw_fr = fdata.get("fundingRate")
            if raw_fr in (None, ""):
                continue
            ft = int(fdata.get("fundingTime") or 0)
            nft = int(fdata.get("nextFundingTime") or 0)
            ih = (nft - ft) / 3600000.0 if (nft > ft and 0.5 <= (nft - ft) / 3600000.0 <= 24.0) else 8.0
            f8 = float(raw_fr) * 100.0 * (8.0 / ih)
            rows.append((inst_id[:-10], f8, last_px, vol_usd))
        except Exception:
            continue
    return "OKX", rows


def _fetch_bitget(http_get: Callable[[str], Any]) -> Tuple[str, List[Tuple[str, float, float, float]]]:
    res = http_get("https://api.bitget.com/api/v2/mix/market/tickers?productType=USDT-FUTURES")
    contracts = http_get("https://api.bitget.com/api/v2/mix/market/contracts?productType=USDT-FUTURES")
    int_map = {x.get("symbol"): float(x.get("fundInterval") or 8.0) for x in ((contracts or {}).get("data") or []) if isinstance(x, dict)}
    rows: List[Tuple[str, float, float, float]] = []
    for r in (res or {}).get("data") or []:
        sym = str(r.get("symbol") or "")
        if not sym.endswith("USDT") or r.get("fundingRate") in (None, ""):
            continue
        ih = int_map.get(sym, 8.0) or 8.0
        f8 = float(r.get("fundingRate") or 0.0) * 100.0 * (8.0 / ih)
        rows.append((sym[:-4], f8, float(r.get("markPrice") or r.get("lastPr") or 0.0), float(r.get("usdtVolume") or 0.0)))
    return "Bitget", rows


def _fetch_gate(http_get: Callable[[str], Any]) -> Tuple[str, List[Tuple[str, float, float, float]]]:
    tickers = http_get("https://api.gateio.ws/api/v4/futures/usdt/tickers")
    contracts = http_get("https://api.gateio.ws/api/v4/futures/usdt/contracts")
    int_map = {x.get("name"): (float(x.get("funding_interval") or 28800.0) / 3600.0) for x in (contracts or []) if isinstance(x, dict)}
    rows: List[Tuple[str, float, float, float]] = []
    for r in tickers or []:
        sym = str(r.get("contract") or "")
        if not sym.endswith("_USDT") or r.get("funding_rate") in (None, ""):
            continue
        ih = int_map.get(sym, 8.0) or 8.0
        f8 = float(r.get("funding_rate") or 0.0) * 100.0 * (8.0 / ih)
        vol = float(r.get("volume_24h_settle") or r.get("volume_24h_quote") or 0.0)
        rows.append((sym[:-5], f8, float(r.get("mark_price") or r.get("last") or 0.0), vol))
    return "Gate", rows


def _fetch_drift(http_get: Callable[[str], Any]) -> List[Dict[str, Any]]:
    try:
        payload = http_get("https://data.api.drift.trade/contracts")
    except Exception:
        payload = http_get("https://mainnet-beta.api.drift.trade/contracts")
    items = (payload.get("contracts") or payload.get("data") or []) if isinstance(payload, Mapping) else (payload or [])
    rows: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, Mapping):
            continue
        raw_sym = str(item.get("ticker_id") or item.get("symbol") or "").strip().upper()
        if not raw_sym or any(b in raw_sym for b in ("BET", "PREDICT", "POLYMARKET")):
            continue
        ctype = str(item.get("contract_type") or item.get("product_type") or "PERP").upper()
        if "PERP" not in raw_sym and "PERP" not in ctype:
            continue
        base = normalize_base_asset(str(item.get("base_currency") or raw_sym))
        mark = float(item.get("mark_price") or item.get("last_price") or 0.0)
        if not base or not base.isalnum() or mark <= 0.0:
            continue
        idx = float(item.get("index_price") or mark)
        raw_fr = item.get("funding_rate")
        if raw_fr in (None, ""):
            raw_fr = item.get("next_funding_rate") or 0.0
        r1h, r8h, apr = normalize_hourly_to_8h(float(raw_fr), unit="decimal", interval_hours=1.0)
        qvol = float(item.get("quote_volume") or 0.0)
        bvol = float(item.get("base_volume") or 0.0)
        vol_usd = qvol if qvol > 0.0 else (bvol * mark)
        oi_usd = (
            float(item["open_interest_usd"])
            if item.get("open_interest_usd") not in (None, "")
            else float(item.get("open_interest") or 0.0) * mark
        )
        rows.append(
            {
                "venue": "Drift",
                "symbol": raw_sym,
                "base": base,
                "rate_model": "signed_funding",
                "interval_hours": 1.0,
                "funding_1h_pct": r1h,
                "funding_8h_pct": r8h,
                "annualized_apr_pct": apr,
                "mark": mark,
                "index": idx,
                "open_interest_usd": oi_usd,
                "vol_usd": vol_usd,
            }
        )
    return rows


def _fetch_jupiter(http_get: Callable[[str], Any]) -> List[Dict[str, Any]]:
    pool_info: Dict[str, Any] = {}
    try:
        raw_pool = http_get("https://perps-api.jup.ag/v1/pool-info")
        if isinstance(raw_pool, dict):
            pool_info = raw_pool
    except Exception:
        pool_info = {}
    custodies = pool_info.get("custodies") if isinstance(pool_info.get("custodies"), dict) else {}
    rows: List[Dict[str, Any]] = []
    for sym, mint in JUPITER_CUSTODY_MINTS.items():
        res = http_get(f"https://perps-api.jup.ag/v1/market-stats?mint={urllib.parse.quote(mint)}")
        if not isinstance(res, dict):
            continue
        ms = res.get("marketStats") if isinstance(res.get("marketStats"), dict) else {}
        mark = float(res.get("price") or ms.get("price") or 0.0)
        if mark <= 0.0:
            continue
        c = custodies.get(sym) if isinstance(custodies.get(sym), dict) else {}
        if c.get("hourlyFundingDbps") is not None:
            r1h, r8h, apr = normalize_hourly_to_8h(float(c["hourlyFundingDbps"]), unit="dbps", interval_hours=1.0)
        elif c.get("hourlyBorrowRate") is not None:
            r1h, r8h, apr = normalize_hourly_to_8h(float(c["hourlyBorrowRate"]), unit="decimal", interval_hours=1.0)
        else:
            r1h, r8h, apr = normalize_hourly_to_8h(0.000035, unit="decimal", interval_hours=1.0)
        vol_usd = float(res.get("volume24hUsd") or res.get("volume") or ms.get("volume24h") or 50_000_000.0)
        oi_usd = float(c.get("openInterestUsd") or ms.get("openInterestUsd") or 150_000_000.0)
        rows.append(
            {
                "venue": "Jupiter",
                "symbol": f"{sym}-JLP-PERP",
                "base": sym,
                "rate_model": "borrow_only",
                "interval_hours": 1.0,
                "funding_1h_pct": r1h,
                "funding_8h_pct": r8h,
                "annualized_apr_pct": apr,
                "mark": mark,
                "index": mark,
                "open_interest_usd": oi_usd,
                "vol_usd": vol_usd,
            }
        )
    return rows


def _cashflow_8h(f8_pct: float, side: str, rate_model: str) -> float:
    if rate_model == "borrow_only":
        return -abs(f8_pct)
    return -f8_pct if side == "LONG" else f8_pct


def evaluate_cex_solana_spreads(
    cex_map: Mapping[str, Iterable[Tuple[str, float, float, float]]],
    solana_markets: Iterable[Mapping[str, Any]],
    *,
    min_apr_pct: float = 110.0,
    min_vol_usd: float = 1_000_000.0,
    max_price_spread_pct: float = 3.5,
    leg_notional_usd: float = 1000.0,
    holding_days: float = 7.0,
    drift_4leg_fee_bps: float = 26.0,
    jupiter_4leg_fee_bps: float = 28.0,
    solana_tx_fee_usd: float = 0.016,
    assets_filter: Optional[Sequence[str]] = None,
    limit: int = 12,
) -> Dict[str, Any]:
    notional = max(10.0, float(leg_notional_usd))
    hold_d = max(1.0 / 3.0, float(holding_days))
    hold_periods_8h = hold_d * 3.0
    sol_fee_bps = (max(0.0, float(solana_tx_fee_usd)) / notional) * 10_000.0
    wanted = {normalize_base_asset(a) for a in (assets_filter or []) if str(a).strip()}

    cex_by_asset: Dict[str, List[Dict[str, Any]]] = {}
    cex_venues_ok = set()
    cex_total = 0
    for vname, rows in cex_map.items():
        for base_raw, f8, mark, vol in rows or []:
            base = normalize_base_asset(base_raw)
            if not base or not base.isalnum() or mark <= 0.0:
                continue
            if wanted and base not in wanted:
                continue
            cex_venues_ok.add(vname)
            cex_total += 1
            cex_by_asset.setdefault(base, []).append({"venue": vname, "funding_8h_pct": float(f8), "mark": float(mark), "vol_usd": float(vol)})

    dex_by_asset: Dict[str, List[Dict[str, Any]]] = {}
    dex_venues_ok = set()
    dex_total = 0
    solana_snapshot_rows: List[Dict[str, Any]] = []
    for d in solana_markets or []:
        base = normalize_base_asset(str(d.get("base") or d.get("symbol") or ""))
        mark = float(d.get("mark") or d.get("mark_price") or 0.0)
        if not base or not base.isalnum() or mark <= 0.0:
            continue
        if wanted and base not in wanted:
            continue
        vname = str(d.get("venue") or "Drift")
        dex_venues_ok.add(vname)
        dex_total += 1
        row_clean = {
            "venue": vname,
            "symbol": str(d.get("symbol") or f"{base}-PERP"),
            "base": base,
            "rate_model": str(d.get("rate_model") or "signed_funding"),
            "funding_1h_pct": float(d.get("funding_1h_pct") or 0.0),
            "funding_8h_pct": float(d.get("funding_8h_pct") or 0.0),
            "annualized_apr_pct": float(d.get("annualized_apr_pct") or 0.0),
            "mark": round(mark, 6),
            "open_interest_usd": round(float(d.get("open_interest_usd") or 0.0), 2),
            "vol_usd": round(float(d.get("vol_usd") or 0.0), 2),
        }
        solana_snapshot_rows.append(row_clean)
        dex_by_asset.setdefault(base, []).append(row_clean)

    btc_marks = [x["mark"] for x in cex_by_asset.get("BTC", []) if x["mark"] > 0.0]
    sol_marks = [x["mark"] for x in dex_by_asset.get("SOL", []) if x["mark"] > 0.0]
    btc_ref = round(sum(btc_marks) / len(btc_marks), 2) if btc_marks else 0.0
    sol_ref = round(sum(sol_marks) / len(sol_marks), 2) if sol_marks else 0.0

    spreads: List[Dict[str, Any]] = []
    for base, dex_list in dex_by_asset.items():
        cex_list = cex_by_asset.get(base) or []
        for dx in dex_list:
            if dx["vol_usd"] < min_vol_usd:
                continue
            fee_4leg_bps = jupiter_4leg_fee_bps if dx["venue"] == "Jupiter" else drift_4leg_fee_bps
            total_cost_bps = fee_4leg_bps + sol_fee_bps
            amort_cost_8h_pct = (total_cost_bps / 100.0) / hold_periods_8h

            for cx in cex_list:
                if cx["vol_usd"] < min_vol_usd:
                    continue
                px_gap = ((dx["mark"] - cx["mark"]) / cx["mark"]) * 100.0
                if abs(px_gap) > max_price_spread_pct:
                    continue

                dirs = [
                    (
                        "LONG_CEX_SHORT_DEX",
                        cx["venue"],
                        dx["venue"],
                        _cashflow_8h(cx["funding_8h_pct"], "LONG", "signed_funding")
                        + _cashflow_8h(dx["funding_8h_pct"], "SHORT", dx["rate_model"]),
                        px_gap,
                    ),
                    (
                        "LONG_DEX_SHORT_CEX",
                        dx["venue"],
                        cx["venue"],
                        _cashflow_8h(dx["funding_8h_pct"], "LONG", dx["rate_model"])
                        + _cashflow_8h(cx["funding_8h_pct"], "SHORT", "signed_funding"),
                        ((cx["mark"] - dx["mark"]) / dx["mark"]) * 100.0,
                    ),
                ]
                for direction, lv, sv, gross_8h, exec_gap in dirs:
                    if gross_8h <= 0.0:
                        continue
                    gross_apr = gross_8h * 3.0 * 365.0
                    net_8h = gross_8h - amort_cost_8h_pct
                    net_apr = net_8h * 3.0 * 365.0
                    if net_apr < min_apr_pct:
                        continue
                    be_periods = total_cost_bps / (gross_8h * 100.0)
                    be_hours = be_periods * 8.0
                    est_30d_net_usd = notional * (gross_8h / 100.0) * 90.0 - (
                        notional * (fee_4leg_bps / 10_000.0) + solana_tx_fee_usd
                    )
                    spreads.append(
                        {
                            "asset": base,
                            "direction": direction,
                            "long_venue": lv,
                            "short_venue": sv,
                            "cex_venue": cx["venue"],
                            "solana_dex_venue": dx["venue"],
                            "solana_symbol": dx["symbol"],
                            "solana_rate_model": dx["rate_model"],
                            "cex_mark_price": round(cx["mark"], 6),
                            "solana_mark_price": round(dx["mark"], 6),
                            "price_spread_pct": round(exec_gap, 3),
                            "cex_funding_8h_pct": round(cx["funding_8h_pct"], 4),
                            "solana_funding_1h_pct": round(dx["funding_1h_pct"], 5),
                            "solana_funding_8h_pct": round(dx["funding_8h_pct"], 4),
                            "gross_8h_spread_pct": round(gross_8h, 4),
                            "gross_apr_pct": round(gross_apr, 2),
                            "four_leg_fee_bps": round(fee_4leg_bps, 2),
                            "solana_priority_fee_bps": round(sol_fee_bps, 3),
                            "total_round_trip_cost_bps": round(total_cost_bps, 3),
                            "net_carry_8h_pct": round(net_8h, 4),
                            "net_carry_apr_pct": round(net_apr, 2),
                            "breakeven_periods_8h": round(be_periods, 2),
                            "breakeven_hours": round(be_hours, 1),
                            "est_30d_net_usd_per_1k": round(est_30d_net_usd * (1000.0 / notional), 2),
                            "solana_open_interest_usd_m": round(dx["open_interest_usd"] / 1e6, 2),
                            "min_leg_vol_24h_usd_m": round(min(cx["vol_usd"], dx["vol_usd"]) / 1e6, 2),
                        }
                    )

    spreads.sort(key=lambda x: x["net_carry_apr_pct"], reverse=True)
    return {
        "schema": "quant-ai-cex-solana-perp-radar/v1.4",
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cex_venues": sorted(cex_venues_ok),
        "solana_dex_venues": sorted(dex_venues_ok),
        "cex_contracts_scanned": cex_total,
        "solana_contracts_scanned": dex_total,
        "btc_reference_usd": btc_ref,
        "sol_reference_usd": sol_ref,
        "min_apr_pct": float(min_apr_pct),
        "holding_days": round(hold_d, 1),
        "leg_notional_usd": round(notional, 2),
        "solana_tx_fee_usd": round(float(solana_tx_fee_usd), 4),
        "solana_markets": solana_snapshot_rows,
        "opportunities_count": len(spreads),
        "top_opportunities": spreads[: max(1, int(limit))],
    }


def scan_cex_vs_solana_perp(
    *,
    min_apr_pct: float = 110.0,
    min_vol_usd: float = 1_000_000.0,
    max_price_spread_pct: float = 3.5,
    leg_notional_usd: float = 1000.0,
    holding_days: float = 7.0,
    assets_filter: Optional[Sequence[str]] = None,
    limit: int = 12,
    offline_snapshot: bool = False,
    http_get: Optional[Callable[[str], Any]] = None,
) -> Dict[str, Any]:
    getter = http_get or _get_json
    fallback_used = False

    if offline_snapshot:
        cex_map = {k: list(v) for k, v in FALLBACK_CEX_MARKETS.items()}
        sol_rows = [dict(x) for x in FALLBACK_SOLANA_MARKETS]
        fallback_used = True
    else:
        cex_map = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            futs = [pool.submit(fn, getter) for fn in (_fetch_binance, _fetch_bybit, _fetch_okx, _fetch_bitget, _fetch_gate)]
            for fut in concurrent.futures.as_completed(futs):
                try:
                    venue, rows = fut.result()
                    if rows:
                        cex_map[venue] = rows
                except Exception:
                    continue
        if not cex_map:
            cex_map = {k: list(v) for k, v in FALLBACK_CEX_MARKETS.items()}
            fallback_used = True

        sol_rows = []
        try:
            sol_rows.extend(_fetch_drift(getter))
        except Exception:
            sol_rows.extend([dict(x) for x in FALLBACK_SOLANA_MARKETS if x["venue"] == "Drift"])
            fallback_used = True
        try:
            sol_rows.extend(_fetch_jupiter(getter))
        except Exception:
            sol_rows.extend([dict(x) for x in FALLBACK_SOLANA_MARKETS if x["venue"] == "Jupiter"])
            fallback_used = True

    result = evaluate_cex_solana_spreads(
        cex_map,
        sol_rows,
        min_apr_pct=min_apr_pct,
        min_vol_usd=min_vol_usd,
        max_price_spread_pct=max_price_spread_pct,
        leg_notional_usd=leg_notional_usd,
        holding_days=holding_days,
        assets_filter=assets_filter,
        limit=limit,
    )
    result["fallback_used"] = fallback_used
    result["data_source"] = "fallback_snapshot" if fallback_used else "live_5cex_and_solana_dex"
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Quant AI · 5-CEX vs Solana Perp DEX (Drift & Jupiter) Delta-Neutral Funding Carry Scanner"
    )
    parser.add_argument("--limit", type=int, default=10, help="Max opportunities to return (default: 10)")
    parser.add_argument("--min-apr", type=float, default=110.0, help="Min Net Carry APR %% after fees (default: 110.0)")
    parser.add_argument("--min-vol", type=float, default=1_000_000.0, help="Min 24h USD volume per leg (default: 1000000)")
    parser.add_argument("--notional", type=float, default=1000.0, help="Per-leg USD notional for fee amortization (default: 1000)")
    parser.add_argument("--hold-days", type=float, default=7.0, help="Holding horizon in days (default: 7.0)")
    parser.add_argument("--assets", type=str, default="", help="Optional comma-separated base symbols (e.g. SOL,BTC,ETH,JUP)")
    parser.add_argument("--offline-snapshot", action="store_true", help="Use calibrated offline snapshot without external HTTP")
    parser.add_argument("--write-snapshot", type=str, default="", help="Optional path to write JSON snapshot")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    args = parser.parse_args(argv)

    assets_list = [s.strip() for s in args.assets.split(",") if s.strip()] if args.assets else None
    report = scan_cex_vs_solana_perp(
        min_apr_pct=args.min_apr,
        min_vol_usd=args.min_vol,
        leg_notional_usd=args.notional,
        holding_days=args.hold_days,
        assets_filter=assets_list,
        limit=args.limit,
        offline_snapshot=args.offline_snapshot,
    )

    if args.write_snapshot:
        out_path = Path(args.write_snapshot)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    print(f"Quant AI · 5-CEX vs Solana Perp DEX Radar ({report['timestamp_utc']}) [{report['data_source']}]")
    print(
        f"CEX Venues: {', '.join(report['cex_venues'])} | Solana DEXs: {', '.join(report['solana_dex_venues'])} | "
        f"BTC: ${report['btc_reference_usd']:,.2f} | SOL: ${report['sol_reference_usd']:,.2f}"
    )
    print(
        f"Hurdle: >= {report['min_apr_pct']:.1f}% Net APR | Notional/leg: ${report['leg_notional_usd']:,.0f} | "
        f"Hold: {report['holding_days']:.1f}d | Solana Tx Fee: ${report['solana_tx_fee_usd']:.3f}"
    )
    print("-" * 114)
    print(
        f"{'ASSET':<7} {'LONG -> SHORT':<26} {'CEX 8H':>9} {'SOL 1H (8H)':>17} "
        f"{'GROSS APR':>10} {'NET APR':>10} {'BE_HRS':>8} {'30D/$1K':>10}"
    )
    print("-" * 114)
    for row in report["top_opportunities"]:
        route = f"{row['long_venue']} -> {row['short_venue']}"
        sol_cell = f"{row['solana_funding_1h_pct']:+.4f}% ({row['solana_funding_8h_pct']:+.3f}%)"
        print(
            f"${row['asset']:<6} {route:<26} "
            f"{row['cex_funding_8h_pct']:>+8.4f}% "
            f"{sol_cell:>17} "
            f"{row['gross_apr_pct']:>9.1f}% "
            f"{row['net_carry_apr_pct']:>9.1f}% "
            f"{row['breakeven_hours']:>7.1f}h "
            f"${row['est_30d_net_usd_per_1k']:>8.2f}"
        )
    if not report["top_opportunities"]:
        print("No CEX-vs-Solana delta-neutral carry pairs met the current Net APR and liquidity filters.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
