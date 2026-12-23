# Crust launchpad — Raydium graduation design (proposal)

Research and review only. Based on Crust launchpad PR #228 at d71678f67b5f6f026aeedf575dffa9b94714e31a. No executable integration, transactions, deployment, custody or migration performed.

## Decision

Offer Raydium CPMM graduation as a separate, explicitly opted-in product mode, rather than silently switching the existing internal-pool example. Prefer a supported Raydium LaunchLab platform where its documented curve and fee behavior are acceptable. If preserving the exact Crust curve is mandatory, a custom integration would require a separately reviewed protocol interface and explicit acceptance by maintainers. Do not advertise compatibility until independently demonstrated.

[Raydium LaunchLab documentation](https://docs.raydium.io/products/launchlab) describes migration from a curve to CPMM. [Raydium's creation guide](https://docs.raydium.io/user-flows/creating-a-launchlab-token) distinguishes creator fees from LP fee rights, and explains that liquidity disposition depends on configuration. It does not establish that Crust's custom program can use the same migration path.

## User-visible policy

- Identify the exact supported pool type, asset pair, migration authority, fee recipients and liquidity disposition before launch.
- Display separate balances for liquidity, outstanding fee liabilities, and costs. Do not imply a guarantee about market prices or redemption after graduation.
- Make the LP ownership policy explicit. A permanent burn is irreversible; a lock has different fee rights and custody properties. Require independent legal/security review and explicit owner choice before using actual assets.
- Explain the conditions for graduation, the change from curve trading to pool trading, and what happens if the transition is pending or fails. Show a pool as live only when independently confirmed.
- Preserve the existing internal example and its receipts; do not reuse a proof receipt to endorse the new mode.

## Offline research acceptance

Use synthetic balances and a mock pool only, without network addresses, wallet material or transaction builders. Document a state-machine specification for pending, completed and failed migration. Establish named conservation and fee-accounting obligations, explicit treatment of rounding and costs, consistent launch metadata, and an at-most-once completion property. Treat the mock as an assumption, not Raydium execution. Produce separate model and future executable evidence. Report unknowns and rejected cases.

A real integration would need an independently reviewed interface, reproducible artifacts, explicit authority and liquidity policy, appropriate test-network acceptance, and independent audit. Keep the current release gates closed until that work is completed. No live operations are authorized by this design.
