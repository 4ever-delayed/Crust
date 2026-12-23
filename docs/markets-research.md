# Crust Markets — spot CPMM and perpetuals research

Status: design proposal; no new market, pool, custody, trading or deployment. The research is split into independently reviewed synthetic accounting models.

## Why two tracks

Spot CPMM exchanges actual assets through reserves. A perpetual contract tracks price exposure and has separate collateral, funding, valuation, solvency and liquidation risks. Pool liquidity must not be treated as collateral available to the perpetuals engine. For comparison, [Raydium CPMM](https://docs.raydium.io/products/cpmm) and [Raydium Perps](https://docs.raydium.io/products/perps) are distinct protocols; the latter uses Orderly Network's order book. A Crust spot pool does not by itself implement perps.

## Existing evidence to build on

[Solana protocols in Crust](solana-protocols.md) describes the existing scoped Raydium quote model and replay, as well as the Percolator withdrawal model and local replay. These results remain scoped to those programs and do not prove a new engine. See [Crust program proofs](program-proofs.md) and [evidence sets](evidence-set.md) for verification distinctions.

## Spot research

- Define the intended market model and supported asset restrictions before implementation; start with synthetic integer balances and ordinary values.
- Review accounting identities, rounding, bounds, separately tracked reserves and fee liabilities, and coherent liquidity policy. Report inputs and observed values with deterministic receipts.
- Compare against a mathematical reference and independently review the scope. Do not imply that a quote or local model guarantees execution or a market price.
- The proposed Raydium graduation mode in Crust #229 remains a separate reviewed interface. No automatic migration or LP disposition.

## Perpetuals research

- Use a separate simulated ledger and hypothetical market observations; do not use live feeds, trades, leverage execution, real collateral or credentials.
- Define the assumptions about funding, risk measures, valuation and solvency. Review conservation and accounting constraints under synthetic examples. Keep model results separate from deployed behavior.
- Require independent risk, legal and security review before any implementation intended to handle actual assets or financial exposure.
- Percolator provides a useful research reference, not authorization to change or use its live markets.

## Shared evidence

Every result names the source, fixture, checker, toolchain and scope. A model proof cannot certify an actual compiled program or external protocol. A separate user-facing demonstration should display observed synthetic results, not promise profitability. Future executable conformance and independent reproduction are mandatory gates. No claims of a working exchange or a Raydium partnership.

## Suggested acceptance order

1. Inventory the existing Crust AMM and Percolator model evidence.
2. Review non-networked synthetic examples and produce an evidence ledger.
3. Independently reproduce the evidence and review assumptions before expanding the compiler or application.
4. Decide whether to pursue reviewed interoperability instead of a custom market; seek appropriate professional security and regulatory review before release.
