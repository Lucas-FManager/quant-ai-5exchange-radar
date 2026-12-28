---
name: bitget-uta-agent
description: Composable AI Trading Skill & MCP Server for Bitget V3 Unified Trading Account (UTA), covering 24/7 Tokenized U.S. Stocks (rNVDA, TSLAUSDT, NVDAUSDT), Crypto Perps L2 orderbook imbalance, zero-withdrawal safety verification, and automated Trailing Profit Guard.
---

# Bitget V3 Unified Trading Account (UTA) & Tokenized U.S. Stocks Skill

## Overview
Provides an institutional-grade, zero-dependency Python 3 MCP Server (`bitget_uta_mcp_server.py`) and cross-CEX funding arbitrage scanner (`quant_radar_cli.py`) built natively for **Bitget Agent Hub**.

## Key Capabilities
1. **24/7 Tokenized U.S. Stock & Crypto Microstructure (`get_bitget_uta_market_and_rstocks`)**:
   - Reads real-time top-10 bid/ask orderbook imbalance (`l2_imbalance_pct`) on Spot rTokens (`RNVDAUSDT`) and USDT-M Stock/Crypto Perpetuals (`NVDAUSDT`, `TSLAUSDT`, `BTCUSDT`) with zero API keys required.
2. **Strict Fund Isolation & Zero-Withdrawal Verification (`get_bitget_uta_account_health`)**:
   - Verifies that the active Bitget V3 UTA API key has **0% withdrawal privilege** before enabling live execution.
3. **24/7 Position Trailing Profit Guard (`get_bitget_uta_positions` + `flash_close_bitget_uta_position`)**:
   - Monitors active UTA positions (including promotional Position Boost Voucher positions) and triggers instant market flash-close via `/api/v3/trade/close-positions` when peak profit ratchets or L2 orderflow reverses.

## MCP Client Configuration (`mcp_config.json`)
```json
{
  "mcpServers": {
    "bitget-uta-quant-ai": {
      "command": "python3",
      "args": ["/path/to/quant-ai-5exchange-radar/bitget_uta_mcp_server.py"],
      "env": {
        "BITGET_API_KEY": "<YOUR_UTA_READ_WRITE_NO_WITHDRAW_KEY>",
        "BITGET_API_SECRET": "<YOUR_UTA_SECRET>",
        "BITGET_PASSPHRASE": "<YOUR_PASSPHRASE>",
        "BITGET_MAX_ORDER_USD": "100.0"
      }
    }
  }
}
```
