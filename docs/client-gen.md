# Client generation from `abi.json`

`crust client-gen` reads a `crust/anchor-abi/v1` manifest (or an Anchor
IDL) and writes typed clients that pack the same discriminators and
Borsh arguments an unchanged Anchor client would send.

```sh
python3 -m crustcli idl-import fixtures/anchor/draft_amm.idl.json --json > /tmp/draft_amm.abi.json
python3 -m crustcli client-gen /tmp/draft_amm.abi.json --out-dir /tmp/amm-clients
cargo test --manifest-path /tmp/amm-clients/rust/Cargo.toml
cargo check --manifest-path /tmp/amm-clients/cpi/Cargo.toml
node --experimental-strip-types /tmp/amm-clients/ts/client.test.ts
```

| Path | Contents |
| --- | --- |
| `rust/` | Std client: instruction bytes, account metas, `cargo test` |
| `cpi/` | `#![no_std]` CPI helpers for Rust / Anchor programs |
| `ts/` | TypeScript encoder; `u64` values are `bigint` |

The CPI crate only packs bytes and metas. It does not sign, open RPC,
or deploy. Variable-length arguments are rejected rather than guessed.
Existing files are kept unless `--force` is set.

The Schedule B fixture uses the same path after
`python3 -m crustcli idl-import fixtures/anchor/schedule_b.idl.json --json`.
