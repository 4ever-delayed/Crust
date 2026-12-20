# Native CTC1 payout vault (local-only)

A Crust-built sBPF caller derives a canonical vault PDA and uses
`invoke_signed` to authorize an actual payout through the **unchanged**
880-byte CTC1 program. The CTC1 source account is the PDA, so the existing
source-is-authority rule still applies. The fixture starts with balances
100 and 50, pays out 30, and increments the vault's payout counter and
the source nonce. There is no RPC, wallet, deployment or real balance.

The caller has a fixed five-account layout: fixture controller signer,
vault-owned payout counter (8 bytes), two writable CTC1 cells, and a
fixed executable CTC1 callee. The 32-byte instruction embeds the 24-byte
CTC1 transfer ABI followed by a local-only flag for rejecting after a
successful CPI. The fixture controller and program addresses are fixed
test values; **never deploy this example or fund its keys**. The compiler
accepts only a literal seed profile. There is no account initialization,
arbitrary CPI support, production authorization, SPL interop, native PQ
or Lean proof of the new caller. The existing transfer theorem has its
own scope and does not certify this composition.

## Reproduce

From the authorized repo root with `native/requirements-replay.txt` installed:

```sh
out=$(mktemp -d)
python -m crustcli compile native/examples/token_vault.crust --target sbpf-ctc1-vault --out "$out/vault.so"
python -m native.vault_replay > "$out/receipt.json"
cmp native/receipts/ctc1-vault-litesvm.json "$out/receipt.json"
```

See [the replay receipt](receipts/ctc1-vault-litesvm.json). Rejected cases
compare full account objects. Overdraft rejects inside CPI after the caller
writes its counter. The post-CPI test sees the token invocation succeed,
then forces outer failure and verifies both token writes and the counter
write roll back. Wrong controller, missing signer, wrong PDA and foreign
counter owner reject before CPI. The replay only measures local compute.
