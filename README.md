# Quant AI · 5-Exchange × Solana Perp DEX Microstructure, Zero-Disclosure Privacy & x402 MCP Agent (v1.4.0)

Real-time multi-exchange quantitative market scanner, **5-CEX × Solana Perpetual DEX (Drift & Jupiter) normalized funding carry engine**, **Zama FHE + Nym Mixnet Zero-Disclosure OOS Verifier on BNB Smart Chain Testnet**, and **Coinbase Base x402 / ERC-8004 / ERC-8021 composable MCP agent toolkit** built purely on zero-dependency Python 3.9+ `stdlib`.

*Bộ công cụ định lượng đa sàn & AI Agent MCP không phụ thuộc thư viện ngoài (`0` pip dependencies, `100%` Python 3.9+ stdlib), hợp nhất 5 sàn CEX lớn với 2 sàn Perp DEX hệ Solana (Drift, Jupiter), bảo mật trọng số Alpha bằng Zama fhEVM + ẩn danh mạng Nym Mixnet trên BSC Testnet (`ChainID 97`), tích hợp thanh toán vi mô Base `x402` USDC và kiểm chứng Walk-Forward OOS nhân quả tuyệt đối.*

- **Live Interactive Web Showcase & Carry Simulator**: [https://lucas-fmanager.github.io/quant-ai-5exchange-radar/](https://lucas-fmanager.github.io/quant-ai-5exchange-radar/)
- **Repository**: [https://github.com/Lucas-FManager/quant-ai-5exchange-radar](https://github.com/Lucas-FManager/quant-ai-5exchange-radar)

---

## What's New in v1.4.0

1. **Zama fhEVM + Nym Mixnet + Solidity BSC Testnet Verifier (`privacy_zama_nym_verifier.py` & `contracts/`)**:
   - Branchless homomorphic threshold evaluation (`TFHE.gt`, `TFHE.le`, `TFHE.and`, `TFHE.not`, `TFHE.select`) over LWE `euint64`/`ebool` ciphertexts (`BIAS_OFFSET = 10^12` micro-USDT), 256-bit Safe Prime Pedersen homomorphic commitments, and Schnorr-Sigma Non-Interactive ZKPoK `inputProof`s bound to all 9 Zama fhEVM host contracts on **BNB Smart Chain Testnet (`ChainID 97`)**.
   - Binary RFC-1928 **`SOCKS5h` (`socks5h://127.0.0.1:1080`, `ATYP=0x03`)** transport eliminating 100% local DNS & IP metadata leaks, **2048-byte Sphinx packet padding**, and Poisson timing jitter.
   - Solidity `^0.8.20` contracts (`ZeroDisclosureOOSVerifier.sol` & `IZamaFHEVerifier.sol`) performing on-chain canonical JSON SHA-256 Merkle verification (`2058f4cf3f7746f29101df3ba5889ae94b5577c66460fbd0a2310f8ac7e5451c`) with strict Zero-Custody, Zero-Withdrawal (`withdrawalPermissionsEnabled() == false`), and CEX-Only Prediction (`BINANCE_CEX :18765`, blocking `POLYMARKET` & on-chain prediction markets).
2. **5-CEX × Solana Perp DEX Bridge & Interactive Web Showcase (`solana_perp_radar.py` & `docs/index.html`)**:
   - Bridges **Binance, BybitGlobal, OKX V5, Bitget, and Gate.io** (`1h/2h/4h/8h` dynamic funding) with **Drift Protocol** (`1h` signed CLOB/DLOB funding) and **Jupiter Perpetuals** (`1h` one-way JLP `hourlyFundingDbps` borrow rate).
   - Deducts 4-leg CEX+DEX execution fees (`26–28 bps`) and Solana priority gas (`$0.016`) to compute exact Net Delta-Neutral Carry APR (`>= 110.0%` hurdle) and fee breakeven hours.
3. **Coinbase Base `x402` v1 + `ERC-8004` + `ERC-8021` Agentic Commerce (`x402_agentkit_demo.py`)**:
   - Gasless EIP-3009 `transferWithAuthorization` USDC micropayments (`0.005 – 0.010 USDC/call`) on **Base Mainnet (`eip155:8453`)** and **Base Sepolia (`eip155:84532`)** with 9-layer cryptographic verification and bounded LRU nonce anti-replay protection.
   - Publishes `/.well-known/agent-card.json` (**ERC-8004 Trustless Agents**) and stamps every settlement receipt with **ERC-8021 Schema 0 Base Builder Code** calldata suffix (`quant_ai_mcp`).
4. **Regime + Student-$t_3$ BVC VPIN + Causal Meta-Labeling Walk-Forward OOS (60/20/20, `0.000000` Lookahead)**:
   - Combines Dreiss Choppiness Index (`CHOP`), Kaufman Efficiency Ratio (`KER`), Student-$t_3$ Bulk-Volume VPIN, and `TRAIN_60PCT_ONLY` Purged Secondary Meta-Labeling:
     - **CEX Event Microstructure (`prediction_cex`, Binance CEX-Only `:18765`)**: `VERIFIED_POSITIVE_EV` (`+$700.12` net OOS, `+$5.2640` EV/trade, `63.91%` WR, `1.9259` PF, `5.74%` MaxDD).
     - **Directional Perp 5x Isolated (`futures_engine_a`)**: Flipped late-Dec chop into `VERIFIED_POSITIVE_EV` (`+$21.94` net OOS, `71.43%` WR, `1.6940` PF, MaxDD cut by `84.5%` to `3.28%`).
     - **Cross-CEX Funding Carry (`futures_engine_b`, `>= 110% APR`)**: `VERIFIED_POSITIVE_EV` (`+$5.46` net OOS, `100.00%` WR, `0.00%` MaxDD).
     - **Spot Microstructure + `>= 60 bps` Basis (`spot`)**: `HALT_NO_POSITIVE_EV_OOS` (`-$7.35` after `26 bps` RT fees under flat `< 60 bps` basis, `2.29%` MaxDD — honest Fail-Closed Circuit Breaker).

---

## Quick Start (100% Python 3.9+ Stdlib · Zero `pip install` Required)

```bash
git clone https://github.com/Lucas-FManager/quant-ai-5exchange-radar.git
cd quant-ai-5exchange-radar

# 1. 5-CEX dynamic funding arbitrage radar (Binance, BybitGlobal, OKX, Bitget, Gate >= 110% APR)
python3 quant_radar_cli.py --limit 5 --min-apr 110

# 2. 5-CEX vs Solana Perp DEX (Drift & Jupiter JLP) Net Delta-Neutral Carry Radar
python3 solana_perp_radar.py --limit 6 --min-apr 110

# 3. 1-Command Zero-Disclosure OOS + Zama FHE + Nym Mixnet + BSC Testnet Solidity Verifier (< 0.5s)
python3 privacy_zama_nym_verifier.py --self-test

# 4. 5-Step Coinbase Base x402 + ERC-8004 + ERC-8021 End-to-End Micropayment Demo (< 0.1s)
python3 x402_agentkit_demo.py

# 5. Live 24/7 Tokenized U.S. Stock (rNVDA) L2 Orderbook Imbalance & Standalone MCP Server (8/8 tools parity)
python3 bitget_uta_mcp_server.py --rstock-demo RNVDAUSDT --category SPOT
python3 bitget_uta_mcp_server.py
```

---

## Repository Structure

```text
quant-ai-5exchange-radar/
├── bitget_uta_mcp_server.py                        # Standalone JSON-RPC 2.0 stdio MCP Server (8/8 tools parity with mcp_manifest.json)
├── mcp_manifest.json                               # Composable MCP & Agent Skill tool manifest (8 tools synchronized 100%)
├── quant_radar_cli.py                              # Zero-dependency 5-CEX dynamic funding arbitrage CLI (Binance/Bybit/OKX/Bitget/Gate)
├── solana_perp_radar.py                            # 5-CEX vs Solana Perp DEX (Drift 1h CLOB & Jupiter 1h JLP) Net Carry CLI
├── privacy_zama_nym_verifier.py                    # Standalone 5-layer Zama FHE + Nym Mixnet + BSC Testnet Solidity verifier
├── x402_agentkit_demo.py                           # Standalone Coinbase Base x402 v1 + ERC-8004 + ERC-8021 micropayment demo
├── zk_oos_commitment_proof.json                    # Zero-Disclosure SHA-256 Merkle commitment tree over 4 Walk-Forward OOS engines
├── contracts/
│   ├── IZamaFHEVerifier.sol                        # Zama fhEVM BSC Testnet (ChainID 97) interface & host bindings
│   └── ZeroDisclosureOOSVerifier.sol               # On-chain canonical JSON SHA-256 Merkle & FHE Fail-Closed verifier (^0.8.20)
├── docs/
│   ├── index.html                                  # Live GitHub Pages Interactive 5-CEX × Solana Simulator, 91s Pitch & Merkle Verifier
│   ├── cex_solana_live_snapshot.json               # Live/calibrated 5-CEX × Drift/Jupiter telemetry snapshot
│   ├── quant_ai_demo_pitch.mp4                     # 91-second 720p narrated & subtitled architecture pitch
│   └── quant_ai_demo_pitch.srt                     # English subtitles track
├── skills/
│   ├── 5exchange-quant-mcp/SKILL.md                # Multi-Exchange Funding & Anti-Trap Risk Guard Skill
│   ├── okx-tradekit-radar/SKILL.md                 # OKX V5 USDT-SWAP & AI Builder TradeKit Skill
│   └── bitget-uta-agent/SKILL.md                   # Bitget V3 UTA & Tokenized U.S. Stocks (rNVDA) Skill
├── QUANT_MCP_ARCHITECTURE_AND_OOS_BENCHMARK.md     # v1.4.0 Multi-Adapter MCP, Zama/Nym, x402, Solana & OOS benchmark dossier
├── BITGET_AGENT_HUB_SUBMISSION.md                  # Bitget AI × Crypto Builder / Agent Hub technical dossier
├── LICENSE                                         # MIT License
└── README.md                                       # Project overview & quick start
```

---

## Official Channels & Isolated Public Addresses

- **Interactive Web App**: [https://lucas-fmanager.github.io/quant-ai-5exchange-radar/](https://lucas-fmanager.github.io/quant-ai-5exchange-radar/)
- **X / Twitter**: [https://x.com/LucasNguyen188](https://x.com/LucasNguyen188)
- **Binance Square (Quant AI)**: [https://www.binance.com/vi/square/profile/square-creator-613815847](https://www.binance.com/vi/square/profile/square-creator-613815847)
- **GitHub**: [https://github.com/Lucas-FManager](https://github.com/Lucas-FManager)
- **Isolated EVM Public Address (BSC Testnet ChainID 97 & Base `x402`)**: `0xD3Cd6EEEf8E829AF4683DF258593e8900c5758bE`
- **Isolated Solana Public Address (Superteam / DoraHacks)**: `AQ5RKHgNyzpet64NZwCkywQ7Ai4EteYHF8PnWdr9Mdv9`
