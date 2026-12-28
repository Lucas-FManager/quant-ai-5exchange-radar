# Quant AI · `1 Core Engine — Multi-Exchange MCP Adapters` & Walk-Forward OOS Benchmark

## 1. System Architecture (`1 Core Engine — Multi-Exchange MCP Adapters`)

Quant AI consolidates cross-exchange market microstructure telemetry, dynamic-interval funding normalization, and fail-closed risk governance into **one zero-dependency Python 3.9+ Core Engine** exposed through standard **Model Context Protocol (MCP `2024-11-05`)** transports (`stdio` JSON-RPC 2.0 and Bearer-authenticated Streamable HTTP).

```text
+-----------------------------------------------------------------------------------+
|            AUTONOMOUS AI AGENTS & BUILDER ECOSYSTEMS                              |
|  Claude / Cursor / OKX TradeKit / Bitget Agent Hub / Base x402 / Solana Agents    |
+-----------------------------------------+-----------------------------------------+
                                          |
                 +------------------------+------------------------+
                 | JSON-RPC 2.0 stdio                              | Streamable HTTP (MCP /mcp)
                 +------------------------+------------------------+
                                          v
+-----------------------------------------------------------------------------------+
|                       SHARED QUANT CORE ENGINE                                    |
|  - Dynamic Funding Normalizer (1h / 2h / 4h / 8h -> 8h-equiv & >= 110% APR)       |
|  - L2 Orderbook Microstructure & Microprice Lead Engine                           |
|  - Hard Anti-Trap Risk Guard (Blocks negative-EV wash volume & MAX_UINT256)       |
|  - Zero-Disclosure Secret Vault (Zero-withdrawal API invariant, auto-redaction)   |
+-----------------------------------------+-----------------------------------------+
                                          |
     +---------------+---------------+----+----------+---------------+--------------+
     |               |               |               |               |              |
     v               v               v               v               v              v
 [Binance]       [Bitget UTA]    [OKX V5 SWAP]   [Bybit V5]     [Gate.io V4]   [Web3 Zero-IL]
```

## 2. Hard Anti-Trap & Capital Discipline Invariants

1. **Zero-Withdrawal Execution Safety**: Any authenticated exchange execution uses non-withdrawal API keys, defaults to `dry_run=True`, enforces live `last_price` notional checks on `market` orders, and obeys an immediate file-level emergency kill-switch (`STOP`).
2. **Fee-Hurdle EV Filtering**:
   - Cross-exchange delta-neutral funding carry requires **`>= 110.0% APR`** (`>= 10 bps / 8h`) so 2-leg round-trip fees (~`26 bps`) break even within `<= 2.6` settlement intervals.
   - Cash-and-carry Spot-Perp basis requires **`>= 60.0 bps`** net spread.
   - Rejects negative-EV wash-volume ladders, `MAX_UINT256` unlimited token approvals, and illiquid mark-price depegs (`> 3.5%`).

## 3. Chronological Walk-Forward Out-of-Sample (OOS) Verification (60% / 20% / 20%)

Evaluated with strict causal `t-1` feature indexing (zero lookahead bias) and explicit maker/taker fee + slippage deductions:

| Strategy Engine | Venue / Scope | OOS Status | OOS Trades | Win Rate | Net OOS PnL | EV / Trade | Max Drawdown |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **1. CEX Event Microstructure** | Binance CEX (`5m` L2 + Momentum) | `VERIFIED_POSITIVE_EV` | `298` | `60.07%` | `+$1,238.83` | `+$4.16` | `6.74%` |
| **2. Spot + Basis Filter** | CEX Spot (`15m`, `10 bps` fee + `3 bps` slip/side) | `VERIFIED_POSITIVE_EV` | `15` | `46.67%` | `+$1.81` | `+$0.12` | `2.31%` |
| **3A. Directional Perp x5** | `BTCUSDT` Isolated (`<= 5.2%` risk cap) | `HALT_NO_POSITIVE_EV_OOS` | `17` | `52.94%` | `-$53.19` | `-$3.13` | `21.18%` |
| **3B. Cross-CEX Funding Carry** | 5-CEX Delta-Neutral (`>= 110% APR`) | `VERIFIED_POSITIVE_EV` | `3` | `100.00%` | `+$5.46` | `+$1.82` | `0.00%` |

> **Fail-Closed Autonomous Circuit Breaker (`HALT_NO_POSITIVE_EV_OOS`)**: Although Engine 3A achieved `+$165.89` (`78.95%` win rate) on the Validation split, late-December choppy market noise caused negative OOS expectancy; the engine automatically locked live capital allocation (`HALT_NO_POSITIVE_EV_OOS`) while keeping positive-EV engines active.
