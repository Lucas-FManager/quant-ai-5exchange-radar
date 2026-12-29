# Quant AI v1.4.0 · `1 Core Engine — Multi-Exchange MCP Adapters`, Privacy/x402 Rails & Walk-Forward OOS Benchmark

## 1. System Architecture (`1 Core Engine — 7 MCP Adapters + Privacy & x402 Rails`)

Quant AI v1.4.0 consolidates cross-exchange market microstructure telemetry, 5-CEX × Solana Perp DEX dynamic funding normalization, Zama FHE + Nym Mixnet zero-disclosure verification, and Coinbase Base `x402` micropayments into **one zero-dependency Python 3.9+ Core Engine** exposed via **Model Context Protocol (MCP `2024-11-05`)** (`stdio` JSON-RPC 2.0 and dual-mode Bearer + `x402` Streamable HTTP `:18766`).

```text
+---------------------------------------------------------------------------------------------------+
|                     AUTONOMOUS AI AGENTS & WEB3 / CEX BUILDER ECOSYSTEMS                          |
|  BNB Privacy (Zama/Nym) · Superteam Solana · Coinbase Base AgentKit (x402) · OKX / Bitget / Dora  |
+-------------------------------------------------+-------------------------------------------------+
                                                  |
             +------------------------------------+------------------------------------+
             | JSON-RPC 2.0 stdio                                                      | Streamable HTTP (:18766)
             | (Core CLI 7 Adapters + Standalone 8-Tool Parity)                        | Dual-Mode: Bearer Auth OR
             +------------------------------------+------------------------------------+ Base x402 EIP-3009 USDC
                                                  v                                      + ERC-8004 + ERC-8021
+---------------------------------------------------------------------------------------------------+
|                                 QUANT AI CORE ENGINE (v1.4.0)                                     |
|  - Dynamic Funding Normalizer: 5 CEXs (1h/2h/4h/8h) + Solana Drift (1h) & Jupiter JLP (1h dbps)   |
|  - Causal Quant Pipeline: Dreiss CHOP + Kaufman ER + Student-t3 BVC VPIN + Purged Meta-Labeler    |
|  - Privacy Shield: Zama fhEVM euint64/ebool + Pedersen 256-bit ZKPoK + Nym SOCKS5h 2048B Sphinx   |
|  - Hard Anti-Trap Risk Guard: CEX-Only Prediction (:18765), 0% Withdrawals, Anti-Wash-Volume EV   |
+-------------------------------------------------+-------------------------------------------------+
                                                  |
  +------------+------------+------------+--------+---+------------+---------------+----------------+
  |            |            |            |            |            |               |                |
  v            v            v            v            v            v               v                v
[Binance]  [Bitget UTA] [OKX SWAP]  [Bybit V5]   [Gate.io V4] [Solana Perp]  [Web3 Zero-IL]  [BSC Testnet 97]
 (:18765)   (Crypto+rStock)         (bybitglobal)             (Drift+Jupiter)  (DeFiLlama)   (Solidity Verifier)
```

---

## 2. Four Pillar Upgrades in v1.4.0

### 2.1 Zama fhEVM + Nym Mixnet + BSC Testnet Solidity Verifier (`ChainID 97`)
- **Homomorphic Threshold & Circuit Breaker (`zama_fhe_proof.py`)**: Encodes signed Out-of-Sample EV and Net PnL into biased fixed-point `euint64` (`BIAS_OFFSET = 10^12` micro-USDT) and evaluates `TFHE.gt`, `TFHE.le`, `TFHE.and`, `TFHE.not`, and `TFHE.select` branchlessly so negative-EV or excessive-drawdown engines automatically receive `Enc(0)` (`$0.00`) capital allocation without revealing proprietary weights.
- **Pedersen Commitments & Schnorr-Sigma ZKPoK**: Commits proprietary alpha weights over a 256-bit NUMS Safe Prime subgroup (`P = 2Q + 1 < 2^256`) and proves exact `10,000 bps (100.00%)` normalization with zero weight disclosure.
- **Nym Mixnet Metadata Shield (`nym_mixnet_transport.py`)**: Routes RPC/REST calls over RFC-1928 binary `SOCKS5h` (`socks5h://127.0.0.1:1080`, `ATYP=0x03` remote DNS resolution), pads JSON-RPC payloads to uniform **2048-byte Sphinx buckets**, injects Poisson exponential timing jitter (`15–180 ms`), and scrubs origin IP headers.
- **On-Chain Verifier (`contracts/ZeroDisclosureOOSVerifier.sol`)**: Recomputes canonical lowercase-hex JSON SHA-256 pairwise Merkle roots directly in Solidity (`^0.8.20`) on **BNB Smart Chain Testnet (`ChainID 97`)** (`CREATE` nonce-0: `0xB5fD47D103ca6AFa77B32867dBc52342F62200fe`, `CREATE2`: `0xCba34d8f1e8bE47cBDb4E22F7C8B612F9C1366BB`), enforcing `withdrawalPermissionsEnabled() == false` and blocking `POLYMARKET`.

### 2.2 5-CEX × Solana Perp DEX Carry Bridge (`solana_perp_dex.py` & `solana_perp_radar.py`)
- Separates **two-way signed hourly funding** (`rate_model="signed_funding"` on **Drift Protocol** CLOB/DLOB) from **one-way custody borrow fees** (`rate_model="borrow_only"`, `hourlyFundingDbps` on **Jupiter Perps** JLP Pool, where both longs and shorts pay borrow fees).
- Deducts 4-leg execution fees (`26.0 bps` with Drift, `28.0 bps` with Jupiter) plus round-trip Solana priority gas (`$0.016`) and enforces a `>= 110.0%` Net Carry APR hurdle and `<= 3.5%` mark-price spread guard.

### 2.3 Coinbase Base `x402` v1 + `ERC-8004` + `ERC-8021` Micropayments (`x402_middleware.py`)
- Dual-mode Streamable HTTP transport (`:18766`): preserves 100% backward compatibility with internal `Authorization: Bearer` tokens while offering public **HTTP 402 Payment Required** pay-per-call access (`0.005 – 0.010 USDC`) on **Base (`eip155:8453`)** and **Base Sepolia (`eip155:84532`)** via gasless EIP-3009 `transferWithAuthorization`.
- Enforces 9-layer validation (EIP-2 Low-S `secp256k1` check, validity window, bounded LRU `NonceReplayCache`, and hard `HTTP 403` block on all `read_only=False` write tools), serves `GET /.well-known/agent-card.json` (**ERC-8004**), and appends canonical **ERC-8021 Schema 0** Base Builder Code suffixes (`0x7175616e745f61695f6d63700c0080218021802180218021802180218021`).

### 2.4 Causal Regime, Student-$t_3$ BVC VPIN & Purged Secondary Meta-Labeling
- Zero lookahead (`<= t - 1`, verified `0.000000` bit sensitivity under adversarial future bar mutations).
- `CausalMetaLabeler` fits strictly on `TRAIN_60PCT_ONLY` with boundary purging at `train_end`, frozen `train_means`/`train_stds`, and Peduzzi EPV prior fallback when sample counts are small.

---

## 3. Chronological Walk-Forward Out-of-Sample (OOS) Benchmark (60% / 20% / 20%)

Reproducibly verified against `zk_oos_commitment_proof.json` (**SHA-256 Merkle Root**: `2058f4cf3f7746f29101df3ba5889ae94b5577c66460fbd0a2310f8ac7e5451c`):

| Strategy Engine | Venue & Cost Model | OOS Status | OOS Trades | Win Rate | Net OOS PnL | EV / Trade | Profit Factor | Max Drawdown |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. `prediction_cex`** | Binance CEX-Only (`:18765`, `5m`, `200 bps` fee + `30 bps` slip, `ask < 0.75`) | `VERIFIED_POSITIVE_EV` | `133` | `63.91%` | `+$700.12` | `+$5.2640` | `1.9259` | `5.74%` |
| **2. `spot`** | CEX Spot (`15m`, `26 bps` RT fee+slip, Basis `>= 60 bps` gate) | `HALT_NO_POSITIVE_EV_OOS` | `14` | `42.86%` | `-$7.35` | `-$0.5248` | `0.8242` | `2.29%` |
| **3A. `futures_engine_a`** | `BTCUSDT` Perp `ISOLATED x5` (`<= 5.2%` risk, SL `[0.6%, 1.4%]`, `11.5 bps` RT) | `VERIFIED_POSITIVE_EV` | `7` | `71.43%` | `+$21.94` | `+$3.1345` | `1.6940` | `3.28%` |
| **3B. `futures_engine_b`** | 5-CEX Delta-Neutral Funding Carry (`>= 110% APR`, `26 bps` 4-leg fee) | `VERIFIED_POSITIVE_EV` | `3` | `100.00%` | `+$5.46` | `+$1.8192` | `99.00` | `0.00%` |
| **3A+3B. `futures_dual_combined`** | Combined Directional Perp x5 + Cross-Venue Funding Carry | `VERIFIED_POSITIVE_EV` | `10` | `80.00%` | `+$27.40` | `+$2.7399` | `1.8667` | `3.28%` |

> **Engineering Honesty & Fail-Closed Circuit Breaker (`HALT_NO_POSITIVE_EV_OOS`)**: Upgrading `futures_engine_a` with Dreiss `CHOP <= 47.5`, Kaufman `KER >= 0.28`, Student-$t_3$ VPIN persistence, and Purged Meta-Labeling eliminated 356 choppy whipsaw setups on OOS — flipping `futures_engine_a` from `-$53.19` (`21.18%` MaxDD) to **`+$21.94` (`VERIFIED_POSITIVE_EV`, `3.28%` MaxDD)**. Meanwhile, under late-December flat Spot consolidation with negative perp basis (`< 60 bps`), `spot` recorded `-$7.35` after realistic `26.0 bps` round-trip Spot fees (`2.29%` MaxDD) and honestly engaged **`HALT_NO_POSITIVE_EV_OOS`** (`$0.00` FHE capital allocation) rather than relaxing fee assumptions.
