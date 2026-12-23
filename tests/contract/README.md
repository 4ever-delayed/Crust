# Contract layer: one `contract` source, a checked IR and a reference interpreter

A file whose first word is `contract` is handled by `compiler/contract.py`. The existing `policy`, `fn` and `spec` grammars are untouched.

    python3 -B -m compiler compile tests/contract/escrow_n1.crust --target contract-ir --out n1.json
    python3 -B -m unittest tests.contract.test_contract

| File | Role |
|---|---|
| compiler/contract.py | grammar, checker, contract IR (`crust/contract-ir/v1`) |
| compiler/contract_interp.py | reference semantics, the oracle for differential traces |

Fixtures: N1 (timed escrow with an arbiter), N2 (role-consistency gate) and N3 (replay-safe attestation bound to deal id, chain id and contract id). All are synthetic.

## What was checked

- Unit tests for the checker, the reference interpreter and the `contract-ir` CLI target.

## Not covered

No real token transfer, no real clock (time is an explicit `advance_time` action in traces), the signature check is a boolean input, and nothing is audited.
