# Crust benchmark graphics

Original, unmodified images supplied for the Crust benchmark gallery. These are illustrations of specific runs, not new benchmark receipts.

## ML kernels and Boros

- [Same-machine comparison with Candle, NumPy and PyTorch](boros/same-machine-frameworks.png)
- [Two Boros poster workloads](boros/two-poster-workloads.png)
- [Ten published Boros rows](boros/ten-published-rows.png)
- [AVX2 timings normalized to the C control](boros/avx2-normalized-controls.png)
- [What the schedule checker accepts and rejects](boros/checked-before-run.png)

The Boros medians are published results at revision 8a1a3046 on an Intel Core i5-14400, not a rerun on Crust's Xeon. Five of the ten raw Crust rows use AVX-512; AVX2-only raw timings are lower on six rows. Normalization is a separate comparison, not proof of equivalent hardware. The fused matrix results in the same-machine framework graphic are tolerance-checked rather than bit-exact. Schedule checking does not formally verify the compiler or compiled binaries. The supplied ML graphics reference `ml/receipts/boros-comparison.json`, which is not included in this gallery.

## Rootbit finance

- [Official-corpus poster](rootbit/official-corpus-poster.png)
- [Compute units per operation](rootbit/per-operation.png)
- [Square social card](rootbit/social-card.png)

These graphics refer to the pinned Rootbit 2.5 corpus and do not make a claim about every seed, other Rootbit versions or other workloads. See the [finance receipt](../../native/receipts/finance-full-14-op-vs-rootbit.json) and [benchmark reproduction notes](../rootbit-vault-coverage/README.md).
