# Crust compressed token preview

This tool prepares an **unsigned local preview**, not a mint or an airdrop
submission. Start with `node plan.mjs input.json` (no dependencies).
It validates Solana public keys, rejects duplicate recipients and invalid
base-unit amounts, applies a reviewed total cap, and batches up to five
recipients per group. That batch size is a preview policy, not a protocol
limit, and the cap is enforced by this planner, not by the mint.

For serialized SDK instructions, install with
`npm ci --ignore-scripts`, then run `node instructions.mjs input.json`.
The pinned official Light SDK constructs a classic SPL mint with no freeze
authority, its Light token-pool registration, and compressed mint-to
instructions. No private keys, blockhashes, transactions, RPC, or signing.

Inputs: `network: "devnet"`, `decimals` (0–9), `authority`, the
`maxSupplyBaseUnits` decimal string, and `recipients` (objects with
`owner` and a positive `amountBaseUnits` decimal string).
Instruction mode also needs public `feePayer`, a fresh operator-owned
`mintAddress`, reviewed devnet `stateTree` and `stateQueue` for a V2
state tree, and an integer `rentExemptLamports` quote for the SPL mint.
Use the official [Light documentation](https://www.zkcompression.com/compressed-tokens/token-distribution)
and your devnet RPC/indexer to obtain those values independently.
The preview accepts fixture addresses for local testing and does not attest
that an address or pair of accounts exists on devnet. Instructions themselves
do not encode a cluster; do not reuse them on mainnet. A fresh devnet
simulation with the actual accounts is required before any user-signed send.

Tests: `node --test *.test.mjs`. The sibling Crust accounting spec proves
arithmetic properties of a model, not the official SDK or its program.
