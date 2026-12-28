# Bitget Agent Hub & AI × Crypto Hackathon Submission Dossier

- **Project Name**: Quant AI · 5-Exchange Microstructure Radar & Bitget V3 UTA Agentic Guard
- **Builder / Bitget Account**: Lucas Nguyen (`@Lucas-FManager` / X: `@LucasNguyen188` / Bitget UID: `5074309468`)
- **Open-Source Repository**: https://github.com/Lucas-FManager/quant-ai-5exchange-radar
- **Target Tracks**:
  1. **Agentic Trading** (*Cross-asset execution Agent* — V3 UTA Crypto + 24/7 Tokenized U.S. Stocks `rNVDA` / `NVDAUSDT` + Automated Trailing Profit Guard)
  2. **Alpha Factory** (*rToken factor & dynamic-interval normalized cross-CEX funding arbitrage*)

---

## 1. What We Built & Verified Live on Bitget V3 UTA

1. **Native Bitget V3 Unified Trading Account MCP Server (`bitget_uta_mcp_server.py`)**:
   - Standard JSON-RPC 2.0 `stdio` MCP Server written in zero-dependency Python 3 stdlib.
   - Exposes 5 composable tools (`get_bitget_uta_market_and_rstocks`, `get_bitget_uta_account_health`, `get_bitget_uta_positions`, `place_bitget_uta_order`, `flash_close_bitget_uta_position`).
   - Verified live on Bitget V3 UTA (`UID: 5074309468`, `accountMode: unified`, `holdMode: hedge_mode`) across Spot `BTCUSDT`, Tokenized U.S. Stock `RNVDAUSDT`, and TradFi `XAUUSD.s`.
2. **Defense-in-Depth Security Architecture**:
   - Enforces **0% Withdrawal Permission** verification (`withdraw_safe_zero_withdrawal_key: true`), IP whitelisting, `dry_run: true` default on order tools, and hard per-order notional limits (`BITGET_MAX_ORDER_USD`).
3. **Dynamic Funding Interval Arbitrage Engine (`quant_radar_cli.py`)**:
   - Normalizes heterogeneous `1h / 2h / 4h / 8h` perpetual funding intervals across Bitget, Binance, Bybit Global, and Gate.io into exact 8h-equivalent and annualized net carry APR.

## 2. Reproducible Live Verification (Zero API Keys Required)

```bash
# 1. Inspect live 24/7 Tokenized U.S. Stock (rNVDA) L2 orderbook imbalance on Bitget UEX
python3 bitget_uta_mcp_server.py --rstock-demo RNVDAUSDT --category SPOT

# 2. Scan normalized multi-exchange perpetual funding spreads
python3 quant_radar_cli.py --limit 5
```
