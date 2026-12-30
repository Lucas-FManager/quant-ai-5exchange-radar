#!/usr/bin/env python3
"""Quant AI · 5-CEX vs Solana Perp DEX (Drift & Jupiter) Delta-Neutral Carry Radar (v1.5.0).

100% Python 3.9+ standard library CLI & library (zero external dependencies, zero API keys).
Scans and normalizes live perpetual funding rates across:
  - 5 CEXs: Binance, BybitGlobal, OKX, Bitget, Gate (~3,750+ contracts)
  - 2 Solana Perp DEXs:
      * Drift Protocol / Velocity Gateway (`data.velocity.exchange` / `data.api.drift.trade`, 1h signed funding)
      * Jupiter Perps (`perps-api.jup.ag/v1/jlp-info` & `market-stats`, $609M+ JLP 1h borrow curve)

Computes Net Carry APR after 4-leg CEX+DEX execution fees and Solana priority fees,
enforcing a default >= 110.0% APR hurdle, optional Breakeven Hours <= 24h filter,
<= 3.5% mark-price alignment guard, and also extracts live 5-CEX High-APR (>=110%) spreads.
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

USER_AGENT = "QuantAI-SolanaPerpRadar/1.5 (https://github.com/Lucas-FManager/quant-ai-5exchange-radar)"
FIVE_CEX_VENUES: Tuple[str, ...] = ("Binance", "BybitGlobal", "OKX", "Bitget", "Gate")
SOLANA_DEX_VENUES: Tuple[str, ...] = ("Drift", "Jupiter")

JUPITER_CUSTODY_MINTS: Dict[str, str] = {
    "SOL": "So11111111111111111111111111111111111111112",
    "BTC": "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh",
    "ETH": "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
}
MINT_TO_BASE: Dict[str, str] = {v: k for k, v in JUPITER_CUSTODY_MINTS.items()}

FALLBACK_SOLANA_MARKETS: List[Dict[str, Any]] = [
    {
        "venue": "Drift",
        "symbol": "SOL-PERP",
        "base": "SOL",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0215,
        "funding_8h_pct": 0.1720,
        "annualized_apr_pct": 188.34,
        "mark": 59.68,
        "index": 59.58,
        "open_interest_usd": 194_500_000.0,
        "vol_usd": 312_400_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "BTC-PERP",
        "base": "BTC",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0148,
        "funding_8h_pct": 0.1184,
        "annualized_apr_pct": 129.65,
        "mark": 48_185.00,
        "index": 48_155.00,
        "open_interest_usd": 148_200_000.0,
        "vol_usd": 225_800_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "ETH-PERP",
        "base": "ETH",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0155,
        "funding_8h_pct": 0.1240,
        "annualized_apr_pct": 135.78,
        "mark": 1_543.20,
        "index": 1_541.20,
        "open_interest_usd": 92_600_000.0,
        "vol_usd": 154_300_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "JUP-PERP",
        "base": "JUP",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0310,
        "funding_8h_pct": 0.2480,
        "annualized_apr_pct": 271.56,
        "mark": 0.1910,
        "index": 0.1900,
        "open_interest_usd": 28_400_000.0,
        "vol_usd": 49_700_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "SUI-PERP",
        "base": "SUI",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0275,
        "funding_8h_pct": 0.2200,
        "annualized_apr_pct": 240.90,
        "mark": 0.5535,
        "index": 0.5510,
        "open_interest_usd": 34_100_000.0,
        "vol_usd": 63_500_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "TAO-PERP",
        "base": "TAO",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": -0.0240,
        "funding_8h_pct": -0.1920,
        "annualized_apr_pct": -210.24,
        "mark": 316.20,
        "index": 317.40,
        "open_interest_usd": 16_800_000.0,
        "vol_usd": 29_200_000.0,
    },
    {
        "venue": "Drift",
        "symbol": "WIF-PERP",
        "base": "WIF",
        "rate_model": "signed_funding",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.0365,
        "funding_8h_pct": 0.2920,
        "annualized_apr_pct": 319.74,
        "mark": 0.1166,
        "index": 0.1160,
        "open_interest_usd": 22_900_000.0,
        "vol_usd": 58_400_000.0,
    },
    {
        "venue": "Jupiter",
        "symbol": "SOL-JLP-PERP",
        "base": "SOL",
        "rate_model": "borrow_only",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.00088,
        "funding_8h_pct": 0.0070,
        "annualized_apr_pct": 7.71,
        "mark": 59.59,
        "index": 59.58,
        "open_interest_usd": 27_268_018.0,
        "vol_usd": 72_166_903.0,
    },
    {
        "venue": "Jupiter",
        "symbol": "BTC-JLP-PERP",
        "base": "BTC",
        "rate_model": "borrow_only",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.00166,
        "funding_8h_pct": 0.0133,
        "annualized_apr_pct": 14.52,
        "mark": 48_152.00,
        "index": 48_150.00,
        "open_interest_usd": 17_185_991.0,
        "vol_usd": 37_114_358.0,
    },
    {
        "venue": "Jupiter",
        "symbol": "ETH-JLP-PERP",
        "base": "ETH",
        "rate_model": "borrow_only",
        "market_status": "active",
        "interval_hours": 1.0,
        "funding_1h_pct": 0.00061,
        "funding_8h_pct": 0.0049,
        "annualized_apr_pct": 5.31,
        "mark": 1_541.10,
        "index": 1_541.00,
        "open_interest_usd": 4_819_018.0,
        "vol_usd": 8_955_309.0,
    },
]

FALLBACK_CEX_MARKETS: Dict[str, List[Tuple[str, float, float, float]]] = {
    "Binance": [
        ("SOL", -0.0185, 59.58, 655_100_000.0),
        ("BTC", 0.0038, 48_158.30, 8_837_100_000.0),
        ("ETH", -0.0110, 1_541.35, 5_527_100_000.0),
        ("JUP", -0.0420, 0.1900, 17_400_000.0),
        ("SUI", -0.0250, 0.5510, 76_200_000.0),
        ("TAO", 0.0410, 317.50, 142_000_000.0),
        ("WIF", -0.0580, 0.1160, 24_700_000.0),
    ],
    "BybitGlobal": [
        ("SOL", 0.1480, 59.60, 229_200_000.0),
        ("BTC", 0.1450, 48_150.30, 3_120_500_000.0),
        ("ETH", 0.1390, 1_541.13, 1_164_300_000.0),
        ("JUP", -0.0650, 0.1900, 12_800_000.0),
        ("SUI", -0.0380, 0.5510, 26_600_000.0),
        ("WIF", -0.0720, 0.1160, 19_700_000.0),
    ],
    "OKX": [
        ("SOL", -0.0240, 59.60, 392_500_000.0),
        ("BTC", -0.0095, 48_153.40, 4_956_700_000.0),
        ("ETH", -0.0150, 1_541.09, 4_329_300_000.0),
        ("JUP", -0.0310, 0.1901, 15_000_000.0),
        ("SUI", -0.0190, 0.5512, 45_000_000.0),
    ],
    "Bitget": [
        ("SOL", 0.1390, 59.61, 76_700_000.0),
        ("BTC", 0.0110, 48_155.20, 1_946_500_000.0),
        ("JUP", -0.0540, 0.1900, 8_900_000.0),
    ],
    "Gate": [
        ("SOL", -0.0120, 59.60, 176_000_000.0),
        ("SUI", -0.0490, 0.5510, 43_200_000.0),
        ("TAO", 0.0820, 317.80, 44_000_000.0),
        ("WIF", -0.0410, 0.1160, 15_500_000.0),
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


def _get_json(url: str, timeout: float = 7.5) -> Any:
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
            s = s[: -len(suffix)]
            break
    else:
        if s.endswith("USDT") and len(s) > 4:
            s = s[:-4]
    if s == "WBTC":
        return "BTC"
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


def _estimate_jlp_borrow_pct_1h(utilization_pct: float) -> float:
    u = max(0.0, min(100.0, float(utilization_pct or 0.0)))
    if u <= 80.0:
        return (u / 80.0) * 0.008
    return 0.008 + ((u - 80.0) / 20.0) * 0.017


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


def _fetch_okx(http_get: Callable[[str], Any], top_n: int = 24) -> Tuple[str, List[Tuple[str, float, float, float]]]:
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
    selected = ranked[: max(1, min(30, int(top_n)))]
    rows: List[Tuple[str, float, float, float]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:

        def _one(item: Tuple[float, float, str]) -> Optional[Tuple[str, float, float, float]]:
            vol_usd, last_px, inst_id = item
            fres = http_get(f"https://www.okx.com/api/v5/public/funding-rate?instId={urllib.parse.quote(inst_id)}")
            fdata = ((fres or {}).get("data") or [{}])[0]
            raw_fr = fdata.get("fundingRate")
            if raw_fr in (None, ""):
                return None
            ft = int(fdata.get("fundingTime") or 0)
            nft = int(fdata.get("nextFundingTime") or 0)
            ih = (nft - ft) / 3600000.0 if (nft > ft and 0.5 <= (nft - ft) / 3600000.0 <= 24.0) else 8.0
            f8 = float(raw_fr) * 100.0 * (8.0 / ih)
            return (inst_id[:-10], f8, last_px, vol_usd)

        for fut in concurrent.futures.as_completed([pool.submit(_one, it) for it in selected]):
            try:
                r = fut.result()
                if r is not None:
                    rows.append(r)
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
    payload = None
    is_velocity_cg = False
    for url, vel_flag in (
        ("https://data.velocity.exchange/external/coingecko/contracts", True),
        ("https://data.api.drift.trade/contracts", False),
        ("https://mainnet-beta.api.drift.trade/contracts", False),
    ):
        try:
            payload = http_get(url)
            is_velocity_cg = vel_flag
            if payload:
                break
        except Exception:
            continue
    if payload is None:
        raise RuntimeError("Drift/Velocity endpoints unreachable")

    items = (payload.get("contracts") or payload.get("data") or []) if isinstance(payload, Mapping) else (payload or [])
    rows: List[Dict[str, Any]] = []
    for item in items:
        if not isinstance(item, Mapping):
            continue
        raw_sym = str(item.get("ticker_id") or item.get("symbol") or "").strip().upper()
        if not raw_sym or any(b in raw_sym for b in ("BET", "PREDICT", "POLYMARKET")):
            continue
        ctype = str(item.get("product_type") or item.get("contract_type") or "PERP").upper()
        if "PERP" not in raw_sym and "PERP" not in ctype:
            continue
        base = normalize_base_asset(str(item.get("base_currency") or raw_sym))
        has_explicit_mark = item.get("mark_price") not in (None, "")
        raw_last = float(item.get("mark_price") or item.get("last_price") or 0.0)
        idx = float(item.get("index_price") or raw_last)
        qvol = float(item.get("quote_volume") or 0.0)
        bvol = float(item.get("base_volume") or 0.0)

        if not has_explicit_mark and idx > 0.0 and qvol <= 1_000.0:
            mark = idx if (raw_last <= 0.0 or abs(raw_last - idx) / idx > 0.02) else raw_last
            m_status = "reduceOnly"
        else:
            mark = raw_last if raw_last > 0.0 else idx
            m_status = str(item.get("status") or "active")

        if not base or not base.isalnum() or mark <= 0.0:
            continue
        raw_fr = item.get("funding_rate")
        if raw_fr in (None, ""):
            raw_fr = item.get("next_funding_rate") or 0.0
        unit = "pct" if (is_velocity_cg or str(item.get("contract_type") or "").lower() == "vanilla") else "decimal"
        r1h, r8h, apr = normalize_hourly_to_8h(float(raw_fr), unit=unit, interval_hours=1.0)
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
                "market_status": m_status,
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


def _fetch_jupiter(http_get: Callable[[str], Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    pool_info: Dict[str, Any] = {}
    for purl in ("https://perps-api.jup.ag/v1/jlp-info", "https://perps-api.jup.ag/v1/pool-info"):
        try:
            raw_pool = http_get(purl)
            if isinstance(raw_pool, dict):
                pool_info = raw_pool
                break
        except Exception:
            continue

    custodies_by_base: Dict[str, Dict[str, Any]] = {}
    raw_c = pool_info.get("custodies")
    if isinstance(raw_c, list):
        for c in raw_c:
            if isinstance(c, dict):
                b = MINT_TO_BASE.get(str(c.get("mint") or "")) or normalize_base_asset(str(c.get("symbol") or ""))
                if b:
                    custodies_by_base[b] = c
    elif isinstance(raw_c, dict):
        for k, c in raw_c.items():
            if isinstance(c, dict):
                custodies_by_base[normalize_base_asset(k)] = c

    jlp_meta = {
        "jlp_aum_usd": round(float(pool_info.get("aumUsdFormatted") or 0.0), 2),
        "jlp_price_usd": round(float(pool_info.get("jlpPriceUsdFormatted") or 0.0), 4),
        "jlp_apr_pct": round(float(pool_info.get("jlpAprPct") or 0.0), 2),
        "jlp_apy_pct": round(float(pool_info.get("jlpApyPct") or 0.0), 2),
    }

    rows: List[Dict[str, Any]] = []
    for sym, mint in JUPITER_CUSTODY_MINTS.items():
        res = http_get(f"https://perps-api.jup.ag/v1/market-stats?mint={urllib.parse.quote(mint)}")
        if not isinstance(res, dict):
            continue
        ms = res.get("marketStats") if isinstance(res.get("marketStats"), dict) else {}
        mark = float(res.get("price") or ms.get("price") or 0.0)
        if mark <= 0.0:
            continue
        c = custodies_by_base.get(sym) or {}
        if c.get("hourlyFundingDbps") is not None:
            r1h, r8h, apr = normalize_hourly_to_8h(float(c["hourlyFundingDbps"]), unit="dbps", interval_hours=1.0)
        elif c.get("hourlyBorrowRate") is not None:
            r1h, r8h, apr = normalize_hourly_to_8h(float(c["hourlyBorrowRate"]), unit="decimal", interval_hours=1.0)
        elif c.get("utilizationPct") is not None:
            est_pct = _estimate_jlp_borrow_pct_1h(float(c["utilizationPct"]))
            r1h, r8h, apr = normalize_hourly_to_8h(est_pct, unit="pct", interval_hours=1.0)
        else:
            r1h, r8h, apr = normalize_hourly_to_8h(0.000035, unit="decimal", interval_hours=1.0)

        vol_usd = float(res.get("volume24hUsd") or res.get("volume") or ms.get("volume24h") or 50_000_000.0)
        if c.get("openInterestUsd") is not None:
            oi_usd = float(c["openInterestUsd"])
        elif c.get("guaranteedUsd") is not None or c.get("globalShortSizes") is not None:
            oi_usd = (float(c.get("guaranteedUsd") or 0.0) + float(c.get("globalShortSizes") or 0.0)) / 1e6
        else:
            oi_usd = float(ms.get("openInterestUsd") or 25_000_000.0)

        rows.append(
            {
                "venue": "Jupiter",
                "symbol": f"{sym}-JLP-PERP",
                "base": sym,
                "rate_model": "borrow_only",
                "market_status": "active",
                "utilization_pct": round(float(c.get("utilizationPct") or 0.0), 2),
                "custody_aum_usd": round(float(c.get("aumUsdFormatted") or 0.0), 2),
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
    return rows, jlp_meta


def _cashflow_8h(f8_pct: float, side: str, rate_model: str) -> float:
    if rate_model == "borrow_only":
        return -abs(f8_pct)
    return -f8_pct if side == "LONG" else f8_pct


def compute_5cex_high_apr_spreads(
    cex_by_asset: Mapping[str, Sequence[Mapping[str, Any]]],
    *,
    min_vol_usd: float = 4_000_000.0,
    min_apr_pct: float = 110.0,
    max_breakeven_hours: float = 24.0,
    max_price_spread_pct: float = 3.5,
    holding_days: float = 7.0,
    leg_notional_usd: float = 1000.0,
    four_leg_fee_bps: float = 26.0,
    limit: int = 12,
) -> List[Dict[str, Any]]:
    """Compute top live 5-CEX cross-venue spreads passing >=110% Net APR & Breakeven <= 24h."""
    hold_periods_8h = max(1.0, float(holding_days) * 3.0)
    amort_8h_pct = (four_leg_fee_bps / 100.0) / hold_periods_8h
    out: List[Dict[str, Any]] = []
    for base, rows in cex_by_asset.items():
        liquid = [r for r in rows if float(r["vol_usd"]) >= min_vol_usd]
        if len(liquid) < 2:
            continue
        ranked = sorted(liquid, key=lambda r: float(r["funding_8h_pct"]))
        low, high = ranked[0], ranked[-1]
        if low["venue"] == high["venue"]:
            continue
        gross_8h = float(high["funding_8h_pct"]) - float(low["funding_8h_pct"])
        if gross_8h <= 0.0:
            continue
        px_gap = ((float(high["mark"]) - float(low["mark"])) / float(low["mark"])) * 100.0
        if abs(px_gap) > max_price_spread_pct:
            continue
        gross_apr = gross_8h * 3.0 * 365.0
        net_8h = gross_8h - amort_8h_pct
        net_apr = net_8h * 3.0 * 365.0
        be_periods = four_leg_fee_bps / (gross_8h * 100.0)
        be_hours = be_periods * 8.0
        if net_apr < min_apr_pct or be_hours > max_breakeven_hours:
            continue
        est_30d_net = leg_notional_usd * (gross_8h / 100.0) * 90.0 - leg_notional_usd * (four_leg_fee_bps / 10_000.0)
        out.append(
            {
                "asset": base,
                "route_type": "5CEX_CROSS_VENUE",
                "long_venue": low["venue"],
                "short_venue": high["venue"],
                "cex_venue": high["venue"],
                "solana_dex_venue": "CEX_PAIR",
                "solana_rate_model": "signed_funding",
                "solana_market_status": "active",
                "cex_funding_8h_pct": round(float(high["funding_8h_pct"]), 4),
                "long_funding_8h_pct": round(float(low["funding_8h_pct"]), 4),
                "solana_funding_1h_pct": round(float(low["funding_8h_pct"]) / 8.0, 5),
                "solana_funding_8h_pct": round(float(low["funding_8h_pct"]), 4),
                "price_spread_pct": round(px_gap, 3),
                "gross_8h_spread_pct": round(gross_8h, 4),
                "gross_apr_pct": round(gross_apr, 2),
                "four_leg_fee_bps": round(four_leg_fee_bps, 2),
                "net_carry_apr_pct": round(net_apr, 2),
                "breakeven_hours": round(be_hours, 1),
                "passes_24h_breakeven": bool(be_hours <= 24.0),
                "min_leg_vol_24h_usd_m": round(min(float(low["vol_usd"]), float(high["vol_usd"])) / 1e6, 2),
                "solana_open_interest_usd_m": round(min(float(low["vol_usd"]), float(high["vol_usd"])) / 1e6, 1),
                "est_30d_net_usd_per_1k": round(est_30d_net * (1000.0 / leg_notional_usd), 2),
            }
        )
    out.sort(key=lambda x: x["net_carry_apr_pct"], reverse=True)
    return out[: max(1, int(limit))]


def evaluate_cex_solana_spreads(
    cex_map: Mapping[str, Iterable[Tuple[str, float, float, float]]],
    solana_markets: Iterable[Mapping[str, Any]],
    *,
    min_apr_pct: float = 110.0,
    min_vol_usd: float = 1_000_000.0,
    min_dex_vol_usd: Optional[float] = None,
    max_breakeven_hours: Optional[float] = None,
    max_price_spread_pct: float = 3.5,
    leg_notional_usd: float = 1000.0,
    holding_days: float = 7.0,
    drift_4leg_fee_bps: float = 26.0,
    jupiter_4leg_fee_bps: float = 28.0,
    solana_tx_fee_usd: float = 0.016,
    assets_filter: Optional[Sequence[str]] = None,
    limit: int = 12,
    jlp_meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    notional = max(10.0, float(leg_notional_usd))
    hold_d = max(1.0 / 3.0, float(holding_days))
    hold_periods_8h = hold_d * 3.0
    sol_fee_bps = (max(0.0, float(solana_tx_fee_usd)) / notional) * 10_000.0
    dex_vol_floor = float(min_vol_usd if min_dex_vol_usd is None else min_dex_vol_usd)
    max_be_h = float(max_breakeven_hours) if max_breakeven_hours is not None and float(max_breakeven_hours) > 0 else None
    wanted = {normalize_base_asset(a) for a in (assets_filter or []) if str(a).strip()}

    cex_by_asset: Dict[str, List[Dict[str, Any]]] = {}
    cex_venues_ok = set()
    cex_total = 0
    for vname, rows in cex_map.items():
        for base_raw, f8, mark, vol in rows or []:
            base = normalize_base_asset(base_raw)
            if not base or not base.isalnum() or mark <= 0.0:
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
            "market_status": str(d.get("market_status") or "active"),
            "utilization_pct": float(d.get("utilization_pct") or 0.0),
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
    sol_marks = [x["mark"] for x in (dex_by_asset.get("SOL", []) or cex_by_asset.get("SOL", [])) if x["mark"] > 0.0]
    btc_ref = round(sum(btc_marks) / len(btc_marks), 2) if btc_marks else 0.0
    sol_ref = round(sum(sol_marks) / len(sol_marks), 2) if sol_marks else 0.0

    spreads: List[Dict[str, Any]] = []
    for base, dex_list in dex_by_asset.items():
        if wanted and base not in wanted:
            continue
        cex_list = cex_by_asset.get(base) or []
        for dx in dex_list:
            if dx["vol_usd"] < dex_vol_floor:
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
                    if max_be_h is not None and be_hours > max_be_h:
                        continue
                    est_30d_net_usd = notional * (gross_8h / 100.0) * 90.0 - (
                        notional * (fee_4leg_bps / 10_000.0) + solana_tx_fee_usd
                    )
                    spreads.append(
                        {
                            "asset": base,
                            "route_type": "CEX_SOLANA_DEX",
                            "direction": direction,
                            "long_venue": lv,
                            "short_venue": sv,
                            "cex_venue": cx["venue"],
                            "solana_dex_venue": dx["venue"],
                            "solana_symbol": dx["symbol"],
                            "solana_rate_model": dx["rate_model"],
                            "solana_market_status": dx["market_status"],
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
                            "passes_24h_breakeven": bool(be_hours <= 24.0),
                            "est_30d_net_usd_per_1k": round(est_30d_net_usd * (1000.0 / notional), 2),
                            "solana_open_interest_usd_m": round(dx["open_interest_usd"] / 1e6, 2),
                            "min_leg_vol_24h_usd_m": round(min(cx["vol_usd"], dx["vol_usd"]) / 1e6, 2),
                            "cex_vol_24h_usd_m": round(cx["vol_usd"] / 1e6, 2),
                            "solana_vol_24h_usd_m": round(dx["vol_usd"] / 1e6, 2),
                        }
                    )

    spreads.sort(key=lambda x: x["net_carry_apr_pct"], reverse=True)
    live_5cex_high_apr = compute_5cex_high_apr_spreads(
        cex_by_asset,
        min_vol_usd=max(1_000_000.0, min_vol_usd),
        min_apr_pct=110.0,
        max_breakeven_hours=24.0,
        holding_days=hold_d,
        leg_notional_usd=notional,
        limit=10,
    )
    return {
        "schema": "quant-ai-cex-solana-perp-radar/v1.5",
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "cex_venues": sorted(cex_venues_ok),
        "solana_dex_venues": sorted(dex_venues_ok),
        "cex_contracts_scanned": cex_total,
        "solana_contracts_scanned": dex_total,
        "btc_reference_usd": btc_ref,
        "sol_reference_usd": sol_ref,
        "jupiter_jlp_pool": dict(jlp_meta or {}),
        "min_apr_pct": float(min_apr_pct),
        "max_breakeven_hours": max_be_h,
        "holding_days": round(hold_d, 1),
        "leg_notional_usd": round(notional, 2),
        "solana_tx_fee_usd": round(float(solana_tx_fee_usd), 4),
        "solana_markets": solana_snapshot_rows,
        "opportunities_count": len(spreads),
        "top_opportunities": spreads[: max(1, int(limit))],
        "live_5cex_high_apr_spreads": live_5cex_high_apr,
    }


def scan_cex_vs_solana_perp(
    *,
    min_apr_pct: float = 110.0,
    min_vol_usd: float = 1_000_000.0,
    min_dex_vol_usd: Optional[float] = None,
    max_breakeven_hours: Optional[float] = None,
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
    jlp_meta: Dict[str, Any] = {}

    if offline_snapshot:
        cex_map = {k: list(v) for k, v in FALLBACK_CEX_MARKETS.items()}
        sol_rows = [dict(x) for x in FALLBACK_SOLANA_MARKETS]
        jlp_meta = {"jlp_aum_usd": 609_136_167.62, "jlp_price_usd": 3.306, "jlp_apr_pct": 8.69, "jlp_apy_pct": 9.08}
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
            j_rows, jlp_meta = _fetch_jupiter(getter)
            sol_rows.extend(j_rows)
        except Exception:
            sol_rows.extend([dict(x) for x in FALLBACK_SOLANA_MARKETS if x["venue"] == "Jupiter"])
            fallback_used = True

    result = evaluate_cex_solana_spreads(
        cex_map,
        sol_rows,
        min_apr_pct=min_apr_pct,
        min_vol_usd=min_vol_usd,
        min_dex_vol_usd=min_dex_vol_usd,
        max_breakeven_hours=max_breakeven_hours,
        max_price_spread_pct=max_price_spread_pct,
        leg_notional_usd=leg_notional_usd,
        holding_days=holding_days,
        assets_filter=assets_filter,
        limit=limit,
        jlp_meta=jlp_meta,
    )
    result["fallback_used"] = fallback_used
    result["data_source"] = "fallback_snapshot" if fallback_used else "live_5cex_and_solana_dex"
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Quant AI · 5-CEX vs Solana Perp DEX (Drift & Jupiter) Delta-Neutral Funding Carry Scanner (v1.5)"
    )
    parser.add_argument("--limit", type=int, default=10, help="Max opportunities to return (default: 10)")
    parser.add_argument("--min-apr", type=float, default=110.0, help="Min Net Carry APR %% after fees (default: 110.0)")
    parser.add_argument("--min-vol", type=float, default=1_000_000.0, help="Min 24h USD volume per CEX leg (default: 1000000)")
    parser.add_argument("--min-dex-vol", type=float, default=None, help="Optional separate min 24h USD volume for Solana DEX leg")
    parser.add_argument("--max-breakeven-hours", type=float, default=None, help="Optional max fee breakeven hours filter (e.g. 24)")
    parser.add_argument("--notional", type=float, default=1000.0, help="Per-leg USD notional for fee amortization (default: 1000)")
    parser.add_argument("--hold-days", type=float, default=7.0, help="Holding horizon in days (default: 7.0)")
    parser.add_argument("--assets", type=str, default="", help="Optional comma-separated base symbols (e.g. SOL,BTC,ETH,HYPE,ZEC)")
    parser.add_argument("--offline-snapshot", action="store_true", help="Use calibrated offline snapshot without external HTTP")
    parser.add_argument("--write-snapshot", type=str, default="", help="Optional path to write JSON snapshot")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
    args = parser.parse_args(argv)

    assets_list = [s.strip() for s in args.assets.split(",") if s.strip()] if args.assets else None
    report = scan_cex_vs_solana_perp(
        min_apr_pct=args.min_apr,
        min_vol_usd=args.min_vol,
        min_dex_vol_usd=args.min_dex_vol,
        max_breakeven_hours=args.max_breakeven_hours,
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

    jlp_aum = (report.get("jupiter_jlp_pool") or {}).get("jlp_aum_usd") or 0.0
    jlp_str = f" | JLP AUM: ${jlp_aum/1e6:,.1f}M" if jlp_aum > 0 else ""
    print(f"Quant AI · 5-CEX vs Solana Perp DEX Radar v1.5 ({report['timestamp_utc']}) [{report['data_source']}]")
    print(
        f"CEX Venues: {', '.join(report['cex_venues'])} ({report['cex_contracts_scanned']:,} perps) | "
        f"Solana DEXs: {', '.join(report['solana_dex_venues'])}{jlp_str} | "
        f"BTC: ${report['btc_reference_usd']:,.2f} | SOL: ${report['sol_reference_usd']:,.2f}"
    )
    be_str = f" | Max BE: <={report['max_breakeven_hours']:.0f}h" if report.get("max_breakeven_hours") else ""
    print(
        f"Hurdle: >= {report['min_apr_pct']:.1f}% Net APR{be_str} | Notional/leg: ${report['leg_notional_usd']:,.0f} | "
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
        print("No CEX-vs-Solana delta-neutral carry pairs cleared the >= Net APR / Breakeven hurdle in this live window.")
        high_cex = report.get("live_5cex_high_apr_spreads") or []
        if high_cex:
            print(f"\n[Live 5-CEX High-APR Benchmark (>=110% Net APR & Breakeven <= 24h): {len(high_cex)} active pairs]")
            for c in high_cex[:5]:
                c_route = f"{c['long_venue']} -> {c['short_venue']}"
                print(
                    f"  ${c['asset']:<6} {c_route:<24} Long {c['long_funding_8h_pct']:+.4f}% / "
                    f"Short {c['cex_funding_8h_pct']:+.4f}% | Net APR: {c['net_carry_apr_pct']:>7.1f}% | "
                    f"BE: {c['breakeven_hours']:>4.1f}h | Vol: ${c['min_leg_vol_24h_usd_m']:.1f}M"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
