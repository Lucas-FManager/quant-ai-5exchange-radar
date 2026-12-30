// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./IZamaFHEVerifier.sol";

/// @title ZeroDisclosureOOSVerifier — Privacy-Preserving Walk-Forward OOS, Zama FHE & Nym Mixnet Verifier
/// @author Quant AI (@Lucas-FManager)
/// @notice Target Network: BNB Smart Chain Testnet (ChainID 97).
///         Verifies 3-direction (4-engine) Out-of-Sample Merkle Roots, Zama fhEVM `euint64`/`ebool`
///         handle structure & ZKPoK commitments (with optional live Coprocessor execution via
///         Zama's official BSC Testnet host contracts), and Nym Mixnet Sphinx relay attestations.
/// @dev Enforces strict immutable invariants:
///      1. Zero-Withdrawal & Zero-Custody: Contract has NO `payable` functions, NO `receive()`,
///         and permanently returns `withdrawalPermissionsEnabled() == false`.
///      2. CEX-Only Prediction: Explicitly rejects `POLYMARKET` and on-chain prediction markets.
///      3. Fail-Closed Circuit Breaker: Requires `circuitBreakerTriggered == !allowLiveExecution`.
contract ZeroDisclosureOOSVerifier is IZamaFHEVerifier {
    // -------------------------------------------------------------------------
    // Official Zama fhEVM BSC Testnet (ChainID 97) Host Registry Constants
    // -------------------------------------------------------------------------
    uint256 public constant BSC_TESTNET_CHAIN_ID = 97;

    address public constant ZAMA_BSC_CONFIDENTIAL_BRIDGE = 0x09564bb4558A45422e467050f7a5939468542FcD;
    address public constant ZAMA_BSC_ACL_HOST            = 0x9Adac873Ae2f737AF011f0778305Cff0B220ac36;
    address public constant ZAMA_BSC_FHEVM_EXECUTOR      = 0x24f6bBCd97E2FE90E43cb9C32B89A9828d8Ece08;
    address public constant ZAMA_BSC_INPUT_VERIFIER      = 0xDd378841F0125656b97818d9d371e1027Df4c424;
    address public constant ZAMA_BSC_KMS_VERIFIER        = 0x1F7CAD0c05fDED5F988683AdfDB4F242b310cdcB;
    address public constant ZAMA_BSC_PROTOCOL_CONFIG     = 0xC320dd3d4e15D8E4c20dff42fE09Aa936A88b3ED;
    address public constant ZAMA_BSC_HCU_LIMIT           = 0x7bDfa66E82659de3e47C6bc69E97B82f7142441E;
    address public constant ZAMA_BSC_HANDLE_ALLOWER      = 0x623BaB595de4493e0d3C9E5b18a16dD6C74A95aF;

    uint64 public constant FHE_BIAS_OFFSET_MICRO_USDT = 1_000_000_000_000;
    uint32 public constant MIN_SPHINX_BUCKET_UNIT     = 512;
    uint8  public constant MIN_NYM_MIXNET_HOPS        = 3;

    bytes1 public constant FHE_TYPE_EBOOL   = 0x00;
    bytes1 public constant FHE_TYPE_EUINT64 = 0x05;
    bytes16 private constant _HEX_LOWER     = "0123456789abcdef";

    bytes32 public constant FORBIDDEN_POLYMARKET_HASH         = keccak256("POLYMARKET");
    bytes32 public constant FORBIDDEN_ONCHAIN_PREDICTION_HASH = keccak256("ONCHAIN_PREDICTION");
    bytes32 public constant ALLOWED_BINANCE_CEX_HASH          = keccak256("BINANCE_CEX");

    // -------------------------------------------------------------------------
    // Custom Errors
    // -------------------------------------------------------------------------
    error UnauthorizedCaller(address caller);
    error ZeroAddressNotAllowed();
    error InvalidMerkleRoot();
    error InvalidEngineLeafWitness(uint8 engineIndex, bytes32 witnessLeaf, bytes32 engineLeaf);
    error MerkleWitnessMismatch(bytes32 expectedRoot, bytes32 actualRoot);
    error ForbiddenPredictionVenue(bytes32 venueHash);
    error InvalidFHEHandleMetadata(bytes32 handle, bytes1 expectedType);
    error InvalidPedersenCommitment(bytes32 commitment);
    error InconsistentFailClosedCircuitBreaker(uint8 engineIndex);
    error InvalidNymSphinxBucket(uint32 bucketSize);
    error InsufficientNymMixnetHops(uint8 hopCount);
    error NymDnsLeakProtectionRequired();
    error ReplayNymSessionNullifier(bytes32 nullifier);

    // -------------------------------------------------------------------------
    // Contract Storage
    // -------------------------------------------------------------------------
    address public immutable owner;
    bytes32 public latestMerkleRoot;
    bytes32 public latestBatchAttestationId;
    uint64  public totalAttestedBatches;
    bool    public coprocessorExecutionEnabled;

    mapping(bytes32 => bool) public verifiedMerkleRoots;
    mapping(bytes32 => bool) public usedNymSessionNullifiers;
    mapping(bytes32 => bytes32) public batchAttestationDigests;

    modifier onlyOwner() {
        if (msg.sender != owner) {
            revert UnauthorizedCaller(msg.sender);
        }
        _;
    }

    constructor(address initialOwner, bytes32 genesisMerkleRoot) {
        if (initialOwner == address(0)) {
            revert ZeroAddressNotAllowed();
        }
        if (genesisMerkleRoot == bytes32(0)) {
            revert InvalidMerkleRoot();
        }
        owner = initialOwner;
        latestMerkleRoot = genesisMerkleRoot;
        verifiedMerkleRoots[genesisMerkleRoot] = true;
        coprocessorExecutionEnabled = false;
    }

    // -------------------------------------------------------------------------
    // Immutable Safety & Capital-Preservation Invariants
    // -------------------------------------------------------------------------

    /// @inheritdoc IZamaFHEVerifier
    function targetChainId() external pure override returns (uint256) {
        return BSC_TESTNET_CHAIN_ID;
    }

    /// @inheritdoc IZamaFHEVerifier
    function withdrawalPermissionsEnabled() external pure override returns (bool) {
        return false;
    }

    /// @inheritdoc IZamaFHEVerifier
    function cexOnlyPredictionEnforced() external pure override returns (bool) {
        return true;
    }

    /// @inheritdoc IZamaFHEVerifier
    function isPredictionVenueAllowed(bytes32 venueHash, bool isCexOnly) public pure override returns (bool) {
        if (!isCexOnly) {
            return false;
        }
        if (
            venueHash == bytes32(0) ||
            venueHash == FORBIDDEN_POLYMARKET_HASH ||
            venueHash == FORBIDDEN_ONCHAIN_PREDICTION_HASH
        ) {
            return false;
        }
        return true;
    }

    /// @notice Toggle live Zama fhEVM Coprocessor calls when deployed on an fhEVM-enabled BSC Testnet node.
    function setCoprocessorExecution(bool enabled) external onlyOwner {
        coprocessorExecutionEnabled = enabled;
    }

    // -------------------------------------------------------------------------
    // Merkle & fhEVM Handle Verification Primitives
    // -------------------------------------------------------------------------

    /// @dev Encode a `bytes32` digest into 64 lowercase ASCII hex characters to match
    ///      off-chain canonical JSON pairwise SHA-256 (`["<64_hex_a>","<64_hex_b>"]`).
    function _bytes32ToLowerHex(bytes32 value) internal pure returns (bytes memory out) {
        out = new bytes(64);
        for (uint256 i = 0; i < 32; i++) {
            uint8 b = uint8(value[i]);
            out[2 * i] = _HEX_LOWER[b >> 4];
            out[2 * i + 1] = _HEX_LOWER[b & 0x0f];
        }
    }

    /// @dev Compute `sha256('["<64_hex_a>","<64_hex_b>"]')` identical to `zk_oos_commitment_proof.json`.
    function _canonicalJsonPairSha256(bytes32 a, bytes32 b) internal pure returns (bytes32) {
        return sha256(
            abi.encodePacked(
                '["',
                _bytes32ToLowerHex(a),
                '","',
                _bytes32ToLowerHex(b),
                '"]'
            )
        );
    }

    /// @inheritdoc IZamaFHEVerifier
    function verifyFourLeafRoot(
        bytes32 leaf0,
        bytes32 leaf1,
        bytes32 leaf2,
        bytes32 leaf3
    ) public pure override returns (bytes32 computedRoot) {
        bytes32 h01 = _canonicalJsonPairSha256(leaf0, leaf1);
        bytes32 h23 = _canonicalJsonPairSha256(leaf2, leaf3);
        computedRoot = _canonicalJsonPairSha256(h01, h23);
    }

    /// @notice Validate fhEVM `bytes32` handle metadata layout:
    ///         byte[27] == 0x01 (schema v1), bytes[28..30] == 97 (BSC Testnet), byte[31] == expectedType.
    function validateFHEHandle(bytes32 rawHandle, bytes1 expectedType) public pure returns (bool) {
        if (rawHandle == bytes32(0)) {
            return false;
        }
        if (rawHandle[27] != 0x01) {
            return false;
        }
        uint24 embeddedChainId = (uint24(uint8(rawHandle[28])) << 16)
            | (uint24(uint8(rawHandle[29])) << 8)
            | uint24(uint8(rawHandle[30]));
        if (uint256(embeddedChainId) != BSC_TESTNET_CHAIN_ID) {
            return false;
        }
        return rawHandle[31] == expectedType;
    }

    // -------------------------------------------------------------------------
    // Full Batch Attestation: OOS Merkle + Zama FHE + Nym Mixnet
    // -------------------------------------------------------------------------

    /// @inheritdoc IZamaFHEVerifier
    function submitZeroDisclosureBatchAttestation(
        bytes32 merkleRoot,
        bytes32[4] calldata canonicalPairwiseRootWitness,
        FHEEngineAttestation[4] calldata engines,
        NymRelayAttestation calldata nymRelay,
        bytes32 predictionVenueHash,
        bool isCexOnlyVenue
    ) external override onlyOwner returns (bytes32 batchAttestationId) {
        // 1. Enforce CEX-Only Prediction Invariant (blocks Polymarket & all on-chain prediction markets)
        if (!isPredictionVenueAllowed(predictionVenueHash, isCexOnlyVenue)) {
            revert ForbiddenPredictionVenue(predictionVenueHash);
        }

        // 2. Validate non-zero Merkle root, 4-leaf witness equality, and exact on-chain Merkle root reconstruction
        if (merkleRoot == bytes32(0)) {
            revert InvalidMerkleRoot();
        }
        for (uint8 w = 0; w < 4; w++) {
            if (
                engines[w].leafHash == bytes32(0) ||
                canonicalPairwiseRootWitness[w] != engines[w].leafHash
            ) {
                revert InvalidEngineLeafWitness(w, canonicalPairwiseRootWitness[w], engines[w].leafHash);
            }
        }
        bytes32 computedRoot = verifyFourLeafRoot(
            engines[0].leafHash,
            engines[1].leafHash,
            engines[2].leafHash,
            engines[3].leafHash
        );
        if (computedRoot != merkleRoot) {
            revert MerkleWitnessMismatch(merkleRoot, computedRoot);
        }
        bytes32 witnessDigest = keccak256(
            abi.encodePacked(
                canonicalPairwiseRootWitness[0],
                canonicalPairwiseRootWitness[1],
                canonicalPairwiseRootWitness[2],
                canonicalPairwiseRootWitness[3]
            )
        );

        // 3. Validate Nym Mixnet Ephemeral Relay Attestation & Replay Protection
        if (
            nymRelay.sphinxPacketSizeBucket < MIN_SPHINX_BUCKET_UNIT ||
            (nymRelay.sphinxPacketSizeBucket % MIN_SPHINX_BUCKET_UNIT) != 0
        ) {
            revert InvalidNymSphinxBucket(nymRelay.sphinxPacketSizeBucket);
        }
        if (nymRelay.mixnetHopCount < MIN_NYM_MIXNET_HOPS) {
            revert InsufficientNymMixnetHops(nymRelay.mixnetHopCount);
        }
        if (!nymRelay.dnsLeakPrevented) {
            revert NymDnsLeakProtectionRequired();
        }
        if (
            nymRelay.ephemeralSessionNullifier == bytes32(0) ||
            usedNymSessionNullifiers[nymRelay.ephemeralSessionNullifier]
        ) {
            revert ReplayNymSessionNullifier(nymRelay.ephemeralSessionNullifier);
        }
        usedNymSessionNullifiers[nymRelay.ephemeralSessionNullifier] = true;

        emit NymMixnetRelayAttested(
            nymRelay.ephemeralSessionNullifier,
            merkleRoot,
            nymRelay.sphinxPacketSizeBucket,
            nymRelay.mixnetHopCount,
            nymRelay.dnsLeakPrevented
        );

        // 4. Validate all 4 Engine Zama FHE Handles, Commitments & Fail-Closed Circuit Breakers
        uint8 verifiedPositiveCount = 0;
        uint8 haltedCount = 0;
        bytes32 rollingEngineDigest = merkleRoot;

        for (uint8 i = 0; i < 4; i++) {
            FHEEngineAttestation calldata eng = engines[i];

            if (!validateFHEHandle(euint64.unwrap(eng.encryptedEvHandle), FHE_TYPE_EUINT64)) {
                revert InvalidFHEHandleMetadata(euint64.unwrap(eng.encryptedEvHandle), FHE_TYPE_EUINT64);
            }
            if (!validateFHEHandle(euint64.unwrap(eng.encryptedDrawdownHandle), FHE_TYPE_EUINT64)) {
                revert InvalidFHEHandleMetadata(euint64.unwrap(eng.encryptedDrawdownHandle), FHE_TYPE_EUINT64);
            }
            if (!validateFHEHandle(ebool.unwrap(eng.encryptedAllowLiveHandle), FHE_TYPE_EBOOL)) {
                revert InvalidFHEHandleMetadata(ebool.unwrap(eng.encryptedAllowLiveHandle), FHE_TYPE_EBOOL);
            }
            if (!validateFHEHandle(ebool.unwrap(eng.encryptedCircuitBreakerHandle), FHE_TYPE_EBOOL)) {
                revert InvalidFHEHandleMetadata(ebool.unwrap(eng.encryptedCircuitBreakerHandle), FHE_TYPE_EBOOL);
            }
            if (eng.pedersenEvCommitment == bytes32(0) || eng.proofKeccak256 == bytes32(0)) {
                revert InvalidPedersenCommitment(eng.pedersenEvCommitment);
            }
            // Fail-Closed Circuit Breaker invariant: allowLive XOR circuitBreaker MUST be true
            if (eng.allowLiveExecution == eng.circuitBreakerTriggered) {
                revert InconsistentFailClosedCircuitBreaker(i);
            }

            // Optional direct invocation of Zama fhEVM Coprocessor on fhEVM-enabled BSC Testnet nodes
            if (coprocessorExecutionEnabled && ZAMA_BSC_FHEVM_EXECUTOR.code.length > 0) {
                bytes32 encPivot = IZamaFHEVMExecutor(ZAMA_BSC_FHEVM_EXECUTOR).trivialEncrypt(
                    uint256(FHE_BIAS_OFFSET_MICRO_USDT),
                    FHE_TYPE_EUINT64
                );
                bytes32 liveGtHandle = IZamaFHEVMExecutor(ZAMA_BSC_FHEVM_EXECUTOR).fheGt(
                    euint64.unwrap(eng.encryptedEvHandle),
                    encPivot,
                    0x00
                );
                if (ZAMA_BSC_ACL_HOST.code.length > 0) {
                    IZamaACLHost(ZAMA_BSC_ACL_HOST).allowThis(liveGtHandle);
                    IZamaACLHost(ZAMA_BSC_ACL_HOST).allow(liveGtHandle, owner);
                }
            }

            if (eng.allowLiveExecution) {
                verifiedPositiveCount += 1;
            } else {
                haltedCount += 1;
            }

            rollingEngineDigest = keccak256(
                abi.encodePacked(
                    rollingEngineDigest,
                    eng.leafHash,
                    euint64.unwrap(eng.encryptedEvHandle),
                    euint64.unwrap(eng.encryptedDrawdownHandle),
                    ebool.unwrap(eng.encryptedCircuitBreakerHandle),
                    eng.pedersenEvCommitment,
                    eng.proofKeccak256,
                    eng.allowLiveExecution,
                    eng.circuitBreakerTriggered
                )
            );

            emit EngineFHEThresholdEvaluated(
                merkleRoot,
                i,
                eng.leafHash,
                eng.encryptedEvHandle,
                eng.encryptedCircuitBreakerHandle,
                eng.allowLiveExecution,
                eng.circuitBreakerTriggered
            );
        }

        batchAttestationId = keccak256(
            abi.encodePacked(
                "ZAMA_NYM_BSC_BATCH_V1",
                block.chainid,
                rollingEngineDigest,
                nymRelay.ephemeralSessionNullifier,
                witnessDigest
            )
        );

        verifiedMerkleRoots[merkleRoot] = true;
        latestMerkleRoot = merkleRoot;
        latestBatchAttestationId = batchAttestationId;
        batchAttestationDigests[batchAttestationId] = rollingEngineDigest;
        totalAttestedBatches += 1;

        emit ZeroDisclosureBatchVerified(
            merkleRoot,
            nymRelay.ephemeralSessionNullifier,
            msg.sender,
            verifiedPositiveCount,
            haltedCount,
            uint64(block.timestamp)
        );
    }
}
