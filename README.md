# Quant AI · 5-Exchange Microstructure & Funding Arbitrage Radar

Real-time multi-exchange quantitative market scanner, **dynamic-interval normalized funding rate arbitrage CLI**, and **read-only composable MCP agent toolkit** designed for AI trading & research workflows across CEX, DeFi, and Solana ecosystems.

*Bộ công cụ định lượng thời gian thực không phụ thuộc thư viện ngoài (zero-dependency Python 3 stdlib), chuẩn hóa chính xác chu kỳ Funding động (1h/2h/4h/8h → quy đổi 8h APR) giữa các sàn lớn và đóng gói sẵn MCP Manifest cho hệ sinh thái AI Trading Agents.*

---

## Features / Tính năng nổi bật

- **Zero API Keys / Read-Only Safety**: Uses strictly public REST market telemetry — safe for autonomous research agents and open-source verification.
- **Dynamic Funding Interval Normalization**: Fetches contract-level funding intervals directly from Binance (`fundingInfo`), Bybit Global (`fundingIntervalHour`), Bitget (`fundInterval`), and Gate.io (`funding_interval`) before computing annualized delta-neutral carry APR.
- **Composable MCP Manifest (`mcp_manifest.json`)**: Ready for integration into **Bitget Agent Hub Season 2**, **OKX AI Builder TradeKit**, and **Solana / Superteam Earn** AI & quant research workflows.
- **Liquidity & Price-Alignment Guardrails**: Filters out illiquid contracts and extreme mark-price depegs automatically.

---

## Quick Start

```bash
git clone https://github.com/Lucas-FManager/quant-ai-5exchange-radar.git
cd quant-ai-5exchange-radar

# Human-readable terminal table (top 5 spreads)
python3 quant_radar_cli.py --limit 5

# Machine-readable JSON output for AI Agents / pipelines
python3 quant_radar_cli.py --limit 5 --min-vol 5000000 --min-apr 50 --json
```

---

## Architecture

```text
quant-ai-5exchange-radar/
├── quant_radar_cli.py   # Zero-dependency stdlib cross-CEX scanner CLI
├── mcp_manifest.json    # Composable MCP & Agent Skill tool manifest (read-only)
├── LICENSE              # MIT License
└── README.md            # Bilingual documentation
```

---

## Official Channels

- **X / Twitter**: [https://x.com/LucasNguyen188](https://x.com/LucasNguyen188)
- **Binance Square (Quant AI)**: [https://www.binance.com/vi/square/profile/square-creator-613815847](https://www.binance.com/vi/square/profile/square-creator-613815847)
- **GitHub**: [https://github.com/Lucas-FManager](https://github.com/Lucas-FManager)
