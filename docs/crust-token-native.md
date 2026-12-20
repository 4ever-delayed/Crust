# CTC1 native transfer preview and Pinocchio comparison gate

This starts from the merged #40 CTC1 cell, not the separate 88-byte experiment.
The `sbpf-token` compiler target accepts exactly the checked arithmetic profile
in `stdlib/token.crust` and emits an sBPF v3 ELF for one constrained workload.
It is a specialized lowering, not a general Solana compiler.

The entrypoint reads two distinct writable program-owned 96-byte balance
accounts through fixed offsets in Solana's aligned ABI, with no allocation
or full deserialization. This is not yet a reusable typed account-view or CPI
library. It requires exactly two accounts. The source cell must sign with
its own address, and the stored authority must equal that address.
Both accounts must be classical CTC1, and mint identifiers must match.
The 24-byte instruction is amount, expected nonce, expected key epoch,
each little-endian u64. The source nonce advances once after all checks.
No separate authority, hybrid cell, supply instruction, mint initialization,
CPI, SPL wrapper, or cross-chain execution is implemented. Do not deploy
it as a token program.

```sh
OUT=$(mktemp -d)
python3 -m crustcli compile stdlib/token.crust --target sbpf-token --out "$OUT/crust-token.so"
python3 -m unittest test_crust_token test_native_token -v
python3 -m native.token_replay "$OUT/crust-token.so"
lean CrustToken.lean
lean native/TokenSupply.lean
```

The local Solders 0.29.0 reference ran 18 fixtures, including 17 rejections
with both balances and account metadata unchanged. On this local baseline:
880-byte ELF, 95 CU on success, 12–90 CU across the tested rejection paths.
The eight #40 Lean theorems independently replayed on Lean 4.36.0.
Two additional Lean lemmas check mint/burn supply accounting in a mathematical
model; the executable does not contain mint or burn. No executable refinement
or equivalence to Solana's loader has been proved.

## Fair comparison and next gates

[Pinocchio](https://github.com/anza-xyz/pinocchio) is the competitor library,
not the token state format. Build a comparator implementing the exact 96-byte
cells, 24-byte instruction, signer/owner checks, error code, and untouched fields
above. Then run its ELF through the same runner; retain both hashes and all
fixture outcomes and compare success and failure CU separately.
`python3 -m native.token_replay --compare PINOCCHIO.so CRUST.so` runs both.
Passing these finite fixtures is necessary but not sufficient for comparable
semantics; review the comparator code and pin compiler and runtime settings.

Next targets are native mint/init/burn and supply checks, reusable typed account
views and an explicit CPI interface, and executable refinement for the fixed
layout. Keep native PQ off until there is a reviewed chain-native verifier and
binding benchmark; #40's detached integration is not a substitute. Include
registry bytes, signatures, CU and any extra account funding in hybrid results.
