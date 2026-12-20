<div align="center">

# CRUST 🦞

### Code without blind trust.

**A proof-oriented, Rust-inspired programming language for blockchains and financial systems.**

Solana-first · Cryptographic boundaries · Deterministic semantics · Independent verification

[![Preview checks](https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml)

[Start here](#start-here) · [Language specification](docs/language.md) · [Crust Studio](#crust-studio) · [Become a Crustacean](#crustaceans-everywhere) · [Security](SECURITY.md)

**Developer preview** — publicly viewable, proprietary software.

</div>

---

## Start here

- **Run a native Solana token transfer.** [CTC1 quickstart](benchmarks/README.md#native-solana-compute)
  builds sBPF, moves 30 fixture units, then shows a stale nonce rejected in LiteSVM.
  No wallet or RPC. Try the [TypeScript client](sdk/ctc1/README.md). See [all benchmark recipes](benchmarks/README.md).
- **Follow the Solana-first roadmap.** [EdgeNet and PQ](docs/EDGENET-PQ-ROADMAP.md)
  separates what's tested today from what still needs network rehearsal.


New to Crust? Read the [public notebook](notebook.md) for a guided tour of the
language, the proof workflow, and the matched Crust vs. Pinocchio benchmark.

- **Try the payment-policy fixture.** The [quickstart](#quickstart) uses synthetic
  evidence. No wallet, real payment, or network transaction is required.
- **Check the evidence.** The [Solana model walkthrough](notebook.md#2-take-a-claim-to-the-checker)
  replays five Lean goals; the [benchmark](https://github.com/Solizardking/Crust/pull/47)
  compares one token-transfer workload, not entire frameworks.

The source is proprietary. Read the [license](LICENSE) before running or
contributing code. Public visibility is not a grant of rights.

## Pick your chain

Coming from **Solana, Bitcoin, Ethereum or Zcash**? [Coming to Crust](docs/COMING-FROM.md)
maps what you already know onto Crust and gets you to a Lean-verified
receipt in about ten minutes. No wallet, RPC or keys needed.

| You write today | Start with | Strongest result today |
|---|---|---|
| Anchor / Pinocchio | `chains/starter/spl_transfer.crust` | Native sBPF token: 880 B transfer at 95 CU; mint/burn at 97/95 CU; all 14 Rootbit finance workloads in one smaller ELF, lower CU on all 140,000 cases |
| Bitcoin Script | `chains/starter/bitcoin_payment.crust` | Kernel-checked value conservation |
| Solidity / Vyper | `chains/starter/eth_owned_counter.crust` | Kernel-checked owner gate and balance conservation |
| Zcash | `chains/starter/sapling_policy.crust` | Fee/value arithmetic and spent-note gate |

## The Crust manifesto

The future of financial software should be inspectable, not a leap of faith.
Crust brings the clarity of a strongly typed, Rust-inspired language together
with formal specifications, explicit trust boundaries, and a Solana-first
execution model.

- **Express the intent.** Write policy and financial logic in native Crust.
- **Make the boundaries explicit.** Distinguish chain identity, units, finality,
  post-quantum authorization, and encryption. Unsupported protections reject;
  they never silently fall back.
- **Check the result.** Produce deterministic artifacts and replayable fixture
  receipts. Generate proof obligations for an independent Lean checker.
- **Keep control local.** The preview requires no wallet, custody, or live
  transaction submission.

Crust is its own language, compiler, and standard library. Lean checks formal
properties; Rattle is a research reference, not the runtime or implementation.

## Quickstart

With authorization under the [repository terms](LICENSE), use Python 3.10+
from the repository root:

```bash
python3 -m compiler check unlock.crust
python3 -m compiler compile unlock.crust --target ir-json --out unlock.ir.json
python3 core.py unlock.crust
python3 -m studio
```

The sample executes against synthetic Solana EdgeNet evidence, accepts an exact
payment, then refuses a replay of that receipt. The Studio prints its local
address, `http://127.0.0.1:8040`.

### A first Crust policy

```text
policy unlock {
  chain solana.edgenet;
  asset sol;
  amount 1000000 lamports;
  recipient quote;
  finality finalized;
  pq_signature none;
  encryption none;
  boundary public_fixture;
  bind request;
}
```

This is native Crust syntax. The policy is a synthetic fixture, not an on-chain program.
Crust also has typed function declarations, checked `u64` arithmetic,
conditionals, matches, and a language-authored standard library. See the
[language guide](docs/language.md).

## One language. Distinct chains.

| Target | Available today | Not implemented |
|---|---|---|
| Solana EdgeNet | Offline execution, receipt reconstruction, replay refusal, read-only genesis probe | sBPF deployment, TxV2 verification, live settlement |
| Bitcoin | UTXO-oriented synthetic interface and depth fixture | Header/UTXO validation and settlement |
| Ethereum | Synthetic finalized-evidence interface | EVM execution and receipt proof verification |
| Zcash | Transparent depth fixture | Sapling viewing keys, shielded notes and proof verification |

These are separate evidence and runtime profiles, not a bridge or a claim
that the four chains share a consensus mechanism.

## The Crust stack

```text
Crust source (.crust)
   |
   +--> Lexer / parser / type checker --> Typed IR --> Python backend
   |
   +--> Fixture runtime --> Deterministic receipt --> Offline reconstruction
   |
   +--> Generated Lean obligations --> Independent kernel replay (separate)

Crust Shield: detached PQ lab + opt-in, read-only EdgeNet identity probe
```

| Component | What it does |
|---|---|
| [Crust Compiler](compiler/) | Parses and type-checks original source; emits IR or Python. |
| [Crust Standard Library](stdlib/) | Typed amount, protection, chain-profile and receipt helpers. |
| [Crust Studio](studio/) | Local editor, four target profiles, trace, IR, receipt and obligation downloads. |
| [Crust Prover](P0.md) | Small abstract Lean receipt/protection models; generated declarations require kernel replay. |
| [Crust Conformance](docs/receipt-conformance.md) | Reconstructs complete fixture receipts and separates proof requests, checker evidence, and anchors. |
| [Crust Shield](DEVELOPER-PREVIEW.md#shield-ml-dsa-44-and-edgenet) | Experimental library-backed ML-DSA-44 detached demo and separate EdgeNet genesis check. |

### Crust Studio

Learn by doing: edit the starter policy, type-check it, switch target profiles,
and compare a correct payment with wrong-amount, wrong-recipient,
wrong-finality, and replay fixtures. Download the resulting fixture record
or generated Lean declarations to inspect them independently.

The Studio is an authorized loopback preview, not a public hosting server.
Its prover console generates obligations; it does not run Lean or label
generated output as a kernel proof.

- [Studio quickstart](docs/PUBLIC-QUICKSTART.md)
- [Developer preview setup](DEVELOPER-PREVIEW.md)

### Crust Shield and EdgeNet

Install the pinned optional dependency in a virtual environment, then run:

```bash
python3 -m pip install -r requirements-pq.txt
python3 shield_edgenet.py demo
python3 shield_edgenet.py probe
```

The demo creates a disposable key and checks a detached synthetic ML-DSA-44
signature. The explicit probe asks the fixed EdgeNet endpoint for its genesis
hash. A matching response is a read-only identity check, not a consensus,
feature-activation, or payment proof. Neither command submits a transaction.
Encrypted payloads and PQ enforcement in live payment policies remain future work.

**PQ Crust:** [offline publisher attestations](docs/pq-artifact.md) and
[detached role-scoped ML-DSA-44 / hybrid signature verification](docs/pq-crust.md).
These are separate from chain-native authorization, encryption, and finality.

**Crust Core / Crust Token:** [compact token balance-cell preview](docs/crust-token.md)
with typed checked transfer arithmetic, explicit classical/hybrid detached
fixture authorization, and a Pinocchio performance roadmap. The [native transfer benchmark](https://github.com/Solizardking/Crust/pull/47)
is local and classical-only. It does not establish live fees, settlement or SPL compatibility.

### Native Solana PDA + CPI probe

[Build and replay the prototype](native/PDA-CPI.md): the Crust CLI emits
a 1,208-byte sBPF v3 caller that derives a canonical PDA and uses it to sign
a local CPI. See the [LiteSVM receipt](native/receipts/pda-cpi-litesvm.json).
This is fixed lowering, not general PDA/CPI syntax or a network deployment.

### Native finance workloads: all 14, measured against Rootbit

All 14 financial workloads in [Rootbit's](https://github.com/SrMessiSOL/rootbit)
benchmark now compile from Crust to **one native sBPF ELF of 10,184 B**, with
no Rootbit code linked. Rootbit's own 14-op build is 10,248 B. Rootbit's own
unmodified Rust harness (LiteSVM 0.18.1) replayed the full official corpus,
140,000 accepted cases, and asserted the full output account on each.
**Crust used fewer compute units on all 140,000 paired cases** (0 ties, 0
losses): 154.41 mean CU vs 237.24, or 34.9% lower.

![140,000 cases, 140,000 wins](marketing/crust-vs-rootbit-140000.webp)

| Workload (opcode) | Crust mean CU | Rootbit v2.5.0 mean CU | Lower by |
| --- | ---: | ---: | ---: |
| Wallet (1) | 57.14 | 112.27 | 49% |
| Claim (2) | 142.32 | 233.63 | 39% |
| Swap, input fee (3) | 218.79 | 416.42 | 47% |
| Swap, output fee (4) | 214.37 | 418.77 | 49% |
| Add Liquidity (5) | 371.55 | 471.80 | 21% |
| Remove Liquidity (6) | 206.03 | 251.88 | 18% |
| Pump Curve (7) | 397 | 465.69 | 15% |
| Fee Schedule (8) | 182.55 | 468.68 | 61% |
| Vesting (9) | 52.57 | 68.01 | 23% |
| Vault Coverage (10) | 50 | 53 | 6% |
| Rent Transition (11) | 60.63 | 73.72 | 18% |
| Compute Budget (12) | 66.38 | 95.21 | 30% |
| Priority Cost (13) | 88 | 120.50 | 27% |
| Block Fit (14) | 54.40 | 71.85 | 24% |

The wide operations use Crust's exact 128-bit `muldiv` and ceiling, with
cheaper exact forms where the bounds allow (10^9 and 10^18 splits, a shared
two-share path, an add-liquidity identity that skips a division). sBPF v3
internal calls share that code across operations, which keeps the full suite
smaller than Rootbit's.

Read these numbers with their scope. This is a development measurement on
the pinned harness, not a leaderboard result. The evidence is differential:
the full corpus, plus a 28,000-case fresh lane with rejections, boundary
values and unknown opcodes (0 mismatches). Run head to head against Rootbit's
own ELF on those fresh inputs, both agree on every output and Crust is cheaper
on every one of the 27,440 paired cases, rejections included
([details](native/FINANCE-FULL.md#head-to-head-on-fresh-inputs)). That is
sampling, so it shows "every case tried", not "every possible input". It is not a formal proof, and
the source profiles are fixed lowerings, not general compilation.

Details, receipts and exact replay commands:
[all 14 in one ELF](native/FINANCE-FULL.md) ([harness receipt](native/receipts/finance-full-14-op.json),
[fresh lane](native/receipts/finance-full-14-op-fresh.json)) ·
earlier partial ports: [six-op](native/FINANCE-PORT.md), [wide muldiv, Claim and Wallet](native/FINANCE-WIDE.md).

### Crust ML: faster than PyTorch, NumPy, Candle and Boros, checked before it runs

![Crust is fastest on all seven Boros CPU workloads on the same machine](marketing/boros/crust-ml-same-machine.webp)

Crust now generates binary64 matrix-product and training kernels for fixed
shapes. Before a kernel is compiled, [`verify/lanes.py`](verify/lanes.py)
proves that every SIMD lane adds its products in the same order as the plain
scalar loop; an edit such as `acc = acc + acc` is rejected with the first
output it breaks. Exact kernels produce output bits identical to the
references Boros recorded for its own run.

On the seven CPU workloads the [Boros](https://github.com/Solizardking/boros)
framework publishes, measured on one machine over 18 rounds
([receipt](ml/receipts/boros-comparison.json)):

| Workload | Crust (µs) | Candle | NumPy | PyTorch | Boros, published |
| --- | ---: | ---: | ---: | ---: | ---: |
| Matrix product 13 × 17 × 11 | **0.26** | 0.91 | 1.23 | 1.75 | 0.30 |
| Matrix product 32 × 32 × 32 | **0.87** | 2.46 | 1.98 | 2.63 | 1.80 |
| Matrix product 64 × 64 × 64 | **6.46** | 14.57 | 7.93 | 8.17 | 14.26 |
| 20 SGD steps, 4 × 3 × 2 | **0.78** | 70.42 | 168.06 | 459.86 | 2.98 |
| 20 SGD steps, 32 × 16 × 8 | **6.82** | 104.10 | 209.71 | 485.82 | 15.13 |
| Reverse mode, 4 × 3 × 2 | **0.83** | 252.22 | n/a | 1557.34 | 11.17 |
| Reverse mode, 32 × 16 × 8 | **12.20** | 338.28 | n/a | 1549.01 | 45.05 |

Against all ten rows of Boros's benchmark table, Crust's bit-exact kernels
are ahead on every one ([graphic](marketing/boros/crust-vs-boros-ten-rows.webp)).

Read with the scope: Boros was not rebuilt here; its figures are its published
medians on an Intel Core i5-14400, and Crust ran on a slower 2.1 GHz Xeon. The
two larger products in the first table use a fused multiply-add lane checked
by tolerance, as the other frameworks are; every other Crust result is
bit-exact. Against Boros, five of the ten Crust results use AVX-512, which the
Boros machine lacks. With AVX2 only, Crust is ahead on all ten rows relative to
the same C and Candle controls, and ahead in raw time on six. Details:
[ml/README.md](ml/README.md).

### Crust Verify: proofs about the shipped bytes

[`verify/sbpf.py`](verify/sbpf.py) executes the finance ELF symbolically, with
all nine instruction words unconstrained, and asks Z3 for any input on which
the program and its specification disagree. For **Block Capacity, Vault
Coverage and every unknown opcode, there is none**: the bytes match the
specification for all 2^576 instruction inputs, not a sample
([receipt](verify/receipts/finance-proofs.json)). The other five six-op
kernels are not yet decided within a ten-minute solver limit and are not
claimed. Flip one comparison in the binary and the prover returns an input the
edited program gets wrong, which the tests replay to confirm. The sBPF model is
checked against LiteSVM; the compiler and compute units are outside the proof.

### Native Solana: what works today

Everything here runs locally with fixture keys. Nothing is deployed.

| Piece | Status | Evidence |
| --- | --- | --- |
| CTC1 token transfer | 880 B sBPF, 95 CU | [Matched replay against Pinocchio](benchmarks/README.md#native-solana-compute); [exact-ELF refinement](docs/ctc1-refinement-plan.md), kernel-checked in Lean by `native/check_ctc1_certificate.sh` |
| CTC1 mint and burn | 97 / 95 CU | [Replay fixtures and model theorems](docs/crust-token-native.md); no exact-ELF proof yet |
| PDA-signed payout vault | Caller signs a CPI into the unchanged transfer program | [Replay with atomic rollback](native/CTC1-VAULT.md) |
| Parameterized vault candidate | Explicit controller, token program and counter addresses; one-time initializer | [12 LiteSVM cases and 5 Lean model theorems](native/CTC1-VAULT.md#parameterized-candidate-still-offline); the emitted caller is not proved |
| TypeScript client | Generated for the CTC1 transfer | [sdk/ctc1](sdk/ctc1/README.md) |
| Finance workloads | All 14 native in one 10,184 B ELF; every corpus and fresh head-to-head case below Rootbit's CU | Table above |
| Finance proofs | Block Capacity, Vault Coverage and unknown opcodes proved for all inputs on the shipped bytes | [Crust Verify](verify/receipts/finance-proofs.json) |

**Devnet is still blocked.** The 880-byte transfer program cannot create or
initialize token cells, so the replays supply them locally. The next steps
are an authorized initializer with supply accounting, then a recheck of the
exact binaries before any rehearsal.

### Solana developer practice lab

Run the [offline practice lab](examples/solana-practice/README.md) to replay the native CTC1 lifecycle, check SDK PDA vectors, test detached ML-DSA-44 artifact verification, and try Crust policies for NFTs, agents, perps and Bunker Mode. Only the token lifecycle runs in LiteSVM; the remaining exercises have separately labeled scopes.

## Verify the preview

```bash
python3 -m unittest -v
python3 -m unittest discover -s conformance/tests -p 'check_*.py' -v
```

The [Preview checks workflow](.github/workflows/preview-check.yml) runs the
offline suite on Python 3.10 and 3.12, target smokes, and the detached Shield
demo. [P0](P0.md) and [P1](P1.md) document separate Lean replay steps. Passing
tests establish their stated fixture and conformance checks, not compiler
correctness, deployed-bytecode equivalence, or production security.

[Run the compiler, prover, and client workflow](docs/verification-workflow.md).

## Crustaceans everywhere

**The shell is stronger together. 🦞** Builders, researchers, designers,
educators and developers across Solana, Bitcoin, Ethereum and Zcash are
welcome to take part in the community.

- [Open an issue](https://github.com/Solizardking/Crust/issues/new/choose) for
  feedback, feature ideas, documentation improvements, non-sensitive bugs,
  or a proposed synthetic test.
- Read the [language guide](docs/language.md) and
  [contribution guide](CONTRIBUTING.md) to find a place to help.
- Request authorization before submitting source changes. Authorized code
  contributors should use focused PRs with tests and a clear statement of what
  was verified and what was not.
- Report sensitive concerns through [the private reporting process](SECURITY.md),
  not a public issue.

We especially welcome proposals for stronger diagnostics, documentation and
accessibility, deterministic fixtures, standard library semantics, chain
evidence profiles, and reviewed proof obligations.

Follow the [community conduct guide](CODE_OF_CONDUCT.md). No production keys,
private witnesses, sensitive evidence, or real transactions belong in examples.

## Name and compatibility

Crust is the language formerly called Dionysus. This preview uses `.crust` source files, the `crust.py` policy compiler, the
`Crust` Lean namespace, and the `crust/*/v1` artifact identifiers. The detached
demo uses a Crust-specific signature domain.

This is an intentional compatibility break from the historical `.dio` and
`dionysus/*` formats. Retain the original revision and checker for historical
records; do not relabel a previous receipt, proof, digest, or signature.
A migration of old artifacts is not implemented.

## License and release status

Copyright © 2026 Solana Clawd. All rights reserved.

This public repository is proprietary, not open source. Public visibility is
not a license grant. Public ideas and feedback are welcome; source use,
modification, distribution, and code contributions remain subject to the
[license](LICENSE) and separate written authorization where required.

The [release checklist](RELEASE-CHECKLIST.md) separates public onboarding from
approved distribution, verified artifacts, and hosted execution. No live
adapters, transaction signing, settlement, custody, or on-chain deployment
are provided by this preview.

<div align="center">

**CRUST 🦞 — Write the logic. Check the evidence.**

</div>
