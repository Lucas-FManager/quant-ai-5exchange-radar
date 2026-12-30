# Quant AI v1.5.0 · `1 Core Engine — 7 MCP Adapters`, Live Multi-Chain Proofs & Real-Data Walk-Forward OOS Benchmark

## 1. System Architecture (`1 Core Engine — 7 MCP Adapters + BSC-97 FHE/Nym + Base x402/ERC-8004`)

Quant AI `v1.5.0` unifies cross-exchange market microstructure telemetry, live `3,748`-contract 5-CEX × Solana Perp DEX (`$610.8M` Jupiter JLP & Drift) funding normalization, `Solc 0.8.24` Zama FHE + Nym Mixnet on-chain verification on BSC Testnet (`ChainID 97`), and Coinbase Base `x402` / static HTTPS `ERC-8004` micropayments into **one zero-dependency Python 3.9+ Core Engine** (`26` MCP tools across `stdio` JSON-RPC 2.0 and dual-mode Streamable HTTP `:18766`).

```text
+---------------------------------------------------------------------------------------------------+
|                     AUTONOMOUS AI AGENTS & WEB3 / CEX BUILDER ECOSYSTEMS                          |
|  BNB Privacy (Zama/Nym) · Superteam Solana · Coinbase Base AgentKit (x402) · OKX / Bitget / Dora  |
+-------------------------------------------------+-------------------------------------------------+
                                                  |
             +------------------------------------+------------------------------------+
             | JSON-RPC 2.0 stdio                                                      | Streamable HTTP (:18766) &
             | (Core CLI 7 Adapters / 26 Tools + Standalone 8-Tool Parity)             | Static HTTPS /.well-known/
             +------------------------------------+------------------------------------+ Base x402 EIP-3009 USDC
                                                  v                                      + ERC-8004 + ERC-8021
+---------------------------------------------------------------------------------------------------+
|                                 QUANT AI CORE ENGINE (v1.5.0)                                     |
|  - Live Carry Normalizer: 5 CEXs (3,748 perps) + Solana Drift (1h) & Jupiter JLP ($610.8M, 1h)    |
|  - Causal Quant Pipeline: Dreiss CHOP + Kaufman ER + Student-t3 BVC VPIN + Purged Meta-Labeler    |
|  - Privacy Shield: Solc 0.8.24 Zama fhEVM euint64/ebool + Pedersen ZKPoK + Nym SOCKS5h 2048B      |
|  - Hard Anti-Trap Risk Guard: CEX-Only Prediction (:18765), 0% Withdrawals, Breakeven <= 24h Gate |
+-------------------------------------------------+-------------------------------------------------+
                                                  |
  +------------+------------+------------+--------+---+------------+---------------+----------------+
  |            |            |            |            |            |               |                |
  v            v            v            v            v            v               v                v
[Binance]  [Bitget UTA] [OKX SWAP]  [Bybit V5]   [Gate.io V4] [Solana Perp]  [Web3 Zero-IL]  [BSC Testnet 97]
 (:18765)   (Crypto+rStock)         (bybitglobal)             (Drift+Jupiter)  (DeFiLlama)   (Solc 0.8.24 Live)
```

---

## 2. Four Pillar Breakthroughs in v1.5.0

### 2.1 Solc 0.8.24 Bytecode & Live BSC Testnet (`ChainID 97`) Verification
- **Real EVM Compilation & Simulation**: `ZeroDisclosureOOSVerifier.sol` is compiled via `Solc 0.8.24` (`5,757B` runtime / `6,103B` init code; `CREATE` nonce-0: `0xB5fD47D103ca6AFa77B32867dBc52342F62200fe`, `CREATE2`: `0xa8C77D001BA7529cA8417811D114ec710A01C3d0`) and executed directly on **Live BSC Testnet JSON-RPC (`ChainID 97`)** via `eth_call` `stateOverride` (`privacy_zama_nym_verifier.py --verify-bsc-rpc`).
- **On-Chain Guarantees**: Recomputes canonical lowercase-hex JSON SHA-256 pairwise Merkle root (`0x929ae8bdeb53d79be4cd03d61fc04faeae6d2ef20b2955d836859c80b259abf0`) bit-for-bit via EVM precompile `0x02`, enforces `withdrawalPermissionsEnabled() == false`, and reverts `ForbiddenPredictionVenue` on `POLYMARKET`.

### 2.2 Live `3,748`-Perp 5-CEX × Solana `$610.8M` Jupiter JLP & Drift Gateway
- Queries production `perps-api.jup.ag/v1/jlp-info` (`$610.82M` AUM, micro-USD OI, one-way hourly borrow utilization curve) and Drift/Velocity gateway (`reduceOnly` stale-price protection), enforcing `>= 110.0%` Net Carry APR and `Breakeven <= 24h` fee-recovery gates.

### 2.3 Static HTTPS `ERC-8004` Agent Card & Live Base (`8453` / `84532`) EIP-3009 Verification
- Publishes `https://lucas-fmanager.github.io/quant-ai-5exchange-radar/.well-known/agent-card.json` (`docs/.nojekyll` enabled) alongside live JSON-RPC verification (`x402_agentkit_demo.py --verify-base-rpc`) of Circle USDC EIP-3009 `DOMAIN_SEPARATOR()` and `authorizationState()` on Base Mainnet (`8453`) and Base Sepolia (`84532`).

### 2.4 100% Real Multi-Exchange Funding History (`33,025` Records) & Spot Volatility Hurdle
- Replaces simulated funding carry series in `futures_engine_b` with **`33,025` real historical funding settlements** across Binance, BybitGlobal, OKX, Bitget, and Gate synchronized into `200 × 8h` UTC intervals (`real_multi_exchange_funding_history`), enforcing pair-locked causal entry/exit (`<= i - 1`).
- Adds causal `Expected Volatility Expansion Hurdle` (`E[Delta P_H] >= k * 26.0 bps`) + Purged `TRAIN_60PCT_ONLY` Meta-Labeler to `spot`, cutting OOS friction loss by **83.5%** and MaxDD by **42.6%** without relaxing `26.0 bps` round-trip Spot fees.

---

## 3. Chronological Walk-Forward Out-of-Sample (OOS) Benchmark (60% / 20% / 20%)

Reproducibly verified (`0.000000` bit lookahead) against `zk_oos_commitment_proof.json` (**SHA-256 Merkle Root**: `929ae8bdeb53d79be4cd03d61fc04faeae6d2ef20b2955d836859c80b259abf0`):

| Strategy Engine | Data Source & Cost Model | OOS Status | OOS Trades | Win Rate | Net OOS PnL | EV / Trade | Profit Factor | Max Drawdown |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. `prediction_cex`** | Real DB · Binance CEX-Only (`:18765`, `5m`, `200+30 bps`, `ask < 0.75`) | `VERIFIED_POSITIVE_EV` | `133` | `63.91%` | `+$700.12` | `+$5.2640` | `1.9259` | `5.74%` |
| **2. `spot`** | Real DB · CEX Spot (`15m`, `26 bps` RT fee+slip, Basis `>= 60 bps`, Vol Hurdle) | `HALT_NO_POSITIVE_EV_OOS` | `11` | `45.45%` | `-$1.21` | `-$0.1103` | `0.9503` | `1.32%` |
| **3A. `futures_engine_a`** | Real DB · `BTCUSDT` Perp `ISOLATED x5` (`<= 5.2%` risk, `11.5 bps` RT) | `VERIFIED_POSITIVE_EV` | `7` | `71.43%` | `+$21.94` | `+$3.1345` | `1.6940` | `3.28%` |
| **3B. `futures_engine_b`** | **Real 5-CEX History (`33,025` records, `>= 110% APR`, `26 bps` 4-leg fee)** | `VERIFIED_POSITIVE_EV` | `3` | `33.33%` | `+$2.80` | `+$0.9317` | `5.2206` | `0.13%` |
| **3A+3B. `futures_dual_combined`** | **100% Real DB + Real 5-CEX Funding History Combined** | `VERIFIED_POSITIVE_EV` | `10` | `60.00%` | `+$24.74` | `+$2.4737` | `1.7664` | `3.28%` |

> **Fail-Closed Circuit Breaker Integrity**: All four engines now evaluate against **100% real historical exchange data**. Engines 1, 3A, and 3B pass OOS positive expectancy (`ALLOW` under Zama FHE threshold evaluation), while Engine 2 (`spot`) cut OOS friction loss by `83.5%` (`-$7.35 -> -$1.21`, MaxDD `1.32%`) and honestly triggers **`HALT_NO_POSITIVE_EV_OOS`** (`$0.00` FHE capital allocation) during flat `< 60 bps` basis regimes.
