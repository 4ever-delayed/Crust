# Swap routes in Crust: Meteora, round trips and settlement

Four small programs for trading across pools. Each takes numbers, checks them, and returns one number or refuses.

| Program | Question |
| --- | --- |
| [`dlmm_sell_x`](../native/examples/dlmm_sell_x.crust) | How much Y does this much X buy in one Meteora DLMM bin? |
| [`dlmm_sell_y`](../native/examples/dlmm_sell_y.crust) | The other direction, for prices below 1 in raw units |
| [`round_trip`](../native/examples/round_trip.crust) | After a Raydium swap, a Meteora swap, both fees and costs, is the profit at least what I asked for? |
| [`settle_swap`](../native/examples/settle_swap.crust) | After any swap, did at most `max_in` leave and at least `min_out` arrive? |

> [!IMPORTANT]
> **This was not compared with Meteora's, Raydium's or Jupiter's code.** The reference is a big-integer version of
> Meteora's [published formulas](https://docs.meteora.ag/core-products/dlmm/formulas). That is weaker than the
> [Raydium quote](raydium-quote.md), which runs beside Raydium's own code.

```sh
python3 -m pip install solders==0.29.0 z3-solver==5.5.0
python3 -m native.swap_route --out-dir /tmp/swap-route
```

You also need Lean 4.36.0. It takes about three minutes and uses no wallet, RPC, pool or token account.

## What is checked

| Program | Size | Source meaning, in Lean | Bytes equal source, by Z3 | Cases run in LiteSVM | Mean CU, everyday sizes |
| --- | --- | --- | --- | --- | --- |
| `dlmm_sell_x` | 2,464 B | Proved | Proved | 18,148 | 290 |
| `dlmm_sell_y` | 2,160 B | Proved | Proved | 16,934 | 188 |
| `round_trip` | 3,056 B | Proved | Proved | 17,381 | 343 |
| `settle_swap` | 488 B | Proved | Proved | 57,096 | 44 |

- Both proofs cover every u64 input, refusals included. The Z3 proof assumes the 128-bit division routine, which was
  tested on 21,872 cases, not proved. It also assumes the sBPF rules in `verify/wide_expr.py` and Solana's loader.
- `roundTrip_never_short` proves that an accepted trip ends with at least the amount spent, the cost and the minimum
  profit, by the formulas above.
- Every accepted case ran again one below, at, and one above each limit.
- 365 single-instruction edits were made to the programs. The byte checker refused 303. The other 62 gave the same
  results as the source on the cases tried.

[Receipt](../native/receipts/swap-route.json)

## Meteora rules used

- A bin has one price, stored as a whole number divided by 2^64. The programs take it as `price_hi` and `price_lo`.
- The fee comes from the input and rounds up. The output rounds down. The total fee rate is at most 10%.
- `bin_out` is the bin's market-making balance of the token you receive. A quote above it is refused, because the
  real swap would continue into the next bin. When a swap empties a bin exactly, the refusal can be slightly stricter
  than Meteora, which pays out what is left.

## Using `settle_swap` with Jupiter

Jupiter's program is not modelled here. `settle_swap` does not need to know the route: it looks only at token
balances before and after. For a round trip in one token, pass the same account for both sides, zero for `max_in`, and
the profit you need as `min_out`.

It is only the arithmetic. A real guard must also read the balances from the right token accounts and run in the same
transaction as the swap, so that a refusal undoes the swap. That part is not built.

## Not covered

- Swaps that cross bins, limit orders, pools that take the fee from the output, and tokens with transfer fees.
- Calculating a bin's price or its changing fee rate.
- Meteora DAMM v2. Its program is under a noncommercial licence, so none of its code was used.
- Reading pools, moving tokens, finding opportunities or sending transactions. A passing `round_trip` check is
  arithmetic on the numbers it was given. Prices can move before a trade lands, and trades can lose money.
- `round_trip` accepts a trip of size zero and reports a profit of zero.
- This is not a security audit, and none of these teams has reviewed or endorsed it.

## Faster byte proofs

`round_trip` divides often, and following every path through it did not finish in 17 minutes. The checker can now stop
at each `let`, prove that every path holds the source's values there, and continue from one path. The compiler suggests
the stopping points and the checker does not trust them. The proof now takes about a second.

```python
cuts = []
image = compile_wide_expr(source, cuts=cuts)
prove(source, image, cuts=cuts)
```
