# Native finance operations 3–8

This six-operation profile emits a fresh 18,160-byte sBPF ELF with no
Rootbit code linked. It covers input/output-fee swaps, LP add/remove,
a capped purchase quote, and a variable fee schedule. It is a fixed
arithmetic workload, not a live AMM, token launch, or general Crust
backend. It does not trade, sign for a wallet, or make network calls.

| Op | Workload | Crust mean CU | Rootbit v2.5.0 mean CU |
|---|---|---:|---:|
| 3 | Input-fee swap | 238.1750 | 416.4177 |
| 4 | Output-fee swap | 240.1509 | 418.7695 |
| 5 | Add liquidity | 473.9021 | 471.7976 |
| 6 | Remove liquidity | 246.6633 | 251.8807 |
| 7 | Capped purchase | 401.1121 | 465.6921 |
| 8 | Fee schedule | 515.6640 | 468.6756 |

[Matched CU receipt](receipts/finance-heavy.json): 10,000 accepted inputs
per operation, checked by Rootbit's unchanged Rust harness (LiteSVM
0.18.1). Compare one standalone Crust subset against the full Rootbit
ELF; neither the size nor the CU is a full 14-op ranking. Ops 3, 4 and
7 were lower in all matched pairs. Op 6 had a lower mean but individual
losses. Ops 5 and 8 are slower on mean.

[Fresh receipt](receipts/finance-heavy-fresh.json): 12,000 additional
cases on Solders LiteSVM 0.29.0 against the separately pinned integer
oracle, including state preservation on rejected cases. These are
differential tests, not Lean or executable refinement proofs.

## Replay

Use the Rootbit, oracle, Rust and LiteSVM pins in
[FINANCE-PORT.md](FINANCE-PORT.md). Generate the full corpus and baseline
CSV with that guide. From the authorized Crust checkout:

```sh
work="$(mktemp -d)"
python -m crustcli compile native/examples/finance_swap.crust \
  --target sbpf-finance-heavy --out "$work/heavy.so"
python -O -m native.replay_finance_heavy "$work/heavy.so" "$ORACLE"
mkdir -p "$work/candidate/bin/rootbit"
awk -F, '$2>=3 && $2<=8' "$FULL_CORPUS" > "$work/candidate/full.csv"
cp "$work/heavy.so" "$work/candidate/bin/rootbit/full.so"
(cd "$work/candidate" && "$DECISIONS" --full rootbit) > "$work/native.csv"
python -m native.finance_heavy_score "$ROOTBIT_BASELINE" "$work/native.csv" \
  "$work/candidate/full.csv" "$work/heavy.so"
```

Use absolute paths for the clean oracle checkout, corpus, Rust harness
executable, and full baseline CSV. The paired scorer requires each of
the 60,000 expected case keys; the harness first checks full results.
