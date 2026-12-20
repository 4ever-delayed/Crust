# Integrated native finance benchmark

The three fixed Crust profiles now produce **one** sBPF ELF with a shared ABI
guard and top-level dispatch for opcodes 1–14. This is a benchmark binary,
not a general-purpose compiler target or a live finance program. Its code
comes from the three native Crust emitters; it does not link Rootbit code.

| Metric | Crust full build | Rootbit v2.5.0 full build |
|---|---:|---:|
| ELF file | 22,408 B | 10,248 B |
| Sum over the same 140,000 accepted cases | 27,316,154 CU | 33,214,245 CU |
| Mean per case | 195.12 CU | 237.24 CU |

Crust uses **17.76% fewer aggregate CU** in this corpus with 10,000 cases
per operation, and is lower on mean for **11 of 14** ops. It is larger and
uses more CU on these means: 5 (liquidity addition), 8 (fee schedule), and
10 (vault coverage). It does not win every measured case. See full per-op
win/tie/loss counts in [the receipt](receipts/finance-full.json). The CU
measurements are local, not fees, throughput, or deployed execution.
The unmodified Rust harness checks complete output accounts.

A second lane checks [28,000 fresh cases](receipts/finance-full-fresh.json)
against the pinned independent Python integer oracle, including rejected
inputs and full output-account preservation. This is differential evidence,
not a proof of artifact correctness or Solana runtime semantics.

## Reproduce

Use the pins and baseline commands in [FINANCE-PORT.md](FINANCE-PORT.md);
see [FINANCE-HEAVY.md](FINANCE-HEAVY.md) for the separately landed profile.
Prepare the absolute paths ORACLE, FULL_CORPUS, ROOTBIT_BASELINE, and
DECISIONS (the built unmodified Rust harness).

```sh
work="$(mktemp -d)"
python -m native.build_finance_full --out "$work/crust.so"
python -O -m native.replay_finance_heavy "$work/crust.so" "$ORACLE" --full
mkdir -p "$work/native/bin/rootbit"
cp "$work/crust.so" "$work/native/bin/rootbit/full.so"
cp "$FULL_CORPUS" "$work/native/full.csv"
(cd "$work/native" && "$DECISIONS" --full rootbit) > "$work/native.csv"
python -m native.finance_full_score "$ROOTBIT_BASELINE" "$work/native.csv" "$FULL_CORPUS" "$work/crust.so"
```

The scorer pins the known Rootbit CSV and requires 10,000 unique paired case
keys for each of the fourteen operations. The second profile and other
subsets still have independent receipts; do not add those case totals to
the integrated run. Next: compact repeated wide division and improve the
three expensive paths without changing arithmetic or ABI parity.
