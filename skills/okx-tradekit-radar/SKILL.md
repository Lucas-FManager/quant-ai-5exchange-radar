---
name: okx-tradekit-radar
description: Composable OKX V5 USDT-SWAP & AI Builder TradeKit Skill featuring accurate USD notional volume (volCcy24h * last), rate-limit-safe top-12 funding rate inference ((nextFundingTime - fundingTime) / 3600000), and 50% hourly USDT broker rebate readiness.
---

# OKX V5 SWAP & AI Builder TradeKit Radar Skill

## Tổng quan
Skill tích hợp trực tiếp **OKX V5 Public SWAP API** và **OKX AI Builder TradeKit** (hoàn phí hoa hồng tới 50% bằng USDT mỗi giờ):
1. Truy vấn `/api/v5/market/tickers?instType=SWAP` (chuẩn xác khối lượng USD bằng `float(volCcy24h) * float(last)` hoặc dự phòng `ctVal * vol24h * last`).
2. Giới hạn truy vấn `/api/v5/public/funding-rate?instId=<id>` cho **top 12–15 hợp đồng `-USDT-SWAP` thanh khoản cao nhất** nhằm tôn trọng giới hạn `20 req/2s` của OKX.
3. Suy luận chính xác chu kỳ funding động qua `(int(nextFundingTime) - int(fundingTime)) / 3600000.0` (mặc định `8.0` giờ nếu thiếu dữ liệu).

## Usage (Standalone CLI & Full Core HTTP/Stdio)
```bash
# Chạy scanner 5 sàn bao gồm OKX V5
python3 quant_radar_cli.py --json

# Hoặc chạy Core Engine MCP HTTP (cổng 18766) với adapter OKX + Bitget + Binance
PYTHONPATH=src python3 -m quant_mcp.cli --transport http --port 18766 --adapters okx,bitget,binance
```
