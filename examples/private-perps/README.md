# Crust private perps and Dark Protocol proof pilot

This offline kit neither encrypts orders nor shields or trades funds.

## Reproduce

From the repository root, run:

    PYTHONPATH=. python3 examples/private-perps/replay.py
    lean --version
    lean examples/private-perps/DarkPoolAccounting.lean

The interpreter, generated Python and integer oracle agreed on 768 synthetic cases (2 accepts, 766 refusals). The policy requires fresh oracle evidence, scoped authorization, authenticated envelope evidence, collateral evidence, an unused nonce, the right key epoch, unexpired intent and rounded-up margin. Flags are supplied by the fixture, not authenticated by the policy. There is no stateful nonce store, wallet, funding rate, liquidation or settlement.

Lean 4.36.0 kernel-checked three abstract accounting theorems: deposits and withdrawals preserve vault backing, and a withdrawal above ledger liabilities leaves the model unchanged. See evidence.json for the axiom report and pins. A local kernel timing is not a cost comparison. No paid proof API was used.

## Fair Dark Protocol comparison

Start with [Property 1(b,c)](https://github.com/Solizardking/dark-protocol/blob/main/dark-protocol/aristotle/dark-protocol_spec.md), then match the original scope before comparing. The model uses Nat and abstract transitions. It does not cover all of Property 1, Rust checked-u64 correspondence, runtime CPI or rollback, the deployed ELF, or Groth16/Poseidon correctness. Next pin the source, bind the Rust to a concrete model, and replay against the same scoped obligations.

In each lane record property, assumptions, source and artifact pins, proof level, outcomes, tool versions, cold/warm cache, wall time, attempts, hardware, human review time, and invoice or credits. Compare costs per accepted obligation only at the same proof level. The [public run history](https://github.com/Solizardking/dark-protocol/blob/main/site/article.md) cites a 500-credit grant and $1,000–$2,000 estimate. This kit does not verify $5,000 in actual spending or establish savings.

## Next gates

1. **Encrypted order intake:** use an established, reviewed library-backed envelope profile. Bind market, recipient, key epoch, expiry and nonce; reject plaintext fallback. [ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) establishes keys; [ML-DSA](https://csrc.nist.gov/pubs/fips/204/final) signs. Neither alone encrypts an order. Identify who can decrypt, what gets logged and which metadata remains public.
2. **Solana shielding:** evaluate Dark Protocol and [Token-2022 Confidential Balances](https://solana.com/developers/docs/tokens/extensions/confidential-transfer) separately. Confidential Balances can cover balances and amounts, not every account or trade detail. Confirm cluster support and audit scope before even a devnet rehearsal.
3. **Private perps:** first verify the opening-margin decision, then settlement conservation, funding and liquidation in synthetic fixtures. Define what the matcher, liquidator, auditor and public each learn. Do not claim private settlement, production custody or PQ transaction authorization.
