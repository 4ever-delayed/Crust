# Wide muldiv and native Claim (opcode 2), isolated lane

`compiler/sbpf_finance_wide.py` adds exact `floor(a * b / d)` over a 128-bit
product and a one-op Claim image on the finance ABI (one writable,
program-owned 48-byte output account; 80-byte instruction data). It does not
touch `sbpf_finance.py`; wiring Claim into the shared dispatcher is
integration work for the primary lane.

| Claim, 10,000 accepted fixtures | Crust isolated ELF | Full Rootbit v2.5.0 |
| --- | ---: | ---: |
| Mean CU | 134.8227 | 233.6341 |
| p95 / max CU | 204 / 229 | 262 / 271 |
| `raised < 2^42` (5,000) mean | 80 | 226.491 |
| `raised >= 2^42` (5,000) mean | 189.6454 | 240.7772 |
| ELF size | 2,288 B (one op) | 10,248 B (14 ops) |

All 10,000 pairs used fewer CU; the unmodified Rust harness asserted the
full output account on each. This is an isolated one-op ELF against the
full 14-op baseline: a development measurement, not a ranking, and the CU
will change once Claim sits behind the shared dispatcher. No Lean kernel
check was run for this lane; the evidence is differential testing.

Receipts: [Rust harness](receipts/finance-wide-claim.json),
[fresh seeded lane with rejections](receipts/finance-wide-claim-fresh.json)
(40,000 cases, 13,063 rejections, 0 mismatches, account unchanged on reject).

## Helper interface

`emit_muldiv(asm, reject, slot=-8)`: general helper, inlined.

- In: `r6 = a`, `r7 = b`, `r8 = d`. Out: `r6 = floor(a*b/d)`; falls through.
- Rejects by jumping to `reject` (no writes made by the helper) when
  `d == 0` or the quotient exceeds u64. A wide product with a u64 quotient
  is accepted.
- Clobbers `r0`, `r2`-`r9` and the stack word at `r10+slot`. Preserves `r1`.
- No relocations, syscalls, or calls. sBPF v3 subset only: no `lddw`, PQR,
  or `sub imm`. The only loop is the Knuth digit correction (at most two
  rounds per digit).

Claim uses two specializations, both guarded so behavior is identical for
every u64 input:

- `raised < 2^42`: three u64 divisions per share over 21-bit chunks of
  `paid` (valid because `paid <= raised`).
- otherwise: `paid` is shifted with `raised` during normalization, so the
  product is already the normalized dividend and the overflow guard is
  unreachable. Both shares reuse the normalization and limbs.

Source profile: `native/examples/finance_wide.crust`. `muldiv` is a target
intrinsic there; making it a first-class Crust builtin (type checker,
interpreter, Lean codegen) is a shared change and is not included.

## Reproduce

Build the pinned baseline as in
[the baseline runbook](../benchmarks/rootbit-vault-coverage/README.md)
(Rootbit e582f7d8, Lean-Rattle d9db0597, Rust 1.100.1). Set `FULL_CSV`,
`DECISIONS` and `BASELINE_CSV` to absolute paths.

```sh
out=$(mktemp -d)
mkdir -p "$out/bin/rootbit"
python3 -c "import sys; from compiler.sbpf_finance_wide import compile_finance_wide as c; open(sys.argv[2],'wb').write(c(open(sys.argv[1]).read()))" native/examples/finance_wide.crust "$out/bin/rootbit/full.so"
awk -F, '$2==2' "$FULL_CSV" > "$out/full.csv"
(cd "$out" && "$DECISIONS" --full rootbit > native.csv)
python3 -m native.finance_wide_score score "$BASELINE_CSV" "$out/native.csv" "$out/full.csv" "$out/bin/rootbit/full.so"
python3 -m native.finance_wide_score fresh "$out/bin/rootbit/full.so" --seed 20261220 --count 40000
python3 -m unittest -v test_native_finance_wide
```
