# Native finance port: 2 of 14 operations

`sbpf-finance` checks a Crust source module and emits a self-contained ELF.
It links no Rootbit bytes. Opcode 10 performs two checked subtractions
and opcode 14 computes resource totals and whether the allocation fits.
Other opcodes reject. The current Block Fit lowering accepts one exact
source profile, not arbitrary Crust expressions.

| Operation | Native Crust mean CU | Full Rootbit v2.5.0 mean CU | Paired successes |
|---|---:|---:|---:|
| Vault Coverage (10) | 50 | 53 | 10,000 |
| Block Fit (14) | 49.4029 | 71.8511 | 10,000 |

Same ABI, fixture outputs and unmodified Rust/LiteSVM 0.18.1 harness, but
different dispatcher scope (2 vs 14). This is not a leaderboard claim.
The ELF rebuilt byte-for-byte at 768 B. See
[the receipt](receipts/finance-two-op.json) and
[the full baseline recipe](https://github.com/Solizardking/Crust/pull/57).
The Rust fixture corpus is success-only; the separate native unit test
covers underflow, size/limit boundaries, unsupported operations, and
unchanged account state on rejection. No formal equivalence proof yet.

## Replay

From the Crust repo root, point `FULL_CSV` to the pinned full fixture file
and `DECISIONS` to the absolute path of the unmodified Rust harness
built with its lockfile:

```sh
out=$(mktemp -d)
mkdir -p "$out/bin/rootbit"
python3 -m crustcli compile native/examples/finance.crust --target sbpf-finance --out "$out/bin/rootbit/full.so"
awk -F, '$2==10 || $2==14' "$FULL_CSV" > "$out/full.csv"
(cd "$out" && "$DECISIONS" --full rootbit > native.csv)
python3 -m unittest -v test_native_finance
```

## Port order

1. Vault Coverage and Block Fit: implemented and measured.
2. Vesting and rent transition: checked addition/multiplication, division,
   conditional output.
3. Budget/priority costs: saturation and wrapping must match the oracle.
4. Wallet/claim/withdraw, then remaining financial operations: wide mul/div
   with exact rounding. Retain all 14 opcodes in the final comparison.
5. Replay the full corpus and separate fresh boundary/rejection cases on the
   same harness. Rank CU and ELF size independently. Recheck the exact
   final executable against the source model before making proof claims.
