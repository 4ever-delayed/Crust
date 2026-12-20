# Native finance: all 14 Rootbit operations in one Crust ELF

`crust compile native/examples/finance_amm.crust --target sbpf-finance-full`
emits one 10,200 B sBPF v3 ELF that runs all 14 operations of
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
| Wallet (1) | 58.14 | 112.27 | 48% | 60 | 122 |
| Claim (2) | 150.32 | 233.63 | 36% | 248 | 271 |
| Swap, input fee (3) | 260.18 | 416.42 | 38% | 283 | 449 |
| Swap, output fee (4) | 259.15 | 418.77 | 38% | 291 | 455 |
| Add Liquidity (5) | 400.67 | 471.80 | 15% | 469 | 515 |
| Remove Liquidity (6) | 209.03 | 251.88 | 17% | 259 | 278 |
| Pump Curve (7) | 403.00 | 465.69 | 13% | 421 | 478 |
| Fee Schedule (8) | 177.06 | 468.68 | 62% | 700 | 2,367 |
| Vesting (9) | 48.57 | 68.01 | 29% | 53 | 77 |
| Vault Coverage (10) | 50 | 53 | 6% | 50 | 53 |
| Rent Transition (11) | 56.63 | 73.72 | 23% | 62 | 76 |
| Compute Budget (12) | 62.38 | 95.21 | 34% | 67 | 111 |
| Priority Cost (13) | 90 | 120.5 | 25% | 91 | 122 |
| Block Fit (14) | 50.40 | 71.85 | 30% | 52 | 74 |
| **All 140,000** | **162.54** | **237.24** | **31.5%** | 700 | 2,367 |

Receipts: [paired harness score](receipts/finance-full-14-op.json) and the
[fresh lane](receipts/finance-full-14-op-fresh.json). The fresh lane has
28,000 seeded cases across all 14 opcodes plus unknown opcodes, with 13,000+
rejections and boundary values. It found 0 mismatches against the
big-integer reference, and every rejection failed with the account
unchanged.

## How it is built

- **Opcodes 9-14** are the receipted six-op image
  ([FINANCE-PORT.md](FINANCE-PORT.md)), byte-for-byte, except for one
  retargeted jump: the "opcode != 10" dispatch branch now enters the
  appended code. That code sends opcodes above 8 back to the six-op chain
  in two instructions. `test_native_finance_full` checks that exactly one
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
python3 -m unittest -v test_native_finance_full
```
