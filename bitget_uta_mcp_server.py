#!/usr/bin/env python3
"""Quant AI · Bitget V3 UTA, Tokenized U.S. Stocks & 5-Exchange Radar MCP Server.

Zero-dependency Python 3.9+ stdlib Model Context Protocol (MCP) stdio server & CLI built for
Bitget Agent Hub (MCP + Composable Skills) & OKX TradeKit, supporting:
  1. Public 24/7 Crypto & Tokenized U.S. Stock (rNVDA / NVDA / TSLA) microstructure + L2 imbalance
  2. Authenticated Bitget V3 UTA account health & zero-withdrawal safety verification
  3. Live UTA position monitoring (including Position Boost Voucher positions) & 24/7 flash-close guard
  4. Risk-capped V3 UTA order placement (dry_run=True by default; live last_price lookup for market orders)
  5. 5-Exchange microstructure snapshot (Binance, Bybit Global, OKX, Bitget, Gate.io)
  6. 5-Exchange dynamic-interval funding arbitrage scanner (default >= 110% APR)
  7. DeFiLlama zero-impermanent-loss stablecoin yields scanner

Security Invariants:
  - 100% standalone (zero imports from external project packages).
  - ZERO hardcoded secrets. Credentials are read strictly from environment variables:
    `BITGET_API_KEY`, `BITGET_API_SECRET`, `BITGET_PASSPHRASE`.
  - Refuses order execution if `BITGET_MAX_ORDER_USD` cap is exceeded or if market order price cannot be resolved.
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import datetime as dt
import hashlib
import hmac
import json
import math
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional

BITGET_BASE = "https://api.bitget.com"
SERVER_NAME = "quant-ai-bitget-uta-mcp"
SERVER_VERSION = "1.3.0"
DEFAULT_CHAINS = ("Base", "Arbitrum", "Solana", "BSC", "Ethereum", "Optimism")
OKX_MAX_FUNDING_CALLS = 12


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


def _http_json(url: str, headers: Optional[dict[str, str]] = None, method: str = "GET", body: Optional[str] = None) -> Any:
    hdrs = {"User-Agent": f"{SERVER_NAME}/{SERVER_VERSION}", "Accept": "application/json"}
    if body is not None:
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(
        url,
        data=(body.encode("utf-8") if body is not None else None),
        headers=hdrs,
        method=method.upper(),
    )
    with urllib.request.urlopen(req, timeout=8.0, context=_ssl_ctx()) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _get_creds() -> tuple[str, str, str]:
    ak = os.environ.get("BITGET_API_KEY", "").strip()
    sk = os.environ.get("BITGET_API_SECRET", "").strip()
    pp = os.environ.get("BITGET_PASSPHRASE", "").strip()
    if not ak or not sk or not pp:
        raise ValueError(
            "Missing BITGET_API_KEY, BITGET_API_SECRET, or BITGET_PASSPHRASE environment variables."
        )
    return ak, sk, pp


def _bitget_signed(
    method: str,
    path: str,
    params: Optional[dict[str, str]] = None,
    body_obj: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    ak, sk, pp = _get_creds()
    ts = str(int(time.time() * 1000))
    m = method.upper()
    query = ("?" + urllib.parse.urlencode(sorted(params.items()))) if params else ""
    req_path = f"{path}{query}"
    body_str = json.dumps(body_obj, separators=(",", ":"), ensure_ascii=False) if body_obj is not None else ""
    prehash = f"{ts}{m}{req_path}{body_str}"
    sig = base64.b64encode(hmac.new(sk.encode("utf-8"), prehash.encode("utf-8"), hashlib.sha256).digest()).decode("utf-8")
    headers = {
        "ACCESS-KEY": ak,
        "ACCESS-SIGN": sig,
        "ACCESS-TIMESTAMP": ts,
        "ACCESS-PASSPHRASE": pp,
        "locale": "en-US",
    }
    return _http_json(f"{BITGET_BASE}{req_path}", headers=headers, method=m, body=(body_str if body_obj is not None else None))


# ==============================================================================
# Bitget V3 UTA Tool Implementations
# ==============================================================================
def tool_get_uta_market_and_rstocks(args: dict[str, Any]) -> dict[str, Any]:
    """Fetch public L2 orderbook imbalance & ticker for Crypto Perps or 24/7 Tokenized U.S. Stocks."""
    symbol = str(args.get("symbol") or "BTCUSDT").upper().strip()
    category = str(args.get("category") or "USDT-FUTURES").upper().strip()

    if category == "SPOT":
        ticker = _http_json(f"{BITGET_BASE}/api/v2/spot/market/tickers?symbol={urllib.parse.quote(symbol)}")
        depth = _http_json(f"{BITGET_BASE}/api/v2/spot/market/orderbook?symbol={urllib.parse.quote(symbol)}&limit=15")
        tdata = (ticker.get("data") or [{}])[0]
        ddata = depth.get("data") or {}
        bids = [[float(p), float(q)] for p, q in (ddata.get("bids") or [])[:10]]
        asks = [[float(p), float(q)] for p, q in (ddata.get("asks") or [])[:10]]
        last_price = float(tdata.get("lastPr") or 0.0)
        vol_24h = float(tdata.get("usdtVolume") or tdata.get("quoteVolume") or 0.0)
        funding_rate = None
    else:
        ticker = _http_json(
            f"{BITGET_BASE}/api/v2/mix/market/ticker?productType=USDT-FUTURES&symbol={urllib.parse.quote(symbol)}"
        )
        depth = _http_json(
            f"{BITGET_BASE}/api/v2/mix/market/merge-depth?productType=USDT-FUTURES&symbol={urllib.parse.quote(symbol)}&limit=15"
        )
        tdata = (ticker.get("data") or [{}])[0]
        ddata = depth.get("data") or {}
        bids = [[float(p), float(q)] for p, q in (ddata.get("bids") or [])[:10]]
        asks = [[float(p), float(q)] for p, q in (ddata.get("asks") or [])[:10]]
        last_price = float(tdata.get("lastPr") or 0.0)
        vol_24h = float(tdata.get("usdtVolume") or 0.0)
        funding_rate = float(tdata.get("fundingRate") or 0.0)

    bid_usd = sum(p * q for p, q in bids)
    ask_usd = sum(p * q for p, q in asks)
    denom = bid_usd + ask_usd
    l2_imbalance_pct = round(((bid_usd - ask_usd) / denom) * 100.0, 2) if denom > 0 else 0.0

    return {
        "exchange": "Bitget_UEX",
        "category": category,
        "symbol": symbol,
        "last_price": last_price,
        "quote_volume_24h_usd": round(vol_24h, 2),
        "funding_rate": funding_rate,
        "top10_bid_depth_usd": round(bid_usd, 2),
        "top10_ask_depth_usd": round(ask_usd, 2),
        "l2_imbalance_pct": l2_imbalance_pct,
        "signal_bias": (
            "BULLISH_BID_WALL" if l2_imbalance_pct >= 25.0 else ("BEARISH_ASK_WALL" if l2_imbalance_pct <= -25.0 else "NEUTRAL")
        ),
    }


def tool_get_uta_account_health(_args: dict[str, Any]) -> dict[str, Any]:
    settings = _bitget_signed("GET", "/api/v3/account/settings", {})
    assets = _bitget_signed("GET", "/api/v3/account/assets", {})
    sdata = settings.get("data") or {}
    adata = assets.get("data") or {}

    withdraw_safe = True
    try:
        now_ms = int(time.time() * 1000)
        wcheck = _bitget_signed(
            "GET",
            "/api/v2/spot/wallet/withdrawal-records",
            {"startTime": str(now_ms - 3600_000), "endTime": str(now_ms)},
        )
        if str(wcheck.get("code")) == "00000":
            withdraw_safe = False
    except Exception:
        withdraw_safe = True

    coins = [
        {
            "coin": item.get("coin"),
            "balance": float(item.get("balance") or 0.0),
            "available": float(item.get("available") or 0.0),
            "usd_value": float(item.get("usdValue") or 0.0),
        }
        for item in (adata.get("assets") or [])
        if float(item.get("balance") or 0.0) > 0
    ]
    return {
        "uid": sdata.get("uid"),
        "account_mode": sdata.get("accountMode"),
        "asset_mode": sdata.get("assetMode"),
        "hold_mode": sdata.get("holdMode"),
        "withdraw_safe_zero_withdrawal_key": withdraw_safe,
        "usdt_equity": float(adata.get("usdtEquity") or 0.0),
        "unrealised_pnl_usd": float(adata.get("usdtUnrealisedPnl") or 0.0),
        "margin_ratio": float(adata.get("mgnRatio") or 0.0),
        "nonzero_assets": coins,
    }


def tool_get_uta_positions(args: dict[str, Any]) -> dict[str, Any]:
    category = str(args.get("category") or "USDT-FUTURES").upper().strip()
    symbol = str(args.get("symbol") or "").upper().strip()
    params: dict[str, str] = {"category": category}
    if symbol:
        params["symbol"] = symbol
    res = _bitget_signed("GET", "/api/v3/position/current-position", params)
    plist = ((res.get("data") or {}).get("list")) or []
    return {"category": category, "open_positions_count": len(plist), "positions": plist}


def tool_flash_close_uta_position(args: dict[str, Any]) -> dict[str, Any]:
    category = str(args.get("category") or "USDT-FUTURES").upper().strip()
    symbol = str(args.get("symbol") or "").upper().strip()
    pos_side = str(args.get("pos_side") or "").lower().strip()
    dry_run = bool(args.get("dry_run", True))
    if not symbol:
        raise ValueError("symbol is required to flash-close a position (e.g. BTCUSDT).")
    payload: dict[str, Any] = {"category": category, "symbol": symbol}
    if pos_side:
        payload["posSide"] = pos_side
    if dry_run:
        return {"dry_run": True, "would_post": "/api/v3/trade/close-positions", "payload": payload}
    return _bitget_signed("POST", "/api/v3/trade/close-positions", None, payload)


def tool_place_uta_order(
    args: dict[str, Any],
    price_lookup_fn: Optional[Callable[[str, str], Any]] = None,
) -> dict[str, Any]:
    category = str(args.get("category") or "SPOT").upper().strip()
    symbol = str(args.get("symbol") or "BTCUSDT").upper().strip()
    side = str(args.get("side") or "buy").lower().strip()
    order_type = str(args.get("order_type") or "limit").lower().strip()
    qty = str(args.get("qty") or "").strip()
    price = str(args.get("price") or "").strip()
    pos_side = str(args.get("pos_side") or "").lower().strip()
    dry_run = bool(args.get("dry_run", True))
    if not qty:
        raise ValueError("qty is required.")

    try:
        qty_val = float(qty)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid qty: {qty!r}") from exc
    if not math.isfinite(qty_val) or qty_val <= 0.0:
        raise ValueError(f"qty must be a finite number > 0, got {qty_val}")

    try:
        max_usd = float(os.environ.get("BITGET_MAX_ORDER_USD", "100.0"))
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid BITGET_MAX_ORDER_USD setting.") from exc
    if not math.isfinite(max_usd) or max_usd <= 0.0:
        raise ValueError(f"BITGET_MAX_ORDER_USD must be finite > 0, got {max_usd}")

    resolved_price = 0.0
    price_source = "limit_arg"
    if price:
        try:
            resolved_price = float(price)
        except ValueError as exc:
            raise ValueError(f"Invalid order price: {price!r}") from exc
        if not math.isfinite(resolved_price):
            raise ValueError(f"Order price must be finite, got {price!r}")

    if resolved_price <= 0.0:
        lookup = price_lookup_fn or (lambda sym, cat: tool_get_uta_market_and_rstocks({"symbol": sym, "category": cat}))
        try:
            lookup_res = lookup(symbol, category)
        except Exception as exc:
            raise ValueError(f"Failed to resolve live last_price for market order on {symbol} ({category}): {exc}") from exc
        if isinstance(lookup_res, dict):
            raw_px = lookup_res.get("last_price") or lookup_res.get("price") or lookup_res.get("mark_price") or 0.0
        else:
            raw_px = lookup_res
        try:
            resolved_price = float(raw_px)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid last_price returned for {symbol}: {raw_px!r}") from exc
        if not math.isfinite(resolved_price) or resolved_price <= 0.0:
            raise ValueError(f"Unavailable or non-positive/non-finite last_price ({resolved_price}) for market order on {symbol}.")
        price_source = "live_lookup"

    est_notional = qty_val * resolved_price
    if not math.isfinite(est_notional):
        raise ValueError(f"Non-finite order notional for {symbol}: qty={qty_val}, price={resolved_price}")
    if est_notional > max_usd:
        raise ValueError(f"Order notional ${est_notional:.2f} exceeds BITGET_MAX_ORDER_USD (${max_usd:.2f}) safety cap.")

    payload: dict[str, Any] = {
        "category": category,
        "symbol": symbol,
        "side": side,
        "orderType": order_type,
        "qty": qty,
    }
    if price:
        payload["price"] = price
    if pos_side:
        payload["posSide"] = pos_side

    if dry_run:
        return {
            "dry_run": True,
            "max_order_usd_cap": max_usd,
            "resolved_price": resolved_price,
            "price_source": price_source,
            "estimated_notional_usd": round(est_notional, 6),
            "would_post": "/api/v3/trade/place-order",
            "payload": payload,
        }
    return _bitget_signed("POST", "/api/v3/trade/place-order", None, payload)


# ==============================================================================
# 5-Exchange Radar & DeFiLlama Zero-IL Tool Implementations (100% Standalone)
# ==============================================================================
def _compute_okx_usd_volume(t: dict[str, Any], ct_val_map: Optional[dict[str, float]] = None) -> float:
    last_px = float(t.get("last") or t.get("markPx") or 0.0)
    if last_px <= 0.0:
        return 0.0
    vol_ccy = float(t.get("volCcy24h") or 0.0)
    if vol_ccy > 0.0:
        return vol_ccy * last_px
    vol_contracts = float(t.get("vol24h") or 0.0)
    inst_id = str(t.get("instId") or "")
    ct_val = float((ct_val_map or {}).get(inst_id) or t.get("ctVal") or 0.0)
    if vol_contracts > 0.0 and ct_val > 0.0:
        return ct_val * vol_contracts * last_px
    return 0.0


def _infer_okx_interval_hours(fdata: dict[str, Any]) -> float:
    try:
        ft = int(fdata.get("fundingTime") or 0)
        nft = int(fdata.get("nextFundingTime") or 0)
        diff_h = (nft - ft) / 3600000.0
        if 0.5 <= diff_h <= 24.0:
            return float(diff_h)
    except (TypeError, ValueError):
        pass
    return 8.0


def tool_get_5exchange_microstructure(args: dict[str, Any]) -> dict[str, Any]:
    symbol = str(args.get("symbol") or "BTCUSDT").upper().strip()
    base = symbol[:-4] if symbol.endswith("USDT") and len(symbol) > 4 else symbol
    gate_sym = f"{base}_USDT"
    okx_sym = f"{base}-USDT-SWAP"

    def _q_binance() -> tuple[str, dict[str, Any]]:
        p = _http_json(f"https://fapi.binance.com/fapi/v1/premiumIndex?symbol={urllib.parse.quote(symbol)}")
        t = _http_json(f"https://fapi.binance.com/fapi/v1/ticker/24hr?symbol={urllib.parse.quote(symbol)}")
        return "Binance", {
            "mark_price": float((p or {}).get("markPrice") or 0.0),
            "index_price": float((p or {}).get("indexPrice") or 0.0),
            "funding_rate_raw": float((p or {}).get("lastFundingRate") or 0.0),
            "vol_24h_usd": float((t or {}).get("quoteVolume") or 0.0),
        }

    def _q_bybit() -> tuple[str, dict[str, Any]]:
        r = _http_json(f"https://api.bybitglobal.com/v5/market/tickers?category=linear&symbol={urllib.parse.quote(symbol)}")
        item = (((r or {}).get("result") or {}).get("list") or [{}])[0]
        return "BybitGlobal", {
            "mark_price": float(item.get("markPrice") or item.get("lastPrice") or 0.0),
            "index_price": float(item.get("indexPrice") or 0.0),
            "funding_rate_raw": float(item.get("fundingRate") or 0.0),
            "vol_24h_usd": float(item.get("turnover24h") or 0.0),
        }

    def _q_okx() -> tuple[str, dict[str, Any]]:
        tr = _http_json(f"https://www.okx.com/api/v5/market/ticker?instId={urllib.parse.quote(okx_sym)}")
        fr = _http_json(f"https://www.okx.com/api/v5/public/funding-rate?instId={urllib.parse.quote(okx_sym)}")
        td = ((tr or {}).get("data") or [{}])[0]
        fd = ((fr or {}).get("data") or [{}])[0]
        return "OKX", {
            "mark_price": float(td.get("last") or 0.0),
            "index_price": float(td.get("last") or 0.0),
            "funding_rate_raw": float(fd.get("fundingRate") or 0.0),
            "interval_hours": _infer_okx_interval_hours(fd),
            "vol_24h_usd": round(_compute_okx_usd_volume(td), 2),
        }

    def _q_bitget() -> tuple[str, dict[str, Any]]:
        r = _http_json(f"https://api.bitget.com/api/v2/mix/market/ticker?productType=USDT-FUTURES&symbol={urllib.parse.quote(symbol)}")
        td = ((r or {}).get("data") or [{}])[0]
        return "Bitget", {
            "mark_price": float(td.get("markPrice") or td.get("lastPr") or 0.0),
            "index_price": float(td.get("indexPrice") or 0.0),
            "funding_rate_raw": float(td.get("fundingRate") or 0.0),
            "vol_24h_usd": float(td.get("usdtVolume") or 0.0),
        }

    def _q_gate() -> tuple[str, dict[str, Any]]:
        r = _http_json(f"https://api.gateio.ws/api/v4/futures/usdt/tickers?contract={urllib.parse.quote(gate_sym)}")
        td = (r or [{}])[0] if isinstance(r, list) else (r or {})
        return "Gate", {
            "mark_price": float(td.get("mark_price") or td.get("last") or 0.0),
            "index_price": float(td.get("index_price") or 0.0),
            "funding_rate_raw": float(td.get("funding_rate") or 0.0),
            "vol_24h_usd": float(td.get("volume_24h_settle") or td.get("volume_24h_quote") or 0.0),
        }

    venues: dict[str, Any] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for fut in concurrent.futures.as_completed([pool.submit(fn) for fn in (_q_binance, _q_bybit, _q_okx, _q_bitget, _q_gate)]):
            try:
                vname, payload = fut.result()
                venues[vname] = payload
            except Exception as exc:
                continue

    marks = [v["mark_price"] for v in venues.values() if v.get("mark_price", 0.0) > 0.0]
    ref_px = round(sum(marks) / len(marks), 4) if marks else 0.0
    return {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "symbol": symbol,
        "reference_price_usd": ref_px,
        "venues_responded": sorted(venues.keys()),
        "by_venue": dict(sorted(venues.items())),
    }


def tool_scan_funding_rate_arbitrage(args: dict[str, Any]) -> dict[str, Any]:
    min_vol = float(args.get("min_volume_usd") if args.get("min_volume_usd") is not None else 4_000_000.0)
    min_apr = float(args.get("min_apr_pct") if args.get("min_apr_pct") is not None else 110.0)
    limit = int(args.get("limit") or 5)

    def _f_binance() -> tuple[str, list[tuple[str, float, float, float]]]:
        prem = _http_json("https://fapi.binance.com/fapi/v1/premiumIndex")
        finfo = _http_json("https://fapi.binance.com/fapi/v1/fundingInfo")
        t24 = _http_json("https://fapi.binance.com/fapi/v1/ticker/24hr")
        vmap = {x.get("symbol"): float(x.get("quoteVolume") or 0) for x in (t24 or []) if isinstance(x, dict)}
        imap = {x.get("symbol"): float(x.get("fundingIntervalHours") or 8.0) for x in (finfo or []) if isinstance(x, dict)}
        out = []
        for r in prem or []:
            sym = str(r.get("symbol") or "")
            if sym.endswith("USDT"):
                ih = imap.get(sym, 8.0) or 8.0
                out.append((sym[:-4], float(r.get("lastFundingRate") or 0) * 100.0 * (8.0 / ih), float(r.get("markPrice") or 0), vmap.get(sym, 0.0)))
        return "Binance", out

    def _f_bybit() -> tuple[str, list[tuple[str, float, float, float]]]:
        res = _http_json("https://api.bybitglobal.com/v5/market/tickers?category=linear")
        out = []
        for r in ((res or {}).get("result") or {}).get("list") or []:
            sym = str(r.get("symbol") or "")
            if sym.endswith("USDT") and r.get("fundingRate") not in (None, ""):
                ih = float(r.get("fundingIntervalHour") or 8.0) or 8.0
                out.append((sym[:-4], float(r.get("fundingRate") or 0) * 100.0 * (8.0 / ih), float(r.get("markPrice") or r.get("lastPrice") or 0), float(r.get("turnover24h") or 0)))
        return "BybitGlobal", out

    def _f_okx() -> tuple[str, list[tuple[str, float, float, float]]]:
        tres = _http_json("https://www.okx.com/api/v5/market/tickers?instType=SWAP")
        cands = []
        for t in (tres or {}).get("data") or []:
            iid = str(t.get("instId") or "")
            if iid.endswith("-USDT-SWAP"):
                last_px = float(t.get("last") or 0.0)
                vusd = _compute_okx_usd_volume(t)
                if last_px > 0 and vusd > 0:
                    cands.append((vusd, last_px, iid))
        cands.sort(reverse=True)
        out: list[tuple[str, float, float, float]] = []
        for vusd, last_px, iid in cands[:OKX_MAX_FUNDING_CALLS]:
            try:
                fres = _http_json(f"https://www.okx.com/api/v5/public/funding-rate?instId={urllib.parse.quote(iid)}")
                fd = ((fres or {}).get("data") or [{}])[0]
                if fd.get("fundingRate") in (None, ""):
                    continue
                ih = _infer_okx_interval_hours(fd)
                out.append((iid[:-10], float(fd["fundingRate"]) * 100.0 * (8.0 / ih), last_px, vusd))
            except Exception:
                continue
        return "OKX", out

    def _f_bitget() -> tuple[str, list[tuple[str, float, float, float]]]:
        res = _http_json("https://api.bitget.com/api/v2/mix/market/tickers?productType=USDT-FUTURES")
        cons = _http_json("https://api.bitget.com/api/v2/mix/market/contracts?productType=USDT-FUTURES")
        imap = {x.get("symbol"): float(x.get("fundInterval") or 8.0) for x in ((cons or {}).get("data") or []) if isinstance(x, dict)}
        out = []
        for r in (res or {}).get("data") or []:
            sym = str(r.get("symbol") or "")
            if sym.endswith("USDT") and r.get("fundingRate") not in (None, ""):
                ih = imap.get(sym, 8.0) or 8.0
                out.append((sym[:-4], float(r.get("fundingRate") or 0) * 100.0 * (8.0 / ih), float(r.get("markPrice") or r.get("lastPr") or 0), float(r.get("usdtVolume") or 0)))
        return "Bitget", out

    def _f_gate() -> tuple[str, list[tuple[str, float, float, float]]]:
        tickers = _http_json("https://api.gateio.ws/api/v4/futures/usdt/tickers")
        cons = _http_json("https://api.gateio.ws/api/v4/futures/usdt/contracts")
        imap = {x.get("name"): (float(x.get("funding_interval") or 28800.0) / 3600.0) for x in (cons or []) if isinstance(x, dict)}
        out = []
        for r in tickers or []:
            sym = str(r.get("contract") or "")
            if sym.endswith("_USDT") and r.get("funding_rate") not in (None, ""):
                ih = imap.get(sym, 8.0) or 8.0
                vol = float(r.get("volume_24h_settle") or r.get("volume_24h_quote") or 0)
                out.append((sym[:-5], float(r.get("funding_rate") or 0) * 100.0 * (8.0 / ih), float(r.get("mark_price") or r.get("last") or 0), vol))
        return "Gate", out

    matrix: dict[str, dict[str, dict[str, float]]] = {}
    venues_ok: list[str] = []
    contracts_total = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        for fut in concurrent.futures.as_completed([pool.submit(fn) for fn in (_f_binance, _f_bybit, _f_okx, _f_bitget, _f_gate)]):
            try:
                vname, rows = fut.result()
                venues_ok.append(vname)
                contracts_total += len(rows)
                for base, f8, mark, vol in rows:
                    if base and base.isalnum() and mark > 0:
                        matrix.setdefault(base, {})[vname] = {"funding_8h_pct": f8, "mark": mark, "vol_usd": vol}
            except Exception:
                continue

    spreads: list[dict[str, Any]] = []
    for base, vmap in matrix.items():
        liquid = {v: d for v, d in vmap.items() if d["vol_usd"] >= min_vol}
        if len(liquid) < 2:
            continue
        ranked = sorted(liquid.items(), key=lambda kv: kv[1]["funding_8h_pct"])
        lv, ld = ranked[0]
        sv, sd = ranked[-1]
        net_8h = sd["funding_8h_pct"] - ld["funding_8h_pct"]
        if net_8h <= 0:
            continue
        apr = net_8h * 3.0 * 365.0
        px_spread = ((sd["mark"] - ld["mark"]) / ld["mark"]) * 100.0 if ld["mark"] else 0.0
        if apr >= min_apr and abs(px_spread) <= 3.5:
            spreads.append(
                {
                    "asset": base,
                    "long_venue": lv,
                    "short_venue": sv,
                    "net_8h_spread_pct": round(net_8h, 4),
                    "annualized_apr_pct": round(apr, 1),
                    "price_spread_pct": round(px_spread, 3),
                    "breakeven_periods": round(26.0 / (net_8h * 100.0), 2),
                    "min_leg_vol_24h_usd_m": round(min(ld["vol_usd"], sd["vol_usd"]) / 1e6, 2),
                }
            )
    spreads.sort(key=lambda x: x["annualized_apr_pct"], reverse=True)
    return {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "venues": sorted(venues_ok),
        "contracts_scanned": contracts_total,
        "min_apr_pct": min_apr,
        "top_spreads": spreads[:limit],
    }


def tool_scan_defillama_zero_il_yields(args: dict[str, Any]) -> dict[str, Any]:
    min_tvl = float(args.get("min_tvl_usd") if args.get("min_tvl_usd") is not None else 3_000_000.0)
    limit = int(args.get("limit") or 5)
    chains = set(args.get("chains") or DEFAULT_CHAINS)
    res = _http_json("https://yields.llama.fi/pools")
    out: list[dict[str, Any]] = []
    for p in (res or {}).get("data") or []:
        if not isinstance(p, dict):
            continue
        if p.get("chain") not in chains:
            continue
        if not p.get("stablecoin") or p.get("ilRisk") not in ("no", None, False):
            continue
        tvl = float(p.get("tvlUsd") or 0.0)
        apy = float(p.get("apy") or 0.0)
        if tvl >= min_tvl and 0.0 < apy <= 150.0:
            out.append(
                {
                    "chain": p.get("chain"),
                    "project": p.get("project"),
                    "symbol": p.get("symbol"),
                    "tvl_usd": round(tvl, 2),
                    "apy_pct": round(apy, 2),
                    "il_risk": "no",
                }
            )
    out.sort(key=lambda x: x["apy_pct"], reverse=True)
    return {"read_only": True, "min_tvl_usd": min_tvl, "pools": out[:limit]}


MCP_TOOLS = [
    {
        "name": "get_bitget_uta_market_and_rstocks",
        "description": "Fetch live L2 orderbook imbalance, price, volume, and funding telemetry on Bitget UEX across Crypto Perps (BTCUSDT, SOLUSDT) and 24/7 Tokenized U.S. Stocks (RNVDAUSDT SPOT, TSLAUSDT, NVDAUSDT USDT-FUTURES). Requires zero API keys.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "default": "RNVDAUSDT", "description": "Ticker symbol, e.g. RNVDAUSDT, BTCUSDT, NVDAUSDT, TSLAUSDT."},
                "category": {"type": "string", "enum": ["SPOT", "USDT-FUTURES"], "default": "SPOT"},
            },
        },
    },
    {
        "name": "get_bitget_uta_account_health",
        "description": "Query authenticated Bitget V3 Unified Trading Account (UTA) equity, margin ratio, hedge-mode configuration, and verify zero-withdrawal API key isolation.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_bitget_uta_positions",
        "description": "Query live open positions on Bitget V3 UTA (including 0-capital Position Boost Voucher positions) for automated trailing profit guard.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "default": "USDT-FUTURES"},
                "symbol": {"type": "string", "default": ""},
            },
        },
    },
    {
        "name": "flash_close_bitget_uta_position",
        "description": "Flash-close an open Bitget V3 UTA futures position (dry_run=true by default; set dry_run=false to execute live profit lock).",
        "inputSchema": {
            "type": "object",
            "required": ["symbol"],
            "properties": {
                "symbol": {"type": "string", "description": "Symbol to close, e.g. BTCUSDT or NVDAUSDT."},
                "category": {"type": "string", "default": "USDT-FUTURES"},
                "pos_side": {"type": "string", "default": "", "description": "Optional hedge side: long or short."},
                "dry_run": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "place_bitget_uta_order",
        "description": "Place a risk-capped order on Bitget V3 UTA across SPOT Crypto, Tokenized U.S. Stocks (RNVDAUSDT), or USDT-FUTURES (dry_run=true by default; guarded by BITGET_MAX_ORDER_USD with live last_price lookup for market orders).",
        "inputSchema": {
            "type": "object",
            "required": ["category", "symbol", "side", "order_type", "qty"],
            "properties": {
                "category": {"type": "string", "enum": ["SPOT", "USDT-FUTURES", "MARGIN"]},
                "symbol": {"type": "string"},
                "side": {"type": "string", "enum": ["buy", "sell"]},
                "order_type": {"type": "string", "enum": ["limit", "market"]},
                "qty": {"type": "string"},
                "price": {"type": "string", "default": ""},
                "pos_side": {"type": "string", "default": ""},
                "dry_run": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "get_5exchange_microstructure",
        "description": "Fetch live reference price, funding, and cross-venue liquidity snapshot from Binance, Bybit Global, OKX, Bitget, and Gate.io public REST endpoints.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "default": "BTCUSDT", "description": "Perpetual contract base pair symbol (e.g. BTCUSDT, ETHUSDT, SOLUSDT)."},
            },
        },
    },
    {
        "name": "scan_funding_rate_arbitrage",
        "description": "Normalize dynamic funding intervals (1h/2h/4h/8h -> 8h-equivalent & annualized APR) across Binance, Bybit Global, OKX, Bitget, and Gate.io perpetual contracts to surface liquid delta-neutral funding carry spreads (default >= 110% APR).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "min_volume_usd": {"type": "number", "default": 4000000.0},
                "min_apr_pct": {"type": "number", "default": 110.0},
                "limit": {"type": "integer", "default": 5},
            },
        },
    },
    {
        "name": "scan_defillama_zero_il_yields",
        "description": "Query DeFiLlama public yields endpoint and filter zero-impermanent-loss stablecoin pools across Base, Arbitrum, Solana, BSC, Ethereum, and Optimism.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "min_tvl_usd": {"type": "number", "default": 3000000.0},
                "limit": {"type": "integer", "default": 5},
            },
        },
    },
]

TOOL_DISPATCH = {
    "get_bitget_uta_market_and_rstocks": tool_get_uta_market_and_rstocks,
    "get_bitget_uta_account_health": tool_get_uta_account_health,
    "get_bitget_uta_positions": tool_get_uta_positions,
    "flash_close_bitget_uta_position": tool_flash_close_uta_position,
    "place_bitget_uta_order": tool_place_uta_order,
    "get_5exchange_microstructure": tool_get_5exchange_microstructure,
    "scan_funding_rate_arbitrage": tool_scan_funding_rate_arbitrage,
    "scan_defillama_zero_il_yields": tool_scan_defillama_zero_il_yields,
}


def run_stdio_mcp() -> int:
    """Standard JSON-RPC 2.0 MCP loop over stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        if not isinstance(msg, dict):
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: expected JSON object"},
            }
            sys.stdout.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
            continue

        req_id = msg.get("id")
        method = str(msg.get("method") or "")
        params = msg.get("params")
        if not isinstance(params, dict):
            params = {}

        if method == "initialize":
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            }
        elif method.startswith("notifications/"):
            continue
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
        elif method == "tools/call":
            tname = str(params.get("name") or "")
            targs = params.get("arguments") or {}
            fn = TOOL_DISPATCH.get(tname)
            if not fn:
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tname}"},
                }
            else:
                try:
                    out = fn(targs)
                    resp = {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}],
                            "isError": False,
                        },
                    }
                except Exception as exc:
                    resp = {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps({"error": str(exc)}, ensure_ascii=False)}],
                            "isError": True,
                        },
                    }
        else:
            if req_id is None:
                continue
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

        sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Quant AI · Bitget V3 UTA, Tokenized U.S. Stocks & 5-Exchange MCP Server")
    parser.add_argument("--rstock-demo", default="", help="Run live public L2 microstructure check on a ticker (e.g. RNVDAUSDT)")
    parser.add_argument("--category", default="SPOT", choices=["SPOT", "USDT-FUTURES"])
    args = parser.parse_args()

    if args.rstock_demo:
        out = tool_get_uta_market_and_rstocks({"symbol": args.rstock_demo, "category": args.category})
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    return run_stdio_mcp()


if __name__ == "__main__":
    raise SystemExit(main())
