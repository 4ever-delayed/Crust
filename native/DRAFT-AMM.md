# Native draft-AMM target (`sbpf-draft-amm`)

A Crust-emitted sBPF v3 program that implements the **0tx draft-proof AMM
replay spec** exactly: a constant-product swap with a 0.3% input fee rounded
down, over a 24-byte pool account and 24-byte instruction data, callable from
an Anchor-style client by discriminator. It exists so Crust can be measured on
0tx's own 100-swap LiteSVM benchmark on a true like-for-like workload, rather
than comparing CU across different swap kernels.

This is a **local fixture**. Building it does not deploy, fund, sign, or
publish anything; any hand-off or deployment is a separate, owner-authorized
step.

## ABI (little-endian, 1:1 with the harness)

| Region | Bytes | Layout |
| --- | --- | --- |
| Pool account (writable, program-owned) | 24 | `[kind: u64, x: u64, y: u64]` |
| Instruction data | 24 | `[tag: u64, arg1: u64, arg2: u64]` |

`tag` is an Anchor sha256-prefix discriminator; dispatch is on the full 64-bit
value. The program makes no syscalls, so there is **no `Program log:` or
`Program data:` output** on any path. Errors are returned as
`InstructionError::Custom(code)` (the program exits with `r0 = code`); success
exits with `r0 = 0` and writes the 24-byte pool back.

| Name | Discriminator (`u64`) |
| --- | --- |
| `init` (`global:init`) | 7219264073434610652 |
| `swap_x_for_y` (`global:swap_x_for_y`) | 17307000065081790255 |
| `swap_y_for_x` (`global:swap_y_for_x`) | 1376161705249209404 |
| Pool header (`account:Pool`) | 13577703138238765809 |

| Custom error | Code | Condition |
| --- | ---: | --- |
| already initialized | 2013 | `init` when `kind != 0` |
| slippage | 6000 | `quote < minimum` |
| zero input | 6001 | `amount == 0`, or `init` with a zero reserve |
| no liquidity | 6002 | `quote == 0`, `quote >= reserve_out`, or `kind` mismatch / unknown tag |

## Swap kernel

```
net   = amount - amount * 3 / 1000          # 0.3% fee, floored
quote = floor(net * reserve_out / (reserve_in + net))   # exact 128-bit
require quote > 0 and quote < reserve_out       else 6002
require quote >= minimum                        else 6000
reserve_in  += amount
reserve_out -= quote
```

`quote` uses the shared exact 128-bit floor division (`md`, from
`compiler/sbpf_finance_wide.emit_muldiv`), so there is no precision loss.

## Files

- `native/examples/draft_amm.crust` — the source the target lowers.
- `compiler/sbpf_draft_amm.py` — the hand-verified sBPF v3 lowering.
- `native/draft_amm_reference.py` — the pure-Python oracle (swap/init math,
  the seven controls, the xorshift64 amount stream).
- `native/draft_amm_replay.py` — in-process LiteSVM replay and receipt writer.
- `native/receipts/draft-amm-replay.json` — the receipt (below).
- `test_native_draft_amm.py` — controls, ELF shape, and the LiteSVM run.
- `native/draft_amm_anchor_client.py` — unchanged Anchor-client encoding
  (tags from instruction names) against the same ELF. See
  [docs/anchor-idl.md](../docs/anchor-idl.md).
- `native/DraftAmm.lean` — machine-checked swap-model proofs (below).

## Proof

`native/DraftAmm.lean` models the swap over `Nat` (matching the floored u64
arithmetic) and proves, with the repository Lean toolchain, the safety
invariants the native image relies on:

- `fee_le_input` — the 0.3% fee never makes the effective input exceed the input.
- `accepted` — an accepted swap has exactly the expected shape
  (`in' = in + amount`, `out' + out = reserveOut`, `minOut ≤ out`,
  `out = quote …`, `0 < out < reserveOut`).
- `pool_not_drained` — the output reserve stays strictly positive.
- `input_strictly_grows` — a nonzero-input swap strictly increases the input reserve.
- `slippage_rejected` / `zero_input_rejected` — below-minimum and zero-input swaps are rejected.

Each theorem depends only on `propext` / `Quot.sound` — no `sorry`, no
`native_decide`. CI checks it with `lean -DwarningAsError=true native/DraftAmm.lean`.

## Reproduce

```sh
python3 -m crustcli compile native/examples/draft_amm.crust \
    --target sbpf-draft-amm --out draft_amm.so
python3 -m native.draft_amm_replay \
    --receipt native/receipts/draft-amm-replay.json --csv draft-amm-swaps.csv
```

The replay checks all seven control cases and 100 alternating xorshift swaps
against the oracle (exact `Custom` codes and the full 24-byte pool every swap),
and reports compute units.

## Result (local, solders 0.29.0 LiteSVM)

- 7/7 controls pass; 100/100 swaps match the oracle.
- ELF: 2176 bytes, sBPF v3.
- Compute units per swap: **mean 122.0** (min 119, p95 125, max 125).

This is on 0tx's exact 0.3% constant-product swap and ABI — a like-for-like
comparison. It is **parity** with the quoted Rootbit figure (121 CU), not a
reduction. The CU model is consensus-level, so the figure should reproduce
within a unit or two on 0tx's LiteSVM 0.13.1 harness; the receipt records the
PRNG and version so he can confirm. Do not compare this number against Crust's
Rootbit-finance swap op (a different, heavier kernel) or any other workload.
