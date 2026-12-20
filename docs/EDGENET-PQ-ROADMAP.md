# Crust on Solana EdgeNet: engineering roadmap

Crust is an **independent** Solana-first language. EdgeNet is a target,
not an endorsement. Crust has not been adopted as an official Solana
language.

| Stage | Evidence required |
|---|---|
| Native Solana baseline | Reproducible sBPF from Crust source, pinned account/instruction layout, success and rejection replay; separate local compute receipts. |
| Developer SDK | Generate typed instruction bytes and ordered account metas from one versioned ABI. No implicit signing, key handling, or broadcast. Test against the same native ELF. |
| EdgeNet read-only compatibility | Pin genesis/cluster identity and tool versions, test serialization parity, and fail closed on reset or mismatch. A genesis match is not a transaction or feature proof. |
| PQ integration | Keep offline, library-backed ML-DSA-44 attestations distinct from network authorization. Verify exact supported formats and published test vectors. Bind chain, request and key epoch and reject downgrade. Never infer PQ protection from a legacy transaction or a receipt label. |
| EdgeNet rehearsal | With explicit approval, use disposable test identities, verify current network capabilities, capture a confirmed receipt and exact artifact hash, and document the assumptions. Never use production keys or funds. |
| Adoption | Publish a reproducible conformance packet, request independent review, and propose integration through the relevant maintainers. Describe endorsements only after they exist. |

See [benchmarks and replay](../benchmarks/README.md). The existing PDA/CPI
probe is a narrow fixture. Native CTC1 transfer and supply are not a
deployed token program, and this roadmap makes no mainnet claim.
