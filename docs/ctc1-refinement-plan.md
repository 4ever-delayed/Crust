# CTC1 transfer: refinement plan (C04 / gate G2-proof)

**Status:** plan only (evidence level E0). Nothing below has been proved
about the CTC1 bytes yet. The benchmark lock in `benchmarks/ctc1-pinocchio/`
is E1, and `CrustToken.lean` is E2 on an unbounded `Nat` model. This
document names the missing link between them: E3, scoped artifact
refinement.

## Target

The exact image pinned in `workload-v1.json`:

- 880 bytes, SHA-256 `3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793`
- 95 straight-line sBPF v3 instructions after a 64-byte ELF header and one 56-byte
  program header. The 95 CU success cost implies every instruction runs once.
- Emitted by `compiler/sbpf_token.py` (`fixed-lowering`; source-shape gated)

## Method

Reuse the Anton exact-byte pattern (`docs/anton-byte-model.md`), not new tooling:

1. **Independent instruction table.** A hand-written Lean list of the 95
   instructions, written from the CTC1 spec and not imported from the
   Python emitter. A Lean byte encoder must reproduce the pinned image
   exactly (`decide` on the byte list). Hash recognition is not a kernel result.
2. **Bounded execution model.** A small-step semantics for just the
   opcodes used (`ldxb`, `ldxdw`, `stxdw`, `mov`, `add`, `sub`, `jeq`,
   `jne`, `jlt`, `exit`), over `UInt64`, not `Nat`. Unknown opcodes are a
   model error, not a no-op.
3. **ABI input model.** The aligned Solana input region for exactly the
   bytes the program reads: account count, the two account headers, data
   lengths, 96-byte cells, the instruction length and data, and the
   program id. Everything else is abstract.
4. **Refinement theorem.** For every input satisfying the ABI assumptions,
   running the model either (a) returns 0 and writes exactly the post-state
   that `CrustToken` specifies, or (b) returns 1 and writes nothing, and
   (a) holds iff the spec's `allowed` and the account guards hold.

## Named obligations

| ID | Statement (informal) | Relates to |
|---|---|---|
| R1 `image_eq` | encoder(table) = pinned 880 bytes | byte identity |
| R2 `decode_safe` | every load/store offset is within the modeled region for a well-formed 2-account input | bounded decoding |
| R3 `accept_iff` | return 0 ⇔ all guards ∧ `allowed U64_MAX b r a n` | `CrustToken.allowed` on bounded domain |
| R4 `conserves_u64` | on accept, new source + new dest = old source + old dest, with no `UInt64` wrap | `CrustToken.conserves` |
| R5 `nonce_step` | on accept, the source nonce becomes n + 1 and the destination nonce is unchanged | `nonce_increases` |
| R6 `reject_unchanged` | on return 1, no byte of either account changed (stores occur only after the last branch) | atomic rejection |
| R7 `frame` | on accept, only the source balance, the source nonce and the destination balance change | field preservation |
| R8 `nat_bridge` | the `Nat` theorems in `CrustToken.lean` instantiate on values < 2^64 | no unbounded-Nat carryover |

## Trusted computing base (explicit)

- The Lean 4.36.0 kernel, and the axioms `propext`, `Classical.choice`, `Quot.sound` only
- That the sBPF v3 model of these 10 opcodes matches the Agave/LiteSVM interpreter
  (checked empirically by the 147 E1 cases, not proved)
- The aligned input-serialization layout for non-duplicate accounts
  (offsets 8 / 10440 / 20872), as documented by Solana's loader
- The ELF loader accepting this header (empirical)

## Not in scope

Runtime fees and rent, duplicate-account serialization, CPI, the hybrid/PQ
mode (rejected by the magic check, not modeled), mint/burn (separate image),
the Pinocchio comparator (it remains E1), and any deployed program (E4).

## Exit criteria for G2-proof

All of R1–R8 are kernel-checked with no `sorry` or `admit`, the axiom report
matches the allowlist, and a separate script checks the certificate against
the pinned image hash. If any obligation is still open, the CTC1 label stays
E1 + E2 and nothing is upgraded.
