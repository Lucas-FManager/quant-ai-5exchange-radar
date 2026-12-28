---
name: 5exchange-quant-mcp
description: Composable 5-Exchange Quant AI MCP Skill covering Binance, Bybit Global, OKX, Bitget, and Gate.io with normalized dynamic funding carry (>= 110% APR hurdle), zero-withdrawal MCP safety guards, and DeFiLlama zero-IL yield scanning.
---

# 5-Exchange Quant AI MCP Skill (`1 Core Engine — Multi-Exchange MCP Adapters`)

## Tổng quan (Tiếng Việt & English Reference)
Kỹ năng (Skill) chuẩn hóa cho hệ sinh thái MCP đa sàn gồm **Binance**, **Bybit Global**, **OKX**, **Bitget**, và **Gate.io**:
- Chuẩn hóa động chu kỳ Funding (`1h / 2h / 4h / 8h` -> tương đương `8h` & `APR`) với ngưỡng sàn **`>= 110.0% APR`** để vượt phí Taker 2 chiều (~`26 bps`) trong `<= 2.5` kỳ funding.
- Tuân thủ bất biến bảo mật: API không quyền rút tiền (`withdraw_safe`), `dry_run=True` mặc định, khóa cứng giới hạn `BITGET_MAX_ORDER_USD`, và định giá trực tiếp `last_price` cho lệnh `market` (từ chối thực thi nếu giá không hợp lệ).
- Loại bỏ hoàn toàn bẫy cày volume âm EV, cấp quyền vô hạn `MAX_UINT256` và Polymarket/on-chain prediction.

## Quick Commands (Standalone)
```bash
# 1. Quét chênh lệch Funding chuẩn hóa 5 sàn (mặc định >= 110% APR)
python3 quant_radar_cli.py --min-apr 110 --limit 10 --json

# 2. Chạy MCP stdio server đầy đủ 8 tools
python3 bitget_uta_mcp_server.py
```

## Core MCP Client Setup (`stdio` & Streamable HTTP)
```json
{
  "mcpServers": {
    "quant-ai-5exchange": {
      "command": "python3",
      "args": ["/path/to/quant-ai-5exchange-radar/bitget_uta_mcp_server.py"],
      "env": {
        "BITGET_MAX_ORDER_USD": "100.0"
      }
    }
  }
}
```
