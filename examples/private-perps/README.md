# Crust private perps and Dark Protocol proof pilot

This offline kit neither encrypts orders nor shields or trades funds.

## Reproduce

From the repository root, run:

    PYTHONPATH=. python3 examples/private-perps/replay.py
    lean --version
    lean examples/private-perps/DarkPoolAccounting.lean

The interpreter, generated Python and integer oracle agreed on 768 synthetic cases (2 accepts, 766 refusals). The policy requires fresh oracle evidence, scoped authorization, authenticated envelope evidence, collateral evidence, an unused nonce, the right key epoch, unexpired intent and rounded-up margin. Flags are supplied by the fixture, not authenticated by the policy. The policy itself has no nonce store (see the stateful admission section below), wallet, funding rate, liquidation or settlement.

Lean 4.36.0 kernel-checked three abstract accounting theorems: deposits and withdrawals preserve vault backing, and a withdrawal above ledger liabilities leaves the model unchanged. See evidence.json for the axiom report and pins. A local kernel timing is not a cost comparison. No paid proof API was used.

## Stateful order admission

`admission.crust` adds a pure transition from (pre-state, intent, evidence) to an accepted
post-state or a typed refusal. Units, widths, rounding and the exact boundaries are written
at the top of the file. In short:

- **Integers:** every value is a checked u64 in base lots and quote units. The notional is
  `size × price`; above `U64_MAX` it is refused (code 11), never trapped. The margin is
  `ceil(notional × imr_bps / 10000)`, with `imr_bps` in 1..10000.
- **Boundaries:** an intent is accepted at `slot == expires`. A price is fresh at an age of
  exactly `max_age` and refused one slot older or from the future. The key epoch must equal
  the expected epoch, and the authorization grant must name this intent's authority and
  market.
- **Nonces:** nonces are scoped to (authority, market). Acceptance consumes the nonce and
  reserves the margin in the same transition. A refusal, including a refused first attempt,
  writes nothing, so its nonce stays usable.
- **Scope:** one collateral type and no fills.

Refusal codes, in check order:

1. bad params
2. invalid pre-state
3. envelope
4. wrong market
5. scope
6. key epoch
7. expired
8. stale price
9. collateral evidence
10. nonce used
11. notional overflow
12. insufficient margin

As in the policy pilot, the envelope and collateral evidence flags come from the fixture
and are not authenticated.

Reproduce from the repository root:

    PYTHONPATH=. python3 examples/private-perps/replay.py
    PYTHONPATH=. python3 examples/private-perps/admission_replay.py
    lean examples/private-perps/DarkPoolAccounting.lean
    lean examples/private-perps/OrderAdmission.lean

`admission_replay.py` runs the Crust interpreter and the generated Python through a thin
adapter. After every step, both must equal an independent integer reference on the code and
the full modeled state, and every refusal must leave that state unchanged. The fixtures are:

- 18 named sequences (45 steps), each with the codes worked out by hand, covering duplicate
  submissions, refusal-then-retry, the same nonce under another authority or market, exact
  and one-short margin, round-up, stale and future prices, the expiry slot, wrong market or
  authority, key epoch, overflow, a full-u64 notional, missing evidence, bad params and an
  invalid pre-state;
- 300 seeded random sequences of 25 steps;
- 80 sequences at margin rates 1, 10000, 0 and 10001 bps.

That is 398 sequences and 8,345 steps. Every refusal code and acceptance is reached.

Six negative controls must make the replay fail, and all six do:

- the nonce is not consumed;
- the margin is not reserved;
- the margin is rounded down;
- a refusal consumes the nonce;
- the nonce check is dropped;
- the expiry slot is refused.

`OrderAdmission.lean` restates the same transition over Nat, with an explicit u64 bound on
the notional. It has nine theorems kernel-checked by Lean 4.36.0, with no `sorry`:

- `refused_state_unchanged`: rejection atomicity;
- `accept_consumes_nonce`, `accept_other_nonces`, `used_nonce_refused` and
  `accepted_replay_refused`: nonce consumption;
- `accept_reserves_margin`, `margin_covers`, `margin_le_notional` and `step_backed`: margin
  reservation and backing.

Their only axioms are `propext` and `Quot.sound`. These are model-level statements. No
correspondence between the Lean model and the Crust source or its generated code is proved.
The Python replay is the only executable evidence. `admission-evidence.json` records pins,
digests, counts and the axiom report.

## Fair Dark Protocol comparison

Start with [Property 1(b,c)](https://github.com/Solizardking/dark-protocol/blob/main/dark-protocol/aristotle/dark-protocol_spec.md), then match the original scope before comparing. The model uses Nat and abstract transitions. It does not cover all of Property 1, Rust checked-u64 correspondence, runtime CPI or rollback, the deployed ELF, or Groth16/Poseidon correctness. Next pin the source, bind the Rust to a concrete model, and replay against the same scoped obligations.

In each lane record property, assumptions, source and artifact pins, proof level, outcomes, tool versions, cold/warm cache, wall time, attempts, hardware, human review time, and invoice or credits. Compare costs per accepted obligation only at the same proof level. The [public run history](https://github.com/Solizardking/dark-protocol/blob/main/site/article.md) cites a 500-credit grant and $1,000–$2,000 estimate. This kit does not verify $5,000 in actual spending or establish savings.

## Next gates

1. **Encrypted order intake:** use an established, reviewed library-backed envelope profile. Bind market, recipient, key epoch, expiry and nonce; reject plaintext fallback. [ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) establishes keys; [ML-DSA](https://csrc.nist.gov/pubs/fips/204/final) signs. Neither alone encrypts an order. Identify who can decrypt, what gets logged and which metadata remains public.
2. **Solana shielding:** evaluate Dark Protocol and [Token-2022 Confidential Balances](https://solana.com/developers/docs/tokens/extensions/confidential-transfer) separately. Confidential Balances can cover balances and amounts, not every account or trade detail. Confirm cluster support and audit scope before even a devnet rehearsal.
3. **Private perps:** first verify the opening-margin decision, then settlement conservation, funding and liquidation in synthetic fixtures. Define what the matcher, liquidator, auditor and public each learn. Do not claim private settlement, production custody or PQ transaction authorization.
