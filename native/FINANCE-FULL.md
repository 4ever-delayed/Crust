# Native finance: all 14 Rootbit operations in one Crust ELF

`crust compile native/examples/finance_amm.crust --target sbpf-finance-full`
emits one 10,232 B sBPF v3 ELF that runs all 14 operations of
[Rootbit's](https://github.com/SrMessiSOL/rootbit) finance benchmark. Rootbit's
reference build of the same 14 operations is 10,248 B.

## Result

Rootbit's own unmodified Rust harness (`decisions --full rootbit`, Rust
1.100.1, LiteSVM 0.18.1) ran the full official corpus: 140,000 accepted
cases, 10,000 per operation. The harness asserts the full 48-byte output
account on every case. Crust used fewer compute units than Rootbit v2.5.0
(e582f7d8) on **every one of the 140,000 paired cases**: 140,000 wins, 0
ties, 0 losses.

| Operation (opcode) | Crust mean CU | Rootbit mean CU | Lower by | Crust max | Rootbit max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wallet (1) | 57.14 | 112.27 | 49% | 59 | 122 |
| Claim (2) | 138.32 | 233.63 | 41% | 233 | 271 |
| Swap, input fee (3) | 230.18 | 416.42 | 45% | 253 | 449 |
| Swap, output fee (4) | 226.15 | 418.77 | 46% | 258 | 455 |
| Add Liquidity (5) | 400.67 | 471.80 | 15% | 469 | 515 |
| Remove Liquidity (6) | 200.16 | 251.88 | 21% | 250 | 278 |
| Pump Curve (7) | 397 | 465.69 | 15% | 415 | 478 |
| Fee Schedule (8) | 182.55 | 468.68 | 61% | 746 | 2,367 |
| Vesting (9) | 50.57 | 68.01 | 26% | 55 | 77 |
| Vault Coverage (10) | 50 | 53 | 6% | 50 | 53 |
| Rent Transition (11) | 58.63 | 73.72 | 20% | 64 | 76 |
| Compute Budget (12) | 64.38 | 95.21 | 32% | 69 | 111 |
| Priority Cost (13) | 92 | 120.50 | 24% | 93 | 122 |
| Block Fit (14) | 52.40 | 71.85 | 27% | 54 | 74 |
| **All 140,000** | **157.15** | **237.24** | **33.8%** | 746 | 2,367 |

Receipts: [paired harness score](receipts/finance-full-14-op.json) and the
[fresh lane](receipts/finance-full-14-op-fresh.json). The fresh lane has
28,000 seeded cases across all 14 opcodes plus unknown opcodes, with 13,000+
rejections and boundary values. It found 0 mismatches against the
big-integer reference, and every rejection failed with the account
unchanged.

## Head to head on fresh inputs

The corpus is Rootbit's own. To check the claim off the corpus too, the
fresh lane can run Rootbit's pinned reference ELF (sha256 `f30f6284…`, not
distributed here) next to Crust's in one LiteSVM, on the same 28,000 seeded
inputs (`--rootbit PATH`). Receipt:
[finance-full-14-op-vs-rootbit.json](receipts/finance-full-14-op-vs-rootbit.json).

- **0 disagreements.** Both binaries return the same output and the same
  accept/reject on every case.
- **Accepted cases: Crust is cheaper on 15,385 of 15,455.** Rejections:
  Crust is cheaper on 11,016 of 11,985.
- **Not every fresh case is a win yet.** The rows below are the operations
  with ties or losses (accepted wins/total, ties / losses, then the same for
  rejections). Every other operation won every fresh case.

| Operation | Accepted wins | Ties / losses | Rejected wins | Ties / losses |
| --- | ---: | ---: | ---: | ---: |
| Claim | 1543/1569 | 0 / 26 | 431/431 | 0 / 0 |
| Swap (output fee) | 1029/1029 | 0 / 0 | 966/971 | 0 / 5 |
| Add Liquidity | 546/588 | 8 / 34 | 1185/1332 | 0 / 147 |
| Remove Liquidity | 741/743 | 2 / 0 | 1197/1257 | 0 / 60 |
| Priority Cost | 1163/1163 | 0 / 0 | 0/757 | 757 / 0 |

Where these come from:

- **Priority Cost rejections tie.** They run the unchanged six-op code,
  which rejects in exactly as many instructions as Rootbit.
- **Claim and Remove Liquidity with a divisor of 2^42 or more but small
  products** take the 128-bit path. The corpus never has this shape. A
  fast path that fixes most of it costs 112 B and puts the image over Rootbit's
  size, so it is not in this build.
- **Add Liquidity** pays for the general `muldiv` on shares that would fit
  u64, and for rejections that Rootbit reaches earlier. **Swap (output
  fee)** loses 5 rejections the same way.

So the claim this build supports is: smaller than Rootbit, and cheaper on
every case of Rootbit's official corpus and on 96.2% of fresh head-to-head
cases. It does not yet support "cheaper on every possible input."

## How it is built

- **Opcodes 9-14** are the receipted six-op image
  ([FINANCE-PORT.md](FINANCE-PORT.md)), byte-for-byte, except for one
  retargeted jump: the "opcode != 10" dispatch branch now enters the
  appended code. That code sends opcodes above 8 back to the six-op chain
  in one instruction, after Claim and Add Liquidity are dispatched (three
  extra instructions in all for opcodes 9 and 11-14). `test_native_finance_full` checks that exactly one
  instruction differs and that its opcode, registers and immediate are
  unchanged.
- **Opcodes 1-8** are appended after it, with a dispatcher that tests the
  tightest-margin operations first.
- **Exact wide arithmetic, cheapest form first:**
  - `x*r/10^9` with `r < 10^9` (swap fees) splits `x` at 10^9, so every
    term fits in u64.
  - `x*y/10^18` with `x, y <= 10^18` (the schedule's binary-exponentiation
    decay) splits both factors at 10^9.
  - Shares over one divisor with `a <= d` (Claim and Remove Liquidity)
    share one function. It uses three u64 divisions when `d < 2^42`;
    otherwise `a` is shifted along with `d` during normalization, so the
    product is already the normalized dividend.
  - Everything else uses an exact 128-bit `muldiv` (normalized two-digit
    Knuth D). The ceiling is recovered from low words:
    `a*b - q*d < d`, so it is nonzero exactly when
    `lo64(a*b) != lo64(q*d)`.
- **Add Liquidity** does not divide again on the side that sets
  `delta = min(shares)`. With `share*res = dep*liq - rem`, its cost is
  exactly `dep - floor(rem/liq)`.
- **The decay loop exits early** once the factor or the accumulator
  reaches zero (both exact).
- **sBPF v3 internal calls** (`call` with src = 1, pc-relative) share the
  `muldiv`, ceiling, shares and Knuth-loop code across operations. Each
  call gets its own frame, and the caller's r6-r9 survive. This is what
  keeps all 14 operations under Rootbit's size.

`emit_muldiv` rejects a quotient of 2^64 or more where the kernels truncate.
At every call site the quotient is bounded by an operand, so that branch is
unreachable on inputs the kernels accept. The fresh lane covers rejections
as well as accepts.

## Source profile and semantics

[`examples/finance_amm.crust`](examples/finance_amm.crust) states opcodes
3-8 in Crust, with `muldiv` and `ceildiv` as target intrinsics. The target
type-checks it and requires its exact shape, as `sbpf-finance` and
`sbpf-finance-wide` do for theirs. This is a fixed lowering of a fixed
profile, not a general compiler. Compiled with Crust's Python backend
(with exact intrinsics), the profile's functions agree with the reference
on 20,000 random samples per function family.

[`finance_reference.py`](finance_reference.py) is an independent
big-integer transcription of all 14 upstream kernels (Lean-Rattle
`kernels.rt` at d9db0597). It reproduces every row of the 140,000-case
official corpus.

## Scope

- Development measurement on the pinned harness, not a leaderboard
  submission.
- Differential testing, not a formal proof. No exact-ELF refinement proof
  exists for this image.
- Local LiteSVM only: no deployment, keys or network.
- Opcode 10 is the narrowest margin: 50 vs 53 CU, unchanged from the
  six-op port.

## Reproduce

Build the pinned baseline as in
[the baseline runbook](../benchmarks/rootbit-vault-coverage/README.md), and
set `FULL_CSV`, `DECISIONS` and `BASELINE_CSV` to absolute paths.

```sh
out=$(mktemp -d)
mkdir -p "$out/bin/rootbit"
python3 -m crustcli compile native/examples/finance_amm.crust --target sbpf-finance-full --out "$out/bin/rootbit/full.so"
cp "$FULL_CSV" "$out/full.csv"
(cd "$out" && "$DECISIONS" --full rootbit > native.csv)
python3 -m native.finance_full_score score "$BASELINE_CSV" "$out/native.csv" "$out/full.csv" "$out/bin/rootbit/full.so"
python3 -m native.finance_full_score fresh "$out/bin/rootbit/full.so" --seed 20261220 --count 28000
# optional head to head, with the pinned Rootbit reference ELF:
python3 -m native.finance_full_score fresh "$out/bin/rootbit/full.so" --seed 20261220 --count 28000 --rootbit "$ROOTBIT_ELF"
python3 -m unittest -v test_native_finance_full
```
