# Interoperability and Dionysus Shield

P0 defines shared capability identifiers for Bitcoin, Solana, Ethereum and Zcash, not a bridge. All live capabilities reject. Only the Solana EdgeNet fixture mode is selectable. A policy saying “finalized” cannot accept an unverified or client-supplied finality flag in production.

## Planned adapter shape

A chain-specific adapter would report typed observations scoped to chain, network, asset, recipient, amount, transaction and instruction/output identity, request binding, and a chain-specific confirmation observation. Only a verified adapter may create trusted observations. No amount scaling, finality substitution, or unsupported asset conversion is implicit. Bitcoin and Zcash confirmation depth is not Solana finality. Zcash wallet-side evidence must be evaluated separately from transparent outputs; never assume a shielded transfer is publicly verifiable. No cross-chain liquidity, bridging, or settlement is implemented here.

## Dionysus Shield

The planned library owns the capability and application interface, not a new cipher, key exchange, proof system, or wire composition. PQ intent signatures and encrypted application payloads are independent capabilities; payment receipts imply neither. Evaluate maintained implementations of NIST FIPS 204 ML-DSA for PQ signatures and standardized profiles using FIPS 203 ML-KEM for key encapsulation, with a reviewed authenticated-encryption protocol. Do not add custom primitives or compose a new envelope without review. No key generation, remote traffic, signing, encryption, or decryption is enabled in P0. Encrypting application data does not hide public chain metadata or make a transparent chain shielded.

Before implementation: select a supported interoperability profile and library, pin versions, review wire format, key lifecycle and failure handling, and pass official test vectors. Unavailable or mismatched protection must fail closed.
