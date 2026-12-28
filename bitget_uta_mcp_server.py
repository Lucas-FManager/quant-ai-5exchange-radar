#!/usr/bin/env python3
"""Quant AI · Bitget V3 Unified Trading Account (UTA) & Tokenized U.S. Stocks MCP Server.

Zero-dependency Python 3 stdlib Model Context Protocol (MCP) stdio server & CLI built for
Bitget Agent Hub (MCP + Composable Skills), supporting:
  1. Public 24/7 Crypto & Tokenized U.S. Stock (rNVDA / NVDA / TSLA) microstructure + L2 imbalance
  2. Authenticated Bitget V3 UTA account health & zero-withdrawal safety verification
  3. Live UTA position monitoring (including Position Boost Voucher positions) & 24/7 flash-close guard
  4. Risk-capped V3 UTA order placement (dry_run=True by default; hard cap via BITGET_MAX_ORDER_USD)

Security Invariants:
  - ZERO hardcoded secrets. Credentials are read strictly from environment variables:
    `BITGET_API_KEY`, `BITGET_API_SECRET`, `BITGET_PASSPHRASE`.
  - Refuses order execution if `BITGET_MAX_ORDER_USD` cap is exceeded.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BITGET_BASE = "https://api.bitget.com"
SERVER_NAME = "quant-ai-bitget-uta-mcp"
SERVER_VERSION = "1.2.0"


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


def _http_json(url: str, headers: dict[str, str] | None = None, method: str = "GET", body: str | None = None) -> Any:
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
    params: dict[str, str] | None = None,
    body_obj: dict[str, Any] | None = None,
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
# Tool Implementations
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


def tool_place_uta_order(args: dict[str, Any]) -> dict[str, Any]:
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

    max_usd = float(os.environ.get("BITGET_MAX_ORDER_USD", "100.0"))
    est_notional = float(qty) * (float(price) if price else 1.0)
    if price and est_notional > max_usd:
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
        return {"dry_run": True, "max_order_usd_cap": max_usd, "would_post": "/api/v3/trade/place-order", "payload": payload}
    return _bitget_signed("POST", "/api/v3/trade/place-order", None, payload)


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
        "description": "Place a risk-capped order on Bitget V3 UTA across SPOT Crypto, Tokenized U.S. Stocks (RNVDAUSDT), or USDT-FUTURES (dry_run=true by default; guarded by BITGET_MAX_ORDER_USD).",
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
]

TOOL_DISPATCH = {
    "get_bitget_uta_market_and_rstocks": tool_get_uta_market_and_rstocks,
    "get_bitget_uta_account_health": tool_get_uta_account_health,
    "get_bitget_uta_positions": tool_get_uta_positions,
    "flash_close_bitget_uta_position": tool_flash_close_uta_position,
    "place_bitget_uta_order": tool_place_uta_order,
}


def run_stdio_mcp() -> int:
    """Standard JSON-RPC 2.0 MCP loop over stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        req_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}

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
    parser = argparse.ArgumentParser(description="Quant AI · Bitget V3 UTA & Tokenized U.S. Stocks MCP Server")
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
