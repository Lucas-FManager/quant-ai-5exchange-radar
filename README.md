# Quant AI · 5-Exchange Microstructure & Funding Arbitrage Radar

Real-time multi-exchange quantitative market scanner, **dynamic-interval normalized funding rate arbitrage CLI**, and **read-only composable MCP agent toolkit** designed for AI trading & research workflows across CEX, DeFi, and Solana ecosystems.

*Bộ công cụ định lượng thời gian thực không phụ thuộc thư viện ngoài (zero-dependency Python 3 stdlib), chuẩn hóa chính xác chu kỳ Funding động (1h/2h/4h/8h → quy đổi 8h APR) giữa các sàn lớn và đóng gói sẵn MCP Manifest cho hệ sinh thái AI Trading Agents.*

---

## Features / Tính năng nổi bật

- **Zero API Keys / Read-Only Safety**: Uses strictly public REST market telemetry by default (`dry_run=True` & zero-withdrawal invariants) — safe for autonomous research agents and open-source verification.
- **5-Exchange Dynamic Funding Interval Normalization (`>= 110% APR` Hurdle)**: Fetches contract-level funding intervals across **Binance** (`fundingInfo`), **Bybit Global** (`fundingIntervalHour`), **OKX V5** (`USDT-SWAP` top-liquidity interval inference), **Bitget** (`fundInterval`), and **Gate.io** (`funding_interval`) before computing annualized delta-neutral carry APR.
- **`1 Core Engine — Multi-Exchange MCP Adapters` (`mcp_manifest.json` v1.3.0, 8 Tools)**: Composable JSON-RPC 2.0 `stdio` & Streamable HTTP MCP toolkit ready for **Bitget Agent Hub**, **OKX AI Builder TradeKit**, **Coinbase Base AgentKit / x402**, **BNB Chain**, and **Solana / Superteam Earn** autonomous capital agents.
- **Fail-Closed Walk-Forward OOS Quant Verification**: Strict chronological `60% Train / 20% Validation / 20% Out-of-Sample` benchmark with causal `t-1` execution, full fee + slippage modeling, Hard Anti-Trap EV gates, and automatic `HALT_NO_POSITIVE_EV_OOS` circuit breaker when market regimes turn choppy.

---

## Quick Start

```bash
git clone https://github.com/Lucas-FManager/quant-ai-5exchange-radar.git
cd quant-ai-5exchange-radar

# Human-readable terminal table (top 5 spreads across 5 exchanges, >= 110% APR hurdle)
python3 quant_radar_cli.py --limit 5 --min-apr 110

# Machine-readable JSON output for AI Agents / pipelines
python3 quant_radar_cli.py --limit 5 --min-vol 5000000 --min-apr 110 --json

# Live 24/7 Tokenized U.S. Stock (rNVDA) L2 Orderbook Imbalance on Bitget UEX (0 API keys needed)
python3 bitget_uta_mcp_server.py --rstock-demo RNVDAUSDT --category SPOT

# Launch standard JSON-RPC 2.0 stdio MCP Server (8 tools) for Claude / Cursor / AI Agent Hubs
python3 bitget_uta_mcp_server.py
```

---

## Architecture

```text
quant-ai-5exchange-radar/
├── bitget_uta_mcp_server.py                        # JSON-RPC 2.0 stdio MCP Server (8 tools, zero-withdrawal safety)
├── quant_radar_cli.py                              # Zero-dependency 5-CEX normalized funding arbitrage CLI (Binance/Bybit/OKX/Bitget/Gate)
├── mcp_manifest.json                               # Composable MCP & Agent Skill tool manifest (8/8 tools synchronized)
├── skills/
│   ├── 5exchange-quant-mcp/SKILL.md                # Multi-Exchange Funding & Anti-Trap Risk Guard Skill
│   ├── okx-tradekit-radar/SKILL.md                 # OKX V5 USDT-SWAP & AI Builder TradeKit Skill
│   └── bitget-uta-agent/SKILL.md                   # Bitget V3 UTA & Tokenized U.S. Stocks (rNVDA) Skill
├── QUANT_MCP_ARCHITECTURE_AND_OOS_BENCHMARK.md     # 1-Core Multi-Adapter MCP design & 60/20/20 Walk-Forward OOS verification
├── BITGET_AGENT_HUB_SUBMISSION.md                  # Bitget AI × Crypto Builder / Agent Hub technical dossier
├── LICENSE                                         # MIT License
└── README.md                                       # Bilingual documentation
```

---

## Official Channels

- **X / Twitter**: [https://x.com/LucasNguyen188](https://x.com/LucasNguyen188)
- **Binance Square (Quant AI)**: [https://www.binance.com/vi/square/profile/square-creator-613815847](https://www.binance.com/vi/square/profile/square-creator-613815847)
- **GitHub**: [https://github.com/Lucas-FManager](https://github.com/Lucas-FManager)
