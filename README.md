# Quant AI · 5-Exchange × Solana Perp DEX Live 30s Edge Stream, Zero-Disclosure Privacy, x402 MCP & Fee-Routing SDK (v1.7.0)

Real-time multi-exchange quantitative market scanner, **live 30-second zero-inbound Cloudflare Edge telemetry streamer**, **5-CEX × Solana Perpetual DEX (Drift & Jupiter `$610.8M` JLP) normalized funding carry engine**, **Solana Devnet SPL Memo v2 & BNB Smart Chain Testnet (`ChainID 97`) Solc 0.8.24 Zama fhEVM + Nym Mixnet cryptographic proof pipelines**, and **Coinbase Base `x402` / static HTTPS `ERC-8004` / `ERC-8021` (`bc_eethn25a`) composable MCP agent toolkit** built purely on zero-dependency Python 3.9+ `stdlib`.

*Bộ công cụ định lượng đa sàn & AI Agent MCP không phụ thuộc thư viện ngoài (`0` pip dependencies, `100%` Python 3.9+ stdlib), phát luồng dữ liệu trực tiếp mỗi `30s` qua Cloudflare Edge Gateway (`0` kết nối chiều vào VPS), quét trực tiếp `3,748` hợp đồng Perp 5 sàn CEX đối chiếu Jupiter Perps (`$610.8M` JLP) & Drift trên Solana, neo bằng chứng mật mã trên Solana Devnet & BSC Testnet (`ChainID 97` — bytecode `Solc 0.8.24` Zama fhEVM + Nym Mixnet), tích hợp thanh toán vi mô Base `x402` USDC + `ERC-8021` (`bc_eethn25a`) + thẻ tĩnh HTTPS `/.well-known/agent-card.json` và kiểm chứng Walk-Forward OOS trên `33,025` bản ghi Funding Rate lịch sử thật.*

- **Live 30s Edge Interactive Web Showcase (`v1.7.0`)**: [https://lucas-fmanager.github.io/quant-ai-5exchange-radar/](https://lucas-fmanager.github.io/quant-ai-5exchange-radar/)
- **Live Cloudflare Edge Telemetry API (`30s` CORS JSON)**: [https://quant-ai-edge-gateway.pkiphone-anhluong.workers.dev/v1/public/preview](https://quant-ai-edge-gateway.pkiphone-anhluong.workers.dev/v1/public/preview) · [`/mcp/health`](https://quant-ai-edge-gateway.pkiphone-anhluong.workers.dev/mcp/health)
- **Standalone AegisQuant-BNB 3-Layer FHE/Nym Simulator (`v1.1.0`)**: [https://lucas-fmanager.github.io/aegisquant-bnb/](https://lucas-fmanager.github.io/aegisquant-bnb/)
- **Static HTTPS ERC-8004 Agent Card (`24/7`)**: [https://lucas-fmanager.github.io/quant-ai-5exchange-radar/.well-known/agent-card.json](https://lucas-fmanager.github.io/quant-ai-5exchange-radar/.well-known/agent-card.json)
- **Repository**: [https://github.com/Lucas-FManager/quant-ai-5exchange-radar](https://github.com/Lucas-FManager/quant-ai-5exchange-radar)

---

## What's New in v1.7.0

- **Live 30-Second Cloudflare Edge Telemetry Streaming (`docs/index.html`)**: Streams real-time 5-CEX funding spreads, CEX×Solana carry routes, staleness health (`<180s` SLA), and SHA-256 Merkle root integrity directly from `quant-ai-edge-gateway.pkiphone-anhluong.workers.dev` (`vps_inbound_hits = 0`, `Access-Control-Allow-Origin: *`) every `30s` with graceful offline fallback to local snapshot JSON.
- **Multi-Chain Cryptographic & On-Chain Verification Matrix (`v1.7.0`)**:
  1. **Finalized On-Chain Solana Devnet SPL Memo v2 Attestations (`docs/solana_devnet_attestation_receipt.json`)**: Live finalized `MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr` transactions on Solana Devnet anchoring canonical 33,025-record Walk-Forward OOS Merkle root `929ae8bdeb53d79be4cd03d61fc04faeae6d2ef20b2955d836859c80b259abf0` ([Solscan Tx #1 `Slot #539186198`](https://solscan.io/tx/4dSAGzmCDkVNrBgqqFQBd6ZXM4opT3nAxWkLxtjKxmrBQrRNmRpXfYsRkr56Y7QnjYNUT1yAHWd2E1imW7LcYHkX?cluster=devnet)) and `3,748` CEX Perps × `$610.8M` Jupiter JLP carry + `ERC-8021` `bc_eethn25a` ([Solscan Tx #2 `Slot #539186213`](https://solscan.io/tx/3xbEPRiV5hmuG4wtzNxh91m73qGz1YKEnjrqkvM2AjDqs7H2UUkKDgBuzYbrQjY3oWXbnBRBQHKGVkxXcPjXfdkq?cluster=devnet)).
  2. **Deployed & 3/3 Sourcify Exact-Match Verified BNB Smart Chain Testnet (`ChainID 97`) `Solc 0.8.24` Contracts (`docs/bsc_testnet_deployment_receipt.json` & `docs/adversarial_sidechannel_scorecard.json`)**:
     - `ZeroDisclosureOOSVerifier.sol` (`CREATE2` Owner=`0xD3Cd...58bE`): [`0xa8C77D001BA7529cA8417811D114ec710A01C3d0`](https://testnet.bscscan.com/address/0xa8C77D001BA7529cA8417811D114ec710A01C3d0) ([Sourcify `#64648469`](https://repo.sourcify.dev/97/0xa8C77D001BA7529cA8417811D114ec710A01C3d0)) & Live Attested Instance [`0x2aB69bFd56fd2E80bECd1cC96bCBf50f1700eb2D`](https://testnet.bscscan.com/address/0x2aB69bFd56fd2E80bECd1cC96bCBf50f1700eb2D) ([Batch Tx `0xaebb3443...` — 6 Logs](https://testnet.bscscan.com/tx/0xaebb3443c882397444d71c2fb9482beba8824d5d9c23d9fdc2af938998951a86) · [Sourcify `#64648463`](https://repo.sourcify.dev/97/0x2aB69bFd56fd2E80bECd1cC96bCBf50f1700eb2D)).
     - `AegisConfidentialVault.sol` (Zama fhEVM `TFHE.select` Vault): [`0xd2F2B775a9DAdDa0a2B9FbFC7383C3Da830FacBE`](https://testnet.bscscan.com/address/0xd2F2B775a9DAdDa0a2B9FbFC7383C3Da830FacBE) ([Intent Tx `0xc8f1f6ec...`](https://testnet.bscscan.com/tx/0xc8f1f6ec409c7b778108d3fc7161fb4ff946dfc8b29bb4e4eecd334512cdb617) · [Sourcify `#64648476`](https://repo.sourcify.dev/97/0xd2F2B775a9DAdDa0a2B9FbFC7383C3Da830FacBE)) + **9/9 Adversarial Side-Channel Scorecard (`N=40` live Chain 97 probes: `0.00` EVM opcode gas delta, $p=1.000$, `0.00B` `2048B` Sphinx variance)** + [AegisQuant-BNB v1.2.0 Simulator & No-Wallet Judge Mode](https://lucas-fmanager.github.io/aegisquant-bnb/).
  3. **Coinbase Base Mainnet (`8453`) `x402` + `ERC-8004` + `ERC-8021` (`bc_eethn25a`)**: Unified canonical Base Builder Code `bc_eethn25a` (`0x62635f656574686e3235610b008021...8021`) across static HTTPS `/.well-known/agent-card.json` and web UI.

## Previous Milestones (v1.6.0)

- **4-Rail Zero-Custody Developer Fee-Routing SDK (`developer_fee_router.py`)**: Permissionless & opt-in monetization helpers built with 100% Python stdlib (`0` private keys, `read_only=True`):
  1. **Solana Jupiter Swap API v2 (`platformFeeBps`)** clamped `[0, 100]` bps with fail-closed EV margin gating (`expected_alpha_bps > platform_fee_bps + slippage_bps`).
  2. **LI.FI Cross-Chain Aggregator (`integrator` + `fee`)** clamped `[0.0, 0.01]` across EVM & Solana routes.
  3. **Coinbase Base `ERC-8021` Schema `0x00` Builder Code** calldata suffix encoder (`0x8021...8021`).
  4. **Opt-in Multi-CEX API Broker / Agent TradeKit Headers** (`X-CHANNEL-API-CODE` Bitget, 1–16 char `tag` OKX V5, `Referer` Bybit, `X-MBX-API-BROKER-ID` Binance Link).
- **3 New Read-Only x402-Enabled MCP Tools (`29` total tools)**: `core_build_jupiter_monetized_swap`, `core_build_lifi_monetized_bridge`, and `core_get_developer_fee_manifest` (`0.005 USDC` per call via x402).

## Previous Milestones (v1.5.0)

1. **Solc 0.8.24 Bytecode & Live BSC Testnet (`ChainID 97`) On-Chain Simulation (`privacy_zama_nym_verifier.py --verify-bsc-rpc`)**:
   - Compiled `ZeroDisclosureOOSVerifier.sol` with **`Solc 0.8.24`** (`evm_version=paris, optimizer_runs=200`, `0` warnings) producing **`5,757 bytes` Deployed Runtime Bytecode** and **`6,103 bytes` Creation Bytecode** (`CREATE`: `0xB5fD47D103ca6AFa77B32867dBc52342F62200fe`, `CREATE2`: `0xa8C77D001BA7529cA8417811D114ec710A01C3d0`).
   - Verified directly against **Live BSC Testnet JSON-RPC (`ChainID 97`)** via `eth_call` `stateOverride` over 2048B-aligned Sphinx frames: `9/9` on-chain assertions pass (`targetChainId() == 97`, `withdrawalPermissionsEnabled() == false`, `cexOnlyPredictionEnforced() == true`, canonical JSON SHA-256 Merkle root `0x929ae8bdeb53d79be4cd03d61fc04faeae6d2ef20b2955d836859c80b259abf0` reconstructed bit-for-bit on EVM) and adversarial `POLYMARKET` / 1-bit Merkle tampers revert cleanly.
2. **Live `3,748` CEX Perps × `$610.8M` Jupiter JLP & Drift Gateway + `Breakeven <= 24h` Shield (`solana_perp_radar.py` & `docs/index.html`)**:
   - Connects directly to live `perps-api.jup.ag/v1/jlp-info` (`$610.82M` AUM, micro-USD OI & one-way borrow utilization curve) and Drift/Velocity gateway (`reduceOnly` stale-price guard) across `3,748` live contracts on Binance, BybitGlobal, OKX, Bitget, and Gate.
   - Upgraded Interactive Web Showcase (`docs/index.html`) with the **Multi-Protocol Verification Matrix**, **Liquidity (`>= $1M/$5M/$25M`)**, and **Fast Fee-Recovery (`Breakeven <= 24h`)** filters.
3. **Static HTTPS `ERC-8004` Discovery & Live Base (`8453` / `84532`) EIP-3009 USDC Verification (`x402_agentkit_demo.py --verify-base-rpc`)**:
   - Serves static `/.well-known/agent-card.json` (23 read-only priced MCP tools, `ERC-8021 Schema 0` suffix `0x7175616e745f61695f6d63700c008021...8021`) directly over GitHub Pages HTTPS via `docs/.nojekyll`.
   - Verifies Circle USDC EIP-3009 `name()`, `version()`, `DOMAIN_SEPARATOR()`, and `authorizationState()` live on **Base Mainnet (`8453`)** and **Base Sepolia (`84532`)** using pure-Python Ethereum Keccak-256 (`0x01` padding).
4. **100% Real Multi-Exchange Funding History (`33,025` Records) & Spot `26 bps` Volatility Hurdle OOS (`0.000000` Lookahead)**:
   - **`prediction_cex` (Binance CEX-Only `:18765`)**: `VERIFIED_POSITIVE_EV` (`+$700.12` net OOS, `+$5.2640` EV/trade, `63.91%` WR, `1.9259` PF, `5.74%` MaxDD).
   - **`futures_engine_a` (`BTCUSDT` Perp `ISOLATED x5`)**: `VERIFIED_POSITIVE_EV` (`+$21.94` net OOS, `71.43%` WR, `1.6940` PF, `3.28%` MaxDD).
   - **`futures_engine_b` (`real_multi_exchange_funding_history` — `33,025` settled records / `200 × 8h` UTC)**: `VERIFIED_POSITIVE_EV` (`+$2.80` net OOS after `26 bps` 4-leg fees, `5.2206` PF, `0.13%` MaxDD; combined Futures Dual `+$24.74` net OOS).
   - **`spot` (Microstructure + `>= 60 bps` Basis + `26 bps` Expected Volatility Hurdle)**: Cut OOS friction loss by **83.5%** (`-$7.35 -> -$1.21`, PF `0.9503`, MaxDD cut **42.6%** to `1.32%`) while honestly keeping Fail-Closed **`HALT_NO_POSITIVE_EV_OOS`**.

---

## Quick Start (100% Python 3.9+ Stdlib · Zero `pip install` Required)

```bash
git clone https://github.com/Lucas-FManager/quant-ai-5exchange-radar.git
cd quant-ai-5exchange-radar

# 1. 5-CEX dynamic funding arbitrage radar (Binance, BybitGlobal, OKX, Bitget, Gate >= 110% APR)
python3 quant_radar_cli.py --limit 5 --min-apr 110

# 2. Live 5-CEX (3,748 perps) vs Solana Perp DEX (Drift & Jupiter $610.8M JLP) Net Carry Radar
python3 solana_perp_radar.py --limit 6 --min-apr 110

# 3. Zero-Disclosure OOS + Zama FHE + Nym Mixnet + Solc 0.8.24 Verifier (Offline <0.5s & Live BSC Testnet 97)
python3 privacy_zama_nym_verifier.py --self-test
python3 privacy_zama_nym_verifier.py --verify-bsc-rpc

# 4. Coinbase Base x402 + ERC-8004 + ERC-8021 Demo (Offline ~20ms & Live Base 8453/84532 RPC)
python3 x402_agentkit_demo.py
python3 x402_agentkit_demo.py --verify-base-rpc

# 5. Live 24/7 Tokenized U.S. Stock (rNVDA) L2 Imbalance & Standalone MCP Server (8/8 tools parity)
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
├── solana_perp_radar.py                            # v1.5.0 Live 5-CEX vs Solana Perp DEX (Drift & Jupiter $610.8M JLP) Net Carry CLI
├── privacy_zama_nym_verifier.py                    # Solc 0.8.24 Zama FHE + Nym Mixnet + Live BSC Testnet ChainID 97 verifier
├── x402_agentkit_demo.py                           # Coinbase Base x402 v1 + ERC-8004 + ERC-8021 + Live Base RPC EIP-3009 verifier
├── zk_oos_commitment_proof.json                    # Zero-Disclosure SHA-256 Merkle commitment tree (root: 929ae8bdeb53d79b...)
├── contracts/
│   ├── IZamaFHEVerifier.sol                        # Zama fhEVM BSC Testnet (ChainID 97) interface & 9 host contract bindings
│   └── ZeroDisclosureOOSVerifier.sol               # Solc 0.8.24 canonical JSON SHA-256 Merkle & FHE Fail-Closed verifier (^0.8.20)
├── docs/
│   ├── .nojekyll                                   # Enables static HTTPS serving of /.well-known/agent-card.json on GitHub Pages
│   ├── .well-known/agent-card.json                 # Static HTTPS ERC-8004 / A2A Trustless Agent discovery card (v1.7.0)
│   ├── index.html                                  # Live v1.7.0 30s Cloudflare Edge Stream, Multi-Chain Proof Matrix & Carry Simulator
│   ├── solana_devnet_attestation_receipt.json      # Solana Devnet SPL Memo v2 OOS Merkle & JLP/ERC-8021 proof receipt
│   ├── bsc_testnet_deployment_receipt.json         # BSC Testnet (ChainID 97) Solc 0.8.24 verifier & vault proof receipt
│   ├── cex_solana_live_snapshot.json               # Live 3,748-contract 5-CEX × Drift/Jupiter ($610.8M JLP) telemetry snapshot
│   ├── quant_ai_demo_pitch.mp4                     # 91-second 720p narrated & subtitled architecture pitch
│   └── quant_ai_demo_pitch.srt                     # English subtitles track
├── skills/
│   ├── 5exchange-quant-mcp/SKILL.md                # Multi-Exchange Funding & Anti-Trap Risk Guard Skill
│   ├── okx-tradekit-radar/SKILL.md                 # OKX V5 USDT-SWAP & AI Builder TradeKit Skill
│   └── bitget-uta-agent/SKILL.md                   # Bitget V3 UTA & Tokenized U.S. Stocks (rNVDA) Skill
├── QUANT_MCP_ARCHITECTURE_AND_OOS_BENCHMARK.md     # v1.5.0 Multi-Adapter MCP, Zama/Nym BSC-97, Base x402, Solana & Real OOS benchmark
├── BITGET_AGENT_HUB_SUBMISSION.md                  # Bitget AI × Crypto Builder / Agent Hub technical dossier
├── LICENSE                                         # MIT License
└── README.md                                       # Project overview & quick start
```

---

## Official Channels & Isolated Public Addresses

- **Interactive Web App**: [https://lucas-fmanager.github.io/quant-ai-5exchange-radar/](https://lucas-fmanager.github.io/quant-ai-5exchange-radar/)
- **ERC-8004 Agent Card**: [https://lucas-fmanager.github.io/quant-ai-5exchange-radar/.well-known/agent-card.json](https://lucas-fmanager.github.io/quant-ai-5exchange-radar/.well-known/agent-card.json)
- **X / Twitter**: [https://x.com/LucasNguyen188](https://x.com/LucasNguyen188)
- **Binance Square (Quant AI)**: [https://www.binance.com/vi/square/profile/square-creator-613815847](https://www.binance.com/vi/square/profile/square-creator-613815847)
- **GitHub**: [https://github.com/Lucas-FManager](https://github.com/Lucas-FManager)
- **Isolated EVM Public Address (BSC Testnet ChainID 97 & Base `x402`)**: `0xD3Cd6EEEf8E829AF4683DF258593e8900c5758bE`
- **Isolated Solana Public Address (Superteam / DoraHacks)**: `AQ5RKHgNyzpet64NZwCkywQ7Ai4EteYHF8PnWdr9Mdv9`
