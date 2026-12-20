# Native Crust Token arithmetic canary

This is a **no-account, read-only arithmetic predicate**. It cannot mint, burn,
transfer, modify balances or verify signatures. Do not represent it as an SPL
token or a live PQ authorization gate. The typed canonical Crust predicate
checks seven little-endian u64 words: balance, recipient, amount, nonce,
next_balance, next_recipient, next_nonce. A zero amount, an overdraft, wrapped
credit/nonce, or an incorrect proposed output rejects. Argument order in the
source determines the slots; the local replay uses canonical order.

The 320-byte sBPF v3 ELF was emitted from typed IR using a narrow lowering.
The unit tests compare its modeled instruction behavior, interpreted Crust,
generated Python and a direct integer oracle for two argument layouts (647
cases each), plus rejects for malformed headers and truncated modeled frames.
The model is not a Solana loader or independent runtime.

## Local Mac rehearsal

From the repository root, in a Python environment with the pinned dependencies:

    python -m pip install -r requirements-pq.txt -r native/requirements-replay.txt
    python -m unittest -v test_crust_token test_native_token
    python -m crust_token
    python -m native.token_demo
    OUT=$(mktemp -d)
    python -m crustcli compile native/examples/token_transfer.crust --target sbpf-token --out "$OUT/token-transfer.so"
    shasum -a 256 "$OUT/token-transfer.so"
    python -m native.token_replay "$OUT/token-transfer.so" > "$OUT/runtime.json"
    cat "$OUT/runtime.json"
    lean CrustToken.lean
    lean native/TokenCanary.lean

Expected canonical ELF SHA-256:
`82f10b5c02b8b08764962e1b83c3653a8a2f1968a76b4a25f2d78dc4ea26fb40`.

The replay loads exact canonical bytes into in-process LiteSVM with an
ephemeral local payer and simulates 653 cases, including malformed length
and extra-account cases. The script reports observed compute units. No RPC,
real wallet, real funds, chain transaction, or network deployment is involved.
A local replay pass and the Lean arithmetic candidates establish separate,
limited evidence. Neither Lean nor LiteSVM is available in the authoring
environment; no independent replay or kernel-check result is claimed here.

**Deployment remains disabled.** Before even a devnet arithmetic-canary
rehearsal, require the independent replay, Lean model check, and reviewed
emitted-instruction/ABI correspondence (not implemented in this PR).
Only deploy using a dedicated devnet wallet after separate approval. Do not
deploy a token program from this artifact. Account ownership/initialization,
atomic two-cell writes, mint/burn and supply, CPI, PQ authorization and native
performance comparisons are still separate milestones.
