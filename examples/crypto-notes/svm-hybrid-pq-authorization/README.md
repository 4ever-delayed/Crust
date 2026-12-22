# Hybrid Ed25519 + ML-DSA-44 authorization on the SVM, with no escape hatch

A worked Crust research note in the `crust-svm-research/v1` evidence profile. Its layout and
its claim and trust sections follow the notes of Anthropic's
[crypto-notes](https://github.com/anthropics/crypto-notes) repository; none of that
repository's cryptography is used. This note is not a proposal for Solana, and nothing here
authorizes a real transaction.

## Claim

A Solana account is controlled by an Ed25519 key, which Shor's algorithm would break. A
cautious upgrade enrolls a second, post-quantum key next to it and asks for both. The danger
of such a *hybrid* rule is an escape hatch: a path that accepts one signature alone, a live
mode that skips a check, or a suite that falls back to the weaker key.

We state the rule as a Crust policy over the results of two detached verifiers: accept only
in fixture mode, only for the enrolled scope (cluster, program, authority, registry epoch),
only with a valid ML-DSA-44 signature *and* a present, valid Ed25519 signature. We then check
it three ways that are kept apart:

1. **Model proofs.** Lean proves, about a model, that every acceptance needs all of these and
   that PQ-only, Ed25519-only, live-mode and unsupported inputs are refused (C1 to C3).
2. **Signature conformance.** Crust's existing detached checks run the same rule on every
   input of `stdlib/pq.crust`, a hybrid round trip through `pq_shield.py`, and the vendored
   vectors of the PQ key registry v1 (C4 to C6).
3. **Executable evidence.** The rule's conjunction is built as an sBPF v3 program, measured
   statically, and checked against its source; and the sizes are set against the SVM's
   1232-byte packet (C7, C8).

The sizes give the note's one SVM-specific finding. An ML-DSA-44 signature is 2,420 bytes and
its key 1,312, so neither fits in one 1232-byte transaction packet, while the Ed25519 pair
does. A hybrid rule on the SVM therefore cannot carry its PQ signature inline: the transaction
carries an Ed25519-signed binding to an intent (176 bytes here), and the PQ signature reaches
the verifier another way, as in the registry-intent format that `pq_registry.py` replays.

## What is proved

[SOUNDNESS.md](SOUNDNESS.md) lists each claim with its word, its assumptions and its trusted
base. It is generated from [`results/receipt.json`](results/receipt.json) by
`crust note check`, so it cannot claim more than the receipt.

- `lean/SvmHybrid.lean` proves `requires_pq`, `requires_ed25519`, `requires_scope`,
  `live_rejected`, `unsupported_rejected`, `no_pq_only`, `no_classical_only` and
  `gate_one_iff`. The last says that the arithmetic of `program.crust` equals 1 on 0/1 flags
  exactly when all five flags are 1, over `Nat`.
- `spec.crust` states the same rule as a Crust chain spec; `crust prove` discharges its six
  obligations in Lean against the model that Crust generates.
- The note also re-checks the five theorems of `PqShield.lean` at the root of this
  repository, which this rule extends.

The audit refuses `sorry`, `admit`, `axiom`, `native_decide`, `bv_decide`, `opaque`,
`partial`, `unsafe`, `extern` and `implemented_by`, and a theorem counts as proved only when
Lean's kernel accepts it and `#print axioms` names nothing beyond `propext`,
`Classical.choice` and `Quot.sound`. The proofs concern models; no theorem is about the sBPF
bytes, the verifiers' code, or a deployed program.

## What is tested and measured

- `stdlib/pq.crust` is evaluated on all 96 inputs of its detached-check predicate
  (*checked*, with no theorem).
- `pq_shield.py` signs and verifies a fresh hybrid intent and refuses three broken ones
  (*tested*). It needs the ML-DSA provider of `requirements-pq.txt`; without it the item is
  `not_run`.
- `fixtures/pq-key-registry-v1.json` (four records with inclusion proofs) replays exactly
  (*conformant*). `fixtures/pq-registry-intent-v1.json` replays without a wrong acceptance;
  without the ML-DSA provider, its ML-DSA cases are not replayed and the item is
  *fail-closed*, not conformant.
- `program.crust` builds with target `sbpf-wide-expr` to an sBPF v3 ELF; `verify/cu_report.py`
  reads its size and a static bound on its compute units (*measured*). `verify/wide_expr.py`
  checks with Z3 that the bytes compute the source on every modelled input
  (*symbolic-checked*); without `z3-solver` the item is `not_run`.
- The byte budgets are *computed* from RFC 8032, `pq_registry.SCHEMES` and the 1232-byte
  packet limit.

The note names no devnet transaction: nothing here was deployed. The profile accepts devnet
references, and labels them `referenced`, never as a proof.

## What is trusted

The assumptions (A1, A2) and the trusted base (T1 to T6) are listed in `note.json` and in
[SOUNDNESS.md](SOUNDNESS.md#assumptions). The main gap is A1: the model takes the verifiers'
results as inputs, so the theorems say nothing about whether `pq_shield.py` or an on-chain
verifier computes them correctly. That is what the signature conformance class tests, and it
tests rather than proves.

## How to check

    ./check.sh quick   # everything that can run here; missing tools are reported as not_run
    ./check.sh full    # exits 3 unless Lean, the ML-DSA provider and z3 all ran

Both write `results/receipt.json` and regenerate `SOUNDNESS.md`.
`crust note validate results/receipt.json --note .` re-checks the receipt's structure, its
class separation, its verdict and the hashes of the files it names, without running anything.
Requirements: Python 3.11 or later; Lean as pinned in `lean/lean-toolchain` (through elan, or
`CRUST_LEAN`); for `full`, the packages of `requirements-pq.txt` and `z3-solver`.

## How this maps onto crypto-notes

Crypto-notes note 000012 explores Zcash's Tachyon as a setting for post-quantum
replacements; this note uses the SVM the same way, at the level of format only.

| crypto-notes (000012) | This note |
|-|-|
| `README.md`: the claim, then "What is proved, and how to check it" | `README.md`: Claim, What is proved, What is trusted, How to check |
| `SOUNDNESS.md`: claims with a word (proved, checked, tested, argued, assumed, trusted), A1–A8, T1–T7 | `SOUNDNESS.md`, generated from the receipt: claims per evidence class, A1–A2, T1–T6 |
| `lean/` with `claims.txt`, an audit that fails on `sorry`, `native_decide`, `bv_decide` and extra axioms | `lean/` and `spec.crust`, the theorems listed in `note.json`, the same audit, stricter on `opaque` and `partial` |
| `check.sh quick`, `one`, `full`, `mutants`, `timing` | `check.sh quick`, `full` |
| `results/` with stored runs | `results/receipt.json` |
| Zcash pieces (Orchard keys, Tachyon proofs, ZIPs) | SVM pieces: Ed25519 accounts, the 1232-byte packet, the 1.4M CU transaction cap, sBPF v3, PQ key registry v1 commitments |
