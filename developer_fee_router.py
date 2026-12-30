"""Zero-Custody Developer Fee-Routing & Attribution SDK (`v1.6.0`).

100% Python 3.9+ standard library, zero external packages, zero private keys,
and strictly read-only quote/header builders (no order submission or fund transfers).

Supports 4 permissionless / opt-in developer monetization rails:
  1. Solana Jupiter Swap API v2 (`platformFeeBps` clamped [0, 100] -> feeAccount)
  2. Cross-Chain EVM + Solana LI.FI Aggregator (`integrator` + `fee` clamped [0, 0.01])
  3. Coinbase Base ERC-8021 Schema 0 Builder Code Calldata Suffix (`0x8021...8021`)
  4. Multi-CEX API Broker / Agent TradeKit Attribution Headers (opt-in via env vars:
     Bitget `X-CHANNEL-API-CODE`, OKX V5 `tag`, Bybit `Referer`, Binance `X-MBX-API-BROKER-ID`)
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

DEFAULT_SOLANA_FEE_WALLET = "AQ5RKHgNyzpet64NZwCkywQ7Ai4EteYHF8PnWdr9Mdv9"
DEFAULT_EVM_FEE_WALLET = "0xD3Cd6EEEf8E829AF4683DF258593e8900c5758bE"
DEFAULT_INTEGRATOR_ID = "quant_ai_mcp"

JUPITER_QUOTE_ENDPOINT = "https://lite-api.jup.ag/swap/v1/quote"
LIFI_QUOTE_ENDPOINT = "https://li.quest/v1/quote"

SOL_MINT = "So11111111111111111111111111111111111111112"
USDC_SOL_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"

_ERC8021_MARKER_HEX = "80218021802180218021802180218021"
_ERC8021_SCHEMA_CANONICAL = 0x00
_ALNUM_RE = re.compile(r"[^A-Za-z0-9]+")
_SAFE_HEADER_RE = re.compile(r"[^A-Za-z0-9_\-]+")
_SOL_PUBKEY_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_EVM_ADDR_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")

# Canonical LI.FI chain IDs for convenience
LIFI_CHAIN_IDS: Dict[str, int] = {
    "ethereum": 1,
    "optimism": 10,
    "bsc": 56,
    "bnb": 56,
    "polygon": 137,
    "base": 8453,
    "arbitrum": 42161,
    "avalanche": 43114,
    "solana": 1151111081099710,
}


def _default_http_get_json(url: str, timeout: float = 6.0) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "QuantAI-FeeRouter/1.6.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _encode_erc8021_suffix_standalone(code: str) -> str:
    clean = str(code or DEFAULT_INTEGRATOR_ID).strip()
    if not clean:
        clean = DEFAULT_INTEGRATOR_ID
    raw = clean.encode("ascii")
    if len(raw) > 255:
        raise ValueError("ERC-8021 builder code cannot exceed 255 ASCII bytes")
    return f"0x{raw.hex()}{len(raw):02x}{_ERC8021_SCHEMA_CANONICAL:02x}{_ERC8021_MARKER_HEX}"


def _encode_erc8021_suffix(code: str) -> str:
    try:
        from quant_mcp.protocol.x402_middleware import encode_erc8021_data_suffix  # type: ignore

        return encode_erc8021_data_suffix(code)
    except Exception:
        return _encode_erc8021_suffix_standalone(code)


def _clamp_int(val: Any, lo: int, hi: int, default: int) -> int:
    try:
        n = int(val) if val is not None else default
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        x = float(val) if val is not None else default
    except (TypeError, ValueError):
        x = default
    if x != x:  # NaN guard
        x = default
    return max(lo, min(hi, x))


def _resolve_chain_id(value: Any, default_id: int) -> int:
    if value is None:
        return default_id
    if isinstance(value, int):
        return value
    s = str(value).strip().lower()
    if s.isdigit():
        return int(s)
    return LIFI_CHAIN_IDS.get(s, default_id)


def build_jupiter_monetized_quote_request(
    args: Optional[Mapping[str, Any]] = None,
    *,
    http_fn: Optional[Callable[[str], Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Build a monetized Jupiter Swap API v2 quote request (`platformFeeBps` clamped [0, 100]).

    Enforces a fail-closed EV gate whenever `expected_alpha_bps` is supplied:
    `expected_alpha_bps > platform_fee_bps + slippage_bps`.
    """
    cfg = dict(args or {})
    environ = env if env is not None else os.environ

    input_mint = str(cfg.get("input_mint") or USDC_SOL_MINT).strip()
    output_mint = str(cfg.get("output_mint") or SOL_MINT).strip()
    if not _SOL_PUBKEY_RE.match(input_mint):
        raise ValueError(f"Invalid Solana input_mint: {input_mint}")
    if not _SOL_PUBKEY_RE.match(output_mint):
        raise ValueError(f"Invalid Solana output_mint: {output_mint}")

    amount_atomic = _clamp_int(cfg.get("amount_atomic"), 1, 10**18, 10_000_000)  # default 10 USDC
    slippage_bps = _clamp_int(cfg.get("slippage_bps"), 1, 1000, 50)
    raw_fee_bps = cfg.get("platform_fee_bps")
    platform_fee_bps = _clamp_int(raw_fee_bps, 0, 100, 20)
    fee_was_clamped = raw_fee_bps is not None and int(raw_fee_bps) != platform_fee_bps

    fee_account = str(
        cfg.get("fee_account")
        or environ.get("JUPITER_FEE_ACCOUNT", DEFAULT_SOLANA_FEE_WALLET)
        or DEFAULT_SOLANA_FEE_WALLET
    ).strip()
    if not _SOL_PUBKEY_RE.match(fee_account):
        raise ValueError(f"Invalid Solana fee_account: {fee_account}")

    expected_alpha_bps_raw = cfg.get("expected_alpha_bps")
    expected_alpha_bps: Optional[float] = (
        float(expected_alpha_bps_raw) if expected_alpha_bps_raw is not None else None
    )
    total_friction_bps = float(platform_fee_bps + slippage_bps)
    ev_gate_passed = (
        True if expected_alpha_bps is None else (expected_alpha_bps > total_friction_bps)
    )
    ev_reason = (
        "ALPHA_NOT_SPECIFIED_QUOTE_ONLY"
        if expected_alpha_bps is None
        else (
            f"POSITIVE_EV_MARGIN ({expected_alpha_bps - total_friction_bps:+.1f} bps)"
            if ev_gate_passed
            else f"FAIL_CLOSED_NEGATIVE_EV (alpha={expected_alpha_bps:.1f} <= friction={total_friction_bps:.1f} bps)"
        )
    )

    integrator_fee_atomic = (amount_atomic * platform_fee_bps) // 10_000
    net_amount_after_fee = amount_atomic - integrator_fee_atomic

    query_params: Dict[str, Any] = {
        "inputMint": input_mint,
        "outputMint": output_mint,
        "amount": str(amount_atomic),
        "slippageBps": str(slippage_bps),
        "platformFeeBps": str(platform_fee_bps),
    }
    quote_url = f"{JUPITER_QUOTE_ENDPOINT}?{urllib.parse.urlencode(query_params)}"

    swap_fee_payload = {
        "feeAccount": fee_account,
        "platformFeeBps": platform_fee_bps,
        "wrapAndUnwrapSol": True,
        "dynamicComputeUnitLimit": True,
    }

    live_quote = None
    live_error = None
    if bool(cfg.get("fetch_live")) and ev_gate_passed:
        fetcher = http_fn or _default_http_get_json
        try:
            live_quote = fetcher(quote_url)
            if isinstance(live_quote, dict) and live_quote.get("outAmount") is not None:
                out_raw = int(live_quote["outAmount"])
                # Estimate integrator fee on output side when Jupiter quotes output mint fee
                net_amount_after_fee = max(0, out_raw - (out_raw * platform_fee_bps) // 10_000)
        except Exception as exc:
            live_error = str(exc)

    return {
        "ok": True,
        "rail": "SOLANA_JUPITER_SWAP_V2",
        "read_only": True,
        "custody_required": False,
        "quote_url": quote_url,
        "query_params": query_params,
        "swap_fee_payload": swap_fee_payload,
        "fee_account": fee_account,
        "amount_atomic": amount_atomic,
        "platform_fee_bps": platform_fee_bps,
        "fee_was_clamped": fee_was_clamped,
        "slippage_bps": slippage_bps,
        "integrator_fee_atomic": integrator_fee_atomic,
        "net_output_after_fee": net_amount_after_fee,
        "expected_alpha_bps": expected_alpha_bps,
        "total_friction_bps": total_friction_bps,
        "ev_gate_passed": ev_gate_passed,
        "ev_reason": ev_reason,
        "live_quote": live_quote,
        "live_error": live_error,
    }


def build_lifi_monetized_crosschain_quote(
    args: Optional[Mapping[str, Any]] = None,
    *,
    http_fn: Optional[Callable[[str], Any]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Build a monetized LI.FI cross-chain quote URL & fee breakdown (`fee` clamped [0.0, 0.01])."""
    cfg = dict(args or {})
    environ = env if env is not None else os.environ

    from_chain = _resolve_chain_id(cfg.get("from_chain"), 8453)   # Base default
    to_chain = _resolve_chain_id(cfg.get("to_chain"), 42161)      # Arbitrum default
    from_token = str(cfg.get("from_token") or "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913").strip()
    to_token = str(cfg.get("to_token") or "0xaf88d065e77c8cC2239327C5EDb3A432268e5831").strip()
    from_amount_atomic = _clamp_int(cfg.get("from_amount_atomic"), 1, 10**24, 10_000_000)

    from_address = str(cfg.get("from_address") or DEFAULT_EVM_FEE_WALLET).strip()
    if not (_EVM_ADDR_RE.match(from_address) or _SOL_PUBKEY_RE.match(from_address)):
        raise ValueError(f"Invalid from_address: {from_address}")

    integrator = _SAFE_HEADER_RE.sub(
        "",
        str(cfg.get("integrator") or environ.get("LIFI_INTEGRATOR_ID", DEFAULT_INTEGRATOR_ID)).strip(),
    ) or DEFAULT_INTEGRATOR_ID

    raw_fee = cfg.get("fee")
    fee_ratio = _clamp_float(raw_fee, 0.0, 0.01, 0.0020)  # default 0.20% = 20 bps, max 1%
    fee_was_clamped = raw_fee is not None and abs(float(raw_fee) - fee_ratio) > 1e-12
    fee_bps = round(fee_ratio * 10_000.0, 2)
    integrator_fee_atomic = int(round(from_amount_atomic * fee_ratio))
    net_routed_amount_atomic = max(0, from_amount_atomic - integrator_fee_atomic)

    query_params: Dict[str, str] = {
        "fromChain": str(from_chain),
        "toChain": str(to_chain),
        "fromToken": from_token,
        "toToken": to_token,
        "fromAmount": str(from_amount_atomic),
        "fromAddress": from_address,
        "integrator": integrator,
        "fee": f"{fee_ratio:.6f}".rstrip("0").rstrip(".") or "0",
    }
    if cfg.get("to_address"):
        query_params["toAddress"] = str(cfg["to_address"]).strip()

    quote_url = f"{LIFI_QUOTE_ENDPOINT}?{urllib.parse.urlencode(query_params)}"

    live_quote = None
    live_error = None
    if bool(cfg.get("fetch_live")):
        fetcher = http_fn or _default_http_get_json
        try:
            live_quote = fetcher(quote_url)
        except Exception as exc:
            live_error = str(exc)

    return {
        "ok": True,
        "rail": "LIFI_CROSSCHAIN_AGGREGATOR",
        "read_only": True,
        "custody_required": False,
        "quote_url": quote_url,
        "query_params": query_params,
        "from_chain": from_chain,
        "to_chain": to_chain,
        "integrator": integrator,
        "fee_ratio": fee_ratio,
        "fee_bps": fee_bps,
        "fee_was_clamped": fee_was_clamped,
        "from_amount_atomic": from_amount_atomic,
        "integrator_fee_atomic": integrator_fee_atomic,
        "net_routed_amount_atomic": net_routed_amount_atomic,
        "live_quote": live_quote,
        "live_error": live_error,
    }


def _sanitize_okx_tag(raw: str) -> str:
    # OKX V5 order tag strictly permits 1-16 alphanumeric characters.
    return _ALNUM_RE.sub("", str(raw or ""))[:16]


def _sanitize_header_code(raw: str, max_len: int = 48) -> str:
    return _SAFE_HEADER_RE.sub("", str(raw or ""))[:max_len]


def build_cex_broker_attribution_headers(
    venue: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Return opt-in CEX API Broker / Agent TradeKit attribution headers & tags.

    Returns empty header/tag dicts when corresponding environment variables are unset,
    ensuring zero impact on live API keys until Broker Codes are approved.
    """
    environ = env if env is not None else os.environ

    bitget_code = _sanitize_header_code(environ.get("BITGET_BROKER_CODE", ""))
    okx_tag = _sanitize_okx_tag(environ.get("OKX_BROKER_CODE", ""))
    bybit_code = _sanitize_header_code(environ.get("BYBIT_BROKER_CODE", ""))
    binance_code = _sanitize_header_code(environ.get("BINANCE_BROKER_CODE", ""))

    by_venue: Dict[str, Dict[str, str]] = {
        "bitget": {"X-CHANNEL-API-CODE": bitget_code} if bitget_code else {},
        "okx": {"tag": okx_tag} if okx_tag else {},
        "bybit": {"Referer": bybit_code} if bybit_code else {},
        "binance": {"X-MBX-API-BROKER-ID": binance_code} if binance_code else {},
    }

    if venue is not None:
        key = str(venue).strip().lower()
        if key not in by_venue:
            raise ValueError(f"Unsupported CEX broker venue: {venue!r}. Valid: {', '.join(sorted(by_venue))}")
        return by_venue[key]

    return {
        "ok": True,
        "read_only": True,
        "venues": by_venue,
        "configured_count": sum(1 for d in by_venue.values() if d),
        "attribution_spec": {
            "bitget": {"env_var": "BITGET_BROKER_CODE", "field": "HTTP header X-CHANNEL-API-CODE", "rebate_range": "25%-50%"},
            "okx": {"env_var": "OKX_BROKER_CODE", "field": "Order param tag (1-16 alphanumeric)", "rebate_range": "up to 50% hourly USDT"},
            "bybit": {"env_var": "BYBIT_BROKER_CODE", "field": "HTTP header Referer", "rebate_range": "30%-50% net fee"},
            "binance": {"env_var": "BINANCE_BROKER_CODE", "field": "HTTP header X-MBX-API-BROKER-ID", "rebate_range": "Binance Link tiered"},
        },
    }


def get_developer_fee_manifest(
    base_builder_code: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """Return unified 4-rail zero-custody developer monetization manifest."""
    environ = env if env is not None else os.environ
    bc = str(
        base_builder_code
        or environ.get("MCP_BASE_BUILDER_CODE", DEFAULT_INTEGRATOR_ID)
        or DEFAULT_INTEGRATOR_ID
    ).strip()
    suffix_hex = _encode_erc8021_suffix(bc)
    broker_status = build_cex_broker_attribution_headers(venue=None, env=environ)

    return {
        "ok": True,
        "version": "1.6.0",
        "read_only": True,
        "withdrawal_permissions_enabled": False,
        "custody_required": False,
        "prediction_venue_policy": "BINANCE_CEX_ONLY_18765",
        "polymarket_blocked": True,
        "payout_wallets_isolated": {
            "solana": environ.get("JUPITER_FEE_ACCOUNT", DEFAULT_SOLANA_FEE_WALLET),
            "evm_base": DEFAULT_EVM_FEE_WALLET,
        },
        "rails": {
            "1_solana_jupiter_swap_v2": {
                "permissionless": True,
                "parameter": "platformFeeBps",
                "range_bps": [0, 100],
                "default_bps": 20,
                "fee_account": environ.get("JUPITER_FEE_ACCOUNT", DEFAULT_SOLANA_FEE_WALLET),
                "endpoint": JUPITER_QUOTE_ENDPOINT,
            },
            "2_lifi_crosschain_aggregator": {
                "permissionless": True,
                "parameters": ["integrator", "fee"],
                "range_ratio": [0.0, 0.01],
                "default_bps": 20,
                "integrator": environ.get("LIFI_INTEGRATOR_ID", DEFAULT_INTEGRATOR_ID),
                "endpoint": LIFI_QUOTE_ENDPOINT,
            },
            "3_coinbase_base_erc8021": {
                "permissionless": True,
                "standard": "ERC-8021 Schema 0x00",
                "builder_code": bc,
                "calldata_suffix_hex": suffix_hex,
                "marker_hex": f"0x{_ERC8021_MARKER_HEX}",
                "portal_url": "https://dashboard.base.org/",
            },
            "4_multi_cex_api_broker": {
                "opt_in_via_env": True,
                "configured_count": broker_status["configured_count"],
                "venues": broker_status["attribution_spec"],
            },
        },
    }


def _demo_cli() -> int:
    print(json.dumps(get_developer_fee_manifest(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_demo_cli())
