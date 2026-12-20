# Crust 🦞

**Write the rules. Show the receipts.**

Crust is a Solana-first, Rust-inspired language for writing payment policies you can reason about. Declare the amount, recipient, finality, and protection requirements in a `.crust` file. Run a local fixture to see what the policy accepts or rejects. Use Lean separately to check properties of the formal model.

**Developer preview** · [Quickstart](#quickstart) · [Language reference](docs/language.md) · [Crustaceans wanted](#crustaceans-wanted)

## A policy you can read

```rust
policy unlock {
  chain solana.edgenet;
  asset sol;
  amount 1000000 lamports;
  recipient quote;
  finality finalized;
  pq_signature none;
  encryption none;
  boundary public_fixture;
  bind request;
}
```

This [example](unlock.crust) requires exactly 1,000,000 lamports (0.001 SOL) for the recipient in the quote, finalized evidence, and a matching request. It runs against synthetic EdgeNet evidence. The protection fields are explicit: this example does not require a PQ signature or encryption.

## Quickstart

From the checkout, with Python 3.10+ and authorization to run the preview:

```sh
python3 -m compiler check unlock.crust
python3 core.py unlock.crust
python3 -m studio
```

The fixture run accepts the matching receipt and rejects a replay. Open the loopback URL printed by **Crust Studio** to edit the policy, inspect typed IR, and download an unsigned fixture result. Studio can generate a Lean artifact, but it does not run the kernel. See the [pinned Lean replay instructions](P0.md).

[Run the compiler, prover, and client workflow](docs/verification-workflow.md).

## What ships today

| Target | In this preview |
| :--- | :--- |
| **Solana EdgeNet** | Executable offline policy fixtures and an opt-in, read-only RPC genesis check |
| **Bitcoin** | Synthetic BTC confirmation-depth profile |
| **Ethereum** | Synthetic ETH finalized-evidence profile |
| **Zcash** | Synthetic transparent ZEC confirmation-depth profile; no shielded verification |

[Crust Shield](DEVELOPER-PREVIEW.md#shield-ml-dsa-44-and-edgenet) is a separate ML-DSA-44 signature lab for throwaway keys and synthetic requests. It does not verify Solana TxV2 transactions or authorize payments. No live adapter signs, broadcasts, settles, or moves funds. A fixture result is not a chain receipt, and a Lean theorem about the model is not a proof about deployed bytecode.

## Crustaceans wanted

You don't need to know Lean to help. [Open a public issue](https://github.com/Solizardking/Crust/issues/new/choose) with a confusing diagnostic, an accessibility snag, a docs fix, or a synthetic fixture idea. If you want to send a code or documentation patch, ask a maintainer first so they can confirm the contribution terms.

Read the [contribution guide](CONTRIBUTING.md) and [community conduct guide](CODE_OF_CONDUCT.md). Report sensitive findings through [the security process](SECURITY.md), not a public issue. Never include keys, private witnesses, or real payment data in an example.

## Compatibility and license

Crust was previously called Dionysus. The `.crust` extension and `crust/ir/v1` tag are part of the rename; don't assume older `.dio` examples or `dionysus/*` artifacts are interchangeable with this preview.

This repository is publicly viewable, not open source. The [proprietary license](LICENSE) is unchanged. Public feedback does not grant rights to run, modify, or redistribute the software.
