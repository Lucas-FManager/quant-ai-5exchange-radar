// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title IZamaFHEVerifier — Zama fhEVM Coprocessor & Zero-Disclosure OOS Interface (BSC Testnet ChainID 97)
/// @notice Defines encrypted user-defined value types (`euint64`, `ebool`, `externalEuint64`),
///         official Zama fhEVM BSC Testnet host interfaces (`Executor`, `ACL`, `InputVerifier`),
///         and the public verification contract interface for Zero-Disclosure Quant AI OOS proofs.

type euint64 is bytes32;
type ebool is bytes32;
type externalEuint64 is bytes32;

/// @notice Minimal interface to Zama's official `BNB_FHEVM_EXECUTOR` on BSC Testnet
///         (`0x24f6bBCd97E2FE90E43cb9C32B89A9828d8Ece08`).
interface IZamaFHEVMExecutor {
    function trivialEncrypt(uint256 pt, bytes1 toType) external returns (bytes32 result);
    function fheGt(bytes32 lhs, bytes32 rhs, bytes1 scalarByte) external returns (bytes32 result);
    function fheLe(bytes32 lhs, bytes32 rhs, bytes1 scalarByte) external returns (bytes32 result);
    function fheAnd(bytes32 lhs, bytes32 rhs, bytes1 scalarByte) external returns (bytes32 result);
    function fheNot(bytes32 operand) external returns (bytes32 result);
    function fheSelect(bytes32 control, bytes32 ifTrue, bytes32 ifFalse) external returns (bytes32 result);
}

/// @notice Minimal interface to Zama's official `BNB_ACL_HOST` on BSC Testnet
///         (`0x9Adac873Ae2f737AF011f0778305Cff0B220ac36`).
interface IZamaACLHost {
    function allow(bytes32 handle, address account) external;
    function allowThis(bytes32 handle) external;
    function isAllowed(bytes32 handle, address account) external view returns (bool);
}

/// @notice Minimal interface to Zama's official `BNB_INPUT_VERIFIER` on BSC Testnet
///         (`0xDd378841F0125656b97818d9d371e1027Df4c424`).
interface IZamaInputVerifier {
    function verifyCiphertext(
        externalEuint64 inputHandle,
        address callerAddress,
        bytes calldata inputProof,
        bytes1 inputType
    ) external returns (bytes32 verifiedHandle);
}

/// @notice Main verification & attestation interface for the Zero-Disclosure Quant AI MCP Agent.
interface IZamaFHEVerifier {
    struct FHEEngineAttestation {
        bytes32 leafHash;
        euint64 encryptedEvHandle;
        euint64 encryptedDrawdownHandle;
        ebool encryptedAllowLiveHandle;
        ebool encryptedCircuitBreakerHandle;
        bytes32 pedersenEvCommitment;
        bytes32 proofKeccak256;
        bool allowLiveExecution;
        bool circuitBreakerTriggered;
    }

    struct NymRelayAttestation {
        bytes32 ephemeralSessionNullifier;
        uint32 sphinxPacketSizeBucket;
        uint8 mixnetHopCount;
        bool dnsLeakPrevented;
    }

    event ZeroDisclosureBatchVerified(
        bytes32 indexed merkleRoot,
        bytes32 indexed nymSessionNullifier,
        address indexed submitter,
        uint8 verifiedEnginesCount,
        uint8 haltedEnginesCount,
        uint64 timestamp
    );

    event EngineFHEThresholdEvaluated(
        bytes32 indexed merkleRoot,
        uint8 indexed engineIndex,
        bytes32 leafHash,
        euint64 encryptedEvHandle,
        ebool encryptedCircuitBreakerHandle,
        bool allowLiveExecution,
        bool circuitBreakerTriggered
    );

    event NymMixnetRelayAttested(
        bytes32 indexed ephemeralSessionNullifier,
        bytes32 indexed merkleRoot,
        uint32 sphinxPacketSizeBucket,
        uint8 mixnetHopCount,
        bool dnsLeakPrevented
    );

    function targetChainId() external pure returns (uint256);
    function withdrawalPermissionsEnabled() external pure returns (bool);
    function cexOnlyPredictionEnforced() external pure returns (bool);
    function isPredictionVenueAllowed(bytes32 venueHash, bool isCexOnly) external pure returns (bool);

    function verifyFourLeafRoot(
        bytes32 leaf0,
        bytes32 leaf1,
        bytes32 leaf2,
        bytes32 leaf3
    ) external pure returns (bytes32 computedRoot);

    function submitZeroDisclosureBatchAttestation(
        bytes32 merkleRoot,
        bytes32[4] calldata canonicalPairwiseRootWitness,
        FHEEngineAttestation[4] calldata engines,
        NymRelayAttestation calldata nymRelay,
        bytes32 predictionVenueHash,
        bool isCexOnlyVenue
    ) external returns (bytes32 batchAttestationId);
}
