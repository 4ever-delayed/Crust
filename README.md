<p align="center">
  <img src="docs/assets/crust-hero.svg" alt="Crust: a .crust spec flows through Lean 4 into sBPF v3, an IDL, and generated clients" width="100%">
</p>

<p align="center">
  <a href="README.md"><strong>English</strong></a>
  · <a href="README.de.md">Deutsch</a>
  · <a href="GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="docs/i18n/README.es.md">Español</a>
  · <a href="docs/i18n/README.fr.md">Français</a>
  · <a href="docs/i18n/README.zh-CN.md">中文</a>
  · <a href="docs/i18n/README.ja.md">日本語</a>
  · <a href="docs/i18n/README.ko.md">한국어</a>
</p>

> **Crust is a formally verified Solana sBPF v3 toolchain** — write program specs once, prove them in Lean 4, and emit sBPF v3 binaries, Anchor/Codama IDLs, and Rust/TypeScript clients.

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

<p align="center">
  <a href="#crust-for-solanasvm-developers">Quickstart</a>
  · <a href="#specs-in-crust">Specs</a>
  · <a href="#lean-4-proofs">Proofs</a>
  · <a href="#verified-benchmarks">Benchmarks</a>
  · <a href="#repository-map">Repo map</a>
  · <a href="docs/INDEX.md">Docs</a>
</p>

Developer preview. Proprietary software: public visibility is not a license grant. Read the [license](LICENSE) before running or contributing code.

Proofs, receipts, and LiteSVM measurements are separate claims. A kernel check is evidence about the model it names. A `crust bench` receipt is a local replay on synthetic inputs. Nothing in this repository is deployed, and none of these figures is a fee, an audit, or a leaderboard result.

<p align="center">
  <img src="docs/assets/crust-pipeline.svg" alt="Toolchain stages: spec, prove, verify, sBPF v3, IDL, clients, bench" width="100%">
</p>

## Crust for Solana/SVM developers

`./crust` is the toolchain client in this checkout. `python3 -m crustcli` is the same entry point. Python 3.10+ from the repository root. Lean commands need the pinned Lean 4.36.0 toolchain (`lean-toolchain`). LiteSVM commands need solders 0.29.0:

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

Prove the x402 settlement spec, then re-check the committed receipt:

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

Import an IDL, export Anchor 0.30+ and Codama, and generate clients. `client-gen` writes typed Rust, a `#![no_std]` CPI helper, and TypeScript. The clients pack instruction bytes and account metas. They do not sign, open RPC, or submit transactions.

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

Compile the draft AMM, profile the ELF, and replay both bench demos in LiteSVM:

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

`idl-import` (alias `anchor-skeleton`) accepts Anchor IDL and writes a Crust skeleton plus an ABI manifest. `idl-export` reads `crust/anchor-abi/v1`, an Anchor IDL, or Rootbit `rootbit-abi-1`. Guides: [anchor IDL](docs/anchor-idl.md), [client generation](docs/client-gen.md), [bench](docs/crust-bench.md), [cu-report](docs/cu-report.md), [x402 settlement](docs/x402-settlement.md), [toolchain](docs/crust-toolchain.md).

## Specs in `.crust`

The x402 spec states the admission predicates for escrow create, release, refund, and exact payment. Obligations are Lean statements about those predicates. The file on `main` is [`chains/demos/x402_settlement.crust`](chains/demos/x402_settlement.crust). It declares 19 obligations. The helpers and the conservation pair:

```crust
// Crust chain spec: hardened x402 A2A escrow and exact-payment settlement.
//
// The helpers are the admission predicates for create / release / refund /
// record. Obligations are statements about those predicates in the Lean
// model emitted by `crust prove`. They are model-level: they do not prove
// a deployed program, a facilitator, or a live payment.
spec x402_settlement {
  chain solana;

  fn conserveSplit(recipient: u64, fee: u64, escrow: u64) -> bool {
    recipient + fee == escrow
  }

  fn admitRelease(pending: bool, callerIsSender: bool, callerIsArbiter: bool,
                  recipientOwnerOk: bool, nonceFresh: bool, beforeExpiry: bool) -> bool {
    pending && (callerIsSender || callerIsArbiter) && recipientOwnerOk && nonceFresh && beforeExpiry
  }

  fn admitRefund(pending: bool, expired: bool, refundToSender: bool) -> bool {
    pending && expired && refundToSender
  }

  fn exactBind(paid: u64, required: u64, mintOk: bool, payToOk: bool, nonceFresh: bool) -> bool {
    required > 0 && paid == required && mintOk && payToOk && nonceFresh
  }

  fn admitCreate(amount: u64, expiresAt: u64, now: u64, nonceFresh: bool) -> bool {
    amount > 0 && expiresAt > now && nonceFresh
  }

  obligation conservation_holds {
    statement: "∀ (recipient fee escrow : Nat), conserveSplit recipient fee escrow = true → recipient + fee = escrow";
    proof: "by intro recipient fee escrow h; simp [conserveSplit] at h; exact h";
  }

  obligation conservation_rejects_mismatch {
    statement: "∀ (recipient fee escrow : Nat), recipient + fee ≠ escrow → conserveSplit recipient fee escrow = false";
    proof: "by intro recipient fee escrow h; simp [conserveSplit, h]";
  }
```

USDC checkout is the same shape at a smaller scale, in [`chains/demos/usdc_checkout.crust`](chains/demos/usdc_checkout.crust):

```crust
spec usdc_checkout {
  chain solana;
  fn fulfill(finalized: bool, mintOk: bool, merchantOk: bool, referenceOk: bool,
             paid: u64, due: u64) -> bool {
    finalized && mintOk && merchantOk && referenceOk && due > 0 && paid == due
  }
  obligation wrong_mint_denied {
    statement: "∀ (f m r : Bool) (paid due : Nat), fulfill f false m r paid due = false";
    proof: "by intros; simp [fulfill]";
  }
  obligation quote_match {
    statement: "∀ (paid due : Nat), fulfill true true true true paid due = true → paid = due";
    proof: "by intro paid due h; simp [fulfill] at h; exact h.2";
  }
```

The same file also states `one_usdc_fixture`, an exact paid-due match.

The draft AMM image is lowered from [`native/examples/draft_amm.crust`](native/examples/draft_amm.crust). Swap semantics come from this source. The ABI, discriminators, and error codes stay fixed in the sBPF adapter. The fee is the 0.3% input fee floored by `muldiv` in `net_in`, the next function in that file. See [native/DRAFT-AMM.md](native/DRAFT-AMM.md).

```crust
// 0tx 24-byte pool and instruction ABI. Arithmetic failures map to 6002.
// The backend manages account shape, discriminators, and atomic writes.
fn init_error(kind: u64, x: u64, y: u64) -> u64 {
    if kind != 0 { 2013 } else { if x == 0 || y == 0 { 6001 } else { 0 } }
}
fn init_kind(x: u64, y: u64) -> u64 { 13577703138238765809 }
fn init_x(x: u64, y: u64) -> u64 { x }
fn init_y(x: u64, y: u64) -> u64 { y }
```

`net_in` is the next function in the file.

```crust
fn quote(reserve_in: u64, reserve_out: u64, amount: u64) -> u64 {
    let net = net_in(amount);
    muldiv(net, reserve_out, reserve_in + net)
}
fn swap_pre_error(kind: u64, amount: u64) -> u64 {
    if kind != 13577703138238765809 { 6002 } else { if amount == 0 { 6001 } else { 0 } }
}
fn swap_quote_error(q: u64, reserve_out: u64, minimum: u64) -> u64 {
    if q == 0 || q >= reserve_out { 6002 } else { if q < minimum { 6000 } else { 0 } }
}
fn next_in(reserve_in: u64, amount: u64) -> u64 { reserve_in + amount }
fn next_out(reserve_out: u64, q: u64) -> u64 { reserve_out - q }
```

Schedule B is the Curve v2 fee kernel in [`native/examples/schedule_b.crust`](native/examples/schedule_b.crust). `test_schedule_b.py` checks `floor(G * 100 / 10_000)`, `floor(G * 50 / 10_000)`, and `protocol = total - creator`, including `G = 2^64 - 1`.

```crust
// lean.trading Curve v2 Schedule B fee kernel.
// total = floor(G * 100 / 10000), creator = floor(G * 50 / 10000),  // pragma: allowlist secret
// protocol = total - creator. Local fixture only. Do not deploy.
fn total(g: u64) -> u64 { muldiv(g, 100, 10000) }  // pragma: allowlist secret
fn creator(g: u64) -> u64 { muldiv(g, 50, 10000) }  // pragma: allowlist secret
fn protocol(g: u64) -> u64 { total(g) - creator(g) }
```

## Lean 4 proofs

[`native/X402Settlement.lean`](native/X402Settlement.lean) is a standalone state machine: checked `u64` bounds, a single-use nonce ledger, and fail-closed transitions for `createEscrow`, `releaseEscrow`, `refundEscrow`, and `recordPayment`. The file contains 26 theorems and no `sorry`. It does not verify signatures, talk to a facilitator, or describe a deployed program.

Conservation, from the checked fee through release:

```lean
/-- Checked fee: `amount * feeBps` must fit in `u64`, then floor-divide by 10_000. -/
def checkedFee (amount feeBps : Nat) : Option Nat :=
  if 0 < amount ∧ amount < U64_BOUND ∧ feeBps ≤ FEE_BPS_MAX ∧
      amount * feeBps < U64_BOUND then
    some ((amount * feeBps) / FEE_BPS_MAX)
  else none

/-- Split escrow into recipient proceeds and fee. Fails closed on overflow. -/
def split (amount feeBps : Nat) : Option (Nat × Nat) :=
  match checkedFee amount feeBps with
  | none => none
  | some fee =>
    if fee ≤ amount ∧ (amount - fee) + fee = amount then
      some (amount - fee, fee)
    else none

def createEscrow (sender recipient arbiter mint amount feeBps nonce signatureHash
    expiresAt now : Nat) (ledger : Ledger) : Option (Escrow × Ledger) :=
  if sender ≠ 0 ∧ recipient ≠ 0 ∧ mint ≠ 0 ∧ 0 < amount ∧ amount < U64_BOUND ∧
      feeBps ≤ FEE_BPS_MAX ∧ now < expiresAt ∧ unused ledger nonce signatureHash = true then
    some ({ sender, recipient, arbiter, mint, amount, feeBps, nonce, signatureHash,
            status := PENDING, expiresAt }, ledger)
  else none

def releaseEscrow (escrow : Escrow) (caller recipientOwner mint now : Nat)
    (ledger : Ledger) : Option (Escrow × Nat × Nat × Ledger) :=
  if escrow.status = PENDING ∧ now < escrow.expiresAt ∧
      (caller = escrow.sender ∨ caller = escrow.arbiter) ∧
      recipientOwner = escrow.recipient ∧ mint = escrow.mint ∧
      unused ledger escrow.nonce escrow.signatureHash = true then
    match split escrow.amount escrow.feeBps with
    | none => none
    | some (recipientAmount, feeAmount) =>
      some ({ escrow with status := RELEASED }, recipientAmount, feeAmount,
            consume ledger escrow.nonce escrow.signatureHash)
  else none

def refundEscrow (escrow : Escrow) (caller refundTo now : Nat) : Option Escrow :=
  if escrow.status = PENDING ∧ escrow.expiresAt ≤ now ∧
      refundTo = escrow.sender ∧ caller = escrow.sender then
    some { escrow with status := REFUNDED }
  else none

def recordPayment (payment : Payment) (ledger : Ledger) : Option Ledger :=
  if 0 < payment.required ∧ payment.paid = payment.required ∧
      payment.mint = payment.requiredMint ∧ payment.payTo = payment.requiredPayTo ∧
      unused ledger payment.nonce payment.signatureHash = true then
    some (consume ledger payment.nonce payment.signatureHash)
  else none

/-! ## Conservation -/

theorem fee_le_amount (amount feeBps fee : Nat)
    (h : checkedFee amount feeBps = some fee) : fee ≤ amount := by
  unfold checkedFee at h
  split at h
  · next hg =>
    cases h
    have hbps : feeBps ≤ FEE_BPS_MAX := hg.2.2.1
    have hdiv : (amount * feeBps) / FEE_BPS_MAX ≤ (amount * FEE_BPS_MAX) / FEE_BPS_MAX :=
      Nat.div_le_div_right (Nat.mul_le_mul_left amount hbps)
    have hsimp : (amount * FEE_BPS_MAX) / FEE_BPS_MAX = amount :=
      Nat.mul_div_cancel amount (by decide : 0 < FEE_BPS_MAX)
    exact Nat.le_trans hdiv (Nat.le_of_eq hsimp)
  · contradiction

theorem split_conserves (amount feeBps recipient fee : Nat)
    (h : split amount feeBps = some (recipient, fee)) :
    recipient + fee = amount ∧ fee ≤ amount := by
  unfold split at h
  cases hf : checkedFee amount feeBps with
  | none => simp [hf] at h
  | some fee' =>
    simp [hf] at h
    by_cases hg : fee' ≤ amount ∧ (amount - fee') + fee' = amount
    · simp [hg] at h
      rcases h with ⟨hr, hfee⟩
      subst hr hfee
      exact ⟨hg.2, fee_le_amount amount feeBps fee' hf⟩
    · simp [hg] at h

theorem release_conserves (escrow : Escrow) (caller recipientOwner mint now : Nat)
    (ledger : Ledger) (released : Escrow) (recipientAmount feeAmount : Nat)
    (ledger' : Ledger)
    (h : releaseEscrow escrow caller recipientOwner mint now ledger =
      some (released, recipientAmount, feeAmount, ledger')) :
    recipientAmount + feeAmount = escrow.amount := by
  unfold releaseEscrow at h
  split at h
  · cases hs : split escrow.amount escrow.feeBps with
    | none => simp [hs] at h
    | some pair =>
      simp [hs] at h
      rcases h with ⟨_, hr, hf, _⟩
      rw [← hr, ← hf]
      exact (split_conserves escrow.amount escrow.feeBps pair.1 pair.2 hs).1
  · contradiction
```

`crust prove` on the `.crust` spec discharges a different artifact: the 19 obligations embedded in the spec, checked by Lean 4.36.0. The committed receipt is [`chains/demos/receipts/x402_settlement.receipt.json`](chains/demos/receipts/x402_settlement.receipt.json).

| Field | Value |
| --- | --- |
| Schema | `crust/verification-receipt/v1` |
| Verdict | `proved` |
| Obligations | **19 / 19** proved, 0 failed, 0 not attempted |
| Fidelity | `model-level` |
| Checker | Lean 4.36.0 |
| Axiom set across all 19 | `propext`, `Classical.choice`, `Quot.sound` |
| Source SHA-256 | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

Four of the 19 proofs (`timeout_refund_allowed`, `authorized_release_allowed`, `arbiter_release_allowed`, `matching_payment_admitted`) record an empty axiom list. The other fifteen use only the three axioms above. `crust verify` recompiles the embedded source and re-runs the kernel.

The draft AMM swap model is separate: [`native/DraftAmm.lean`](native/DraftAmm.lean), checked with `lean -DwarningAsError=true native/DraftAmm.lean`. That file is the swap invariant model. It is not a proof of the emitted ELF bytes.

## Verified benchmarks

<p align="center">
  <img src="docs/assets/crust-benchmarks.svg" alt="Mean CU by pool size: Crust main below Rootbit 3.5 on all eight sizes, with zero losses" width="100%">
</p>

Numbers below were checked against `main` before they were written here.

- The 802-swap aggregate, ELF size, and SHA-256 are the committed receipt [`native/receipts/draft-amm-802.json`](native/receipts/draft-amm-802.json).
- `cu-report` on the current `sbpf-draft-amm` image (`compiler/sbpf_draft_amm.py` compiling [`native/examples/draft_amm.crust`](native/examples/draft_amm.crust)) reproduces that hash: **4,744 bytes**, SHA-256 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`, **570 instructions**, **0 stack accesses** (`r10` spills), 0 calls, 34 div/mod sites, sBPF version 3.
- Init CU and the 12-swap total were remeasured on that same image with solders 0.29.0 LiteSVM, using the pinned [0sumTX `pool-sizes.csv`](https://github.com/0sumTX/rootbit-amm-replay/blob/443a66affb037ba8a357e188c9227373f999d4f2/results/pool-sizes.csv) (SHA-256 `40485a1682336b670f146a7f7a2799d0cbf75b9a9ea56c514036e21c8bc1c869`) and the same init/swap path as [`benchmarks/draft-amm-802/replay.py`](benchmarks/draft-amm-802/replay.py).

| Metric | Measured |
| --- | --- |
| Losses across 802 swaps | **0** |
| 50B / 500B / 5T W/T/L vs Rootbit 3.5 | **100/0/0**, **91/9/0**, **80/20/0** |
| ELF | **4,744 B**, 570 instructions, 0 stack accesses |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| Init | **37 CU** |
| 50B swaps 1, 3, 9, 13, 31, 41, 63, 69, 73, 89, 97, 99 | 168, 168, 169, 168, 169, 169, 168, 168, 168, 168, 168, 168 — **2,019 CU** |

Crust CU is local solders 0.29.0. Rootbit CU is the `rootbit_cu` column of that CSV (Rootbit v3.5 candidate, default build, LiteSVM 0.13.1). This replay does not load a Rootbit ELF. W/T/L is per swap. Ties on 500B and 5T are equal CU, not losses. All 802 swaps matched the expected pool state (`swaps_passed: 802`, `all_pass: true`).

| Pool (each side) | Crust #112 mean | Rootbit 3.5 mean | Crust main mean | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

Boundary swaps from the same receipt. X starts at 5,000,000,000. Amount in is 454,805,675. Minimum out is 357,116,778.

| Starting Y | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

The in-repo 100-swap fixture at 500K reports mean **73.0 CU** on the same 4,744-byte ELF ([`native/receipts/draft-amm-replay.json`](native/receipts/draft-amm-replay.json)). Reproduce the 802-swap run from [benchmarks/draft-amm-802](benchmarks/draft-amm-802/README.md). Static charts: [benchmarks/graphics/draft-amm](benchmarks/graphics/draft-amm/).

### `crust bench` on this tree

`./crust bench draft-amm` and `./crust bench schedule-b` replay the current ELFs in solders 0.29.0 LiteSVM and write a `crust/bench-receipt/v1` receipt. Re-run on this checkout (same ELF hashes as above for draft-amm):

| Demo | ELF | Instructions | Accepted CU (mean / min / max) | Rejected CU (mean / min / max) | Pass |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

Draft AMM SHA-256 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`. Schedule B SHA-256 `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`. The draft-amm bench cites [`native/receipts/draft-amm-802.json`](native/receipts/draft-amm-802.json) as an external receipt and does not re-run Rootbit. The accepted minimum of 37 CU is the init. Schedule B's rejection is the unknown-discriminator case; the 19 accepted rows are the gross fixtures in `native/schedule_b_replay.py`.

### What landed in #124–#127

| PR | What `main` contains |
| --- | --- |
| [#124](https://github.com/Solizardking/Crust/pull/124) | Draft AMM sBPF v3 codegen: the 4,744 B / 570-instruction image above, 0 stack accesses, 0 losses on the 802-swap receipt |
| [#125](https://github.com/Solizardking/Crust/pull/125) | `idl-export` (Anchor 0.30+ and Codama), `client-gen`, and `crust bench` |
| [#126](https://github.com/Solizardking/Crust/pull/126) | `rootbit-abi-1` bridge into those clients, and join-aware sBPF peepholes in `crust rootbit-peep` |
| [#127](https://github.com/Solizardking/Crust/pull/127) | x402 settlement spec, Lean model, receipt, ABI, and generated clients |

`crust rootbit-peep` reports or applies conservative rewrites, including a store/reload whose join target has the same slot holder on every incoming edge. When predecessors disagree, the finding stays held and lists the predecessor PCs. Applied rewrites set `proof_recheck_required`. The bridge and the peephole rules are documented in [docs/rootbit-bridge.md](docs/rootbit-bridge.md).

## Repository map

<details>
<summary>SDK outputs, native evidence, and guides</summary>

| Path | What it is |
| --- | --- |
| [`sdk/x402-settlement/`](sdk/x402-settlement/) | ABI, Anchor IDL, Codama root, and generated clients for the x402 spec |
| [`sdk/x402-settlement/abi.json`](sdk/x402-settlement/abi.json) | `crust/anchor-abi/v1` manifest |
| [`sdk/x402-settlement/x402_settlement.idl.json`](sdk/x402-settlement/x402_settlement.idl.json) | Anchor 0.30+ IDL. Program address is the system-program placeholder |
| [`sdk/x402-settlement/x402_settlement.codama.json`](sdk/x402-settlement/x402_settlement.codama.json) | Codama `rootNode` |
| [`sdk/x402-settlement/clients/rust/`](sdk/x402-settlement/clients/rust/) | Typed Rust client |
| [`sdk/x402-settlement/clients/cpi/`](sdk/x402-settlement/clients/cpi/) | `#![no_std]` CPI helper |
| [`sdk/x402-settlement/clients/ts/`](sdk/x402-settlement/clients/ts/) | TypeScript encoder (`u64` as `bigint`) |
| [`sdk/ctc1/`](sdk/ctc1/) | TypeScript client for the CTC1 transfer |
| [`sdk/ctc1-rs/`](sdk/ctc1-rs/) | Rust client and LiteSVM fixtures for CTC1 |
| [`fixtures/anchor/`](fixtures/anchor/) | Anchor fixtures: draft AMM, Schedule B, x402 settlement |
| [`fixtures/rootbit/decisions.abi.json`](fixtures/rootbit/decisions.abi.json) | Rootbit `rootbit-abi-1` finance fixture |
| [`chains/demos/`](chains/demos/) | Chain specs, including x402 settlement and USDC checkout |
| [`native/examples/`](native/examples/) | Sources the sBPF targets lower, including draft AMM and Schedule B |
| [`native/receipts/`](native/receipts/) | Committed LiteSVM receipts |
| [`docs/INDEX.md`](docs/INDEX.md) | Full documentation index |
| [`CRUST.md`](CRUST.md) | Agent onboarding runbook |

The Rust client header, generated and committed:

```rust
//! Typed client generated from crust/anchor-abi/v1.
//! Encoding matches the Anchor discriminator and Borsh layout.
//! This crate does not sign, talk to RPC, or deploy.

pub mod cpi;

pub use cpi::AccountMeta;

pub const PROGRAM_NAME: &str = "x402_settlement";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Instruction {
    pub program_id: [u8; 32],
    pub accounts: Vec<AccountMeta>,
    pub data: Vec<u8>,
}
```

The CPI crate opens with `#![no_std]` in [`sdk/x402-settlement/clients/cpi/src/lib.rs`](sdk/x402-settlement/clients/cpi/src/lib.rs).

</details>

<details>
<summary>Other committed measurements</summary>

These are separate workloads. Do not mix their CU with the draft AMM table.

| Measurement | Committed result | Where |
| --- | --- | --- |
| 14 finance workloads, one sBPF ELF | 10,184 B vs Rootbit v2.5.0 at 10,248 B. Aggregate mean CU **154.4093** vs **237.2446**. **140,000** wins, 0 ties, 0 losses, on Rootbit commit `e582f7d8cfd868076718add547b241a0d04b6fce` | [`native/receipts/finance-full-14-op.json`](native/receipts/finance-full-14-op.json), [native/FINANCE-FULL.md](native/FINANCE-FULL.md) |
| CTC1 token transfer vs Pinocchio 0.10.2 | Crust fixed lowering **880 B**, accept CU **95** | [benchmarks/ctc1-pinocchio](benchmarks/ctc1-pinocchio/README.md) |
| Checked 5-term dot product | Instruction-floor lowering, 664 B ELF | [docs/dot-product-cu.md](docs/dot-product-cu.md) |
| Shipped-byte proofs | Block Capacity, Vault Coverage, and unknown opcodes | [`verify/receipts/finance-proofs.json`](verify/receipts/finance-proofs.json) |
| Crust ML | Same-machine CPU kernels versus the published Boros table | [ml/README.md](ml/README.md) |

Rootbit v2.5.0 is the finance comparison above. Later Rootbit builds are smaller. This repository does not claim a measurement against those later builds. The draft AMM table is the v3.5 candidate CSV, which is a different kernel and a different VM.

</details>

<details>
<summary>Five chain models and native targets</summary>

One language, a separate Lean execution model per chain. The models share no consensus assumptions. Chain specs produce model-level packages. Native Solana targets emit sBPF only for the source shapes they accept.

| You write today | Start with | Strongest result today |
| --- | --- | --- |
| Anchor / Pinocchio | [`chains/starter/spl_transfer.crust`](chains/starter/spl_transfer.crust) | Native sBPF transfer, 880 B at 95 CU, plus the fixed finance lowering |
| Bitcoin Script | [`chains/starter/bitcoin_payment.crust`](chains/starter/bitcoin_payment.crust) | Kernel-checked value conservation |
| Solidity / Vyper | [`chains/starter/eth_owned_counter.crust`](chains/starter/eth_owned_counter.crust) | Kernel-checked owner gate and balance conservation |
| Zcash | [`chains/starter/sapling_policy.crust`](chains/starter/sapling_policy.crust) | Fee and value arithmetic, spent-note gate |
| Cardano | [`chains/examples/cardano_spend.crust`](chains/examples/cardano_spend.crust) | Kernel-checked eUTXO spend model |

List native targets:

```bash
./crust build --list-targets
./crust templates
```

Coming from another chain: [docs/COMING-FROM.md](docs/COMING-FROM.md). Omnichain routing, offline and model-level: [docs/omnichain-messaging.md](docs/omnichain-messaging.md).

</details>

## CI workflows

<a id="ci-workflows"></a>

Badges report the latest GitHub Actions result for each workflow file. Path-filtered jobs stay idle until a matching change lands. A green run covers the checks named in that workflow.

| Workflow | Status |
| --- | --- |
| Preview checks | [![Preview checks](https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml) |
| x402 settlement | [![x402 settlement](https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml) |
| CTC1 Rust developer preview | [![CTC1 Rust developer preview](https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml) |
| Native performance preview | [![Native performance preview](https://github.com/Solizardking/Crust/actions/workflows/native-performance.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/native-performance.yml) |
| Finance regression | [![Finance regression](https://github.com/Solizardking/Crust/actions/workflows/finance-regression.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/finance-regression.yml) |
| Solana readiness | [![Solana readiness](https://github.com/Solizardking/Crust/actions/workflows/solana-readiness.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/solana-readiness.yml) |

The full workflow list, including Agave canaries, workbench, release preview, and dispatch-only jobs, is in [docs/INDEX.md](docs/INDEX.md).

Run the offline suite locally:

```bash
python3 -m unittest -q
python3 -m unittest discover -s conformance/tests -p 'check_*.py' -q
```

Passing tests establish their stated fixture and conformance checks.

## License and status

Copyright © 2026 Solana Clawd. All rights reserved.

This public repository is proprietary, not open source. Public ideas and feedback are welcome. Source use, modification, distribution, and code contributions remain subject to the [license](LICENSE) and separate written authorization where required.

No live adapters, transaction signing, settlement, custody, or on-chain deployment are provided by this preview. Report sensitive concerns through [SECURITY.md](SECURITY.md). Community conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Contribution rules: [CONTRIBUTING.md](CONTRIBUTING.md).

<p align="center"><strong>CRUST — Write the spec. Check the evidence.</strong></p>
