# Crust 🦞

A new proof-oriented, Rust-inspired programming language and standard library for blockchain and finance.

Crust combines three design philosophies:

1. **Rust-inspired programming.** Familiar syntax, explicit types and predictable behavior. Financial quantities, network identity and finality should be visible in the code rather than hidden in implicit conversions.
2. **Proof-oriented design.** Put important properties beside the code they describe. An independent checker decides whether a proof satisfies the stated property. Lean serves as that checker; Rattle is a research reference, not the implementation.
3. **Solana-first, portable by design.** Start with Solana and x402-compatible payment policies. Keep the policy and receipt interfaces separate from settlement so Bitcoin, Ethereum and Zcash can have their own adapters without pretending the chains share a runtime or finality model.

Crust will have its own grammar, type system, semantics, compiler and standard library. Users write Crust, not Lean or Rattle. Crust Prover checks obligations generated from the language; an accepted policy proof is not by itself a proof about deployed bytecode.

## Start here

For authorized repository users: run `python3 -m studio` (Python 3.10+) and open the printed loopback URL. The Studio is an offline developer preview, with an explicit read-only EdgeNet connection and a separate optional Shield demo.

- [Developer preview and four target demos](DEVELOPER-PREVIEW.md)
- [Contribution guide](CONTRIBUTING.md) · [Security reporting](SECURITY.md) · [Public release checklist](RELEASE-CHECKLIST.md)
- [Crust Shield: ML-DSA-44 and read-only EdgeNet](DEVELOPER-PREVIEW.md#shield-ml-dsa-44-and-edgenet)
- [Portable policy core](P1.md)

## Name and compatibility

Crust is the language formerly called Dionysus. The repository moved to
[Solizardking/Crust](https://github.com/Solizardking/Crust). Existing
`.dio` sources, Python imports, Lean declaration names, v1 receipt and IR
schema identifiers, signature domain tags, and configuration names remain
compatible. Their historical identifiers are not new branding.

## Where P0 stands

The first slice is an original `.dio` payment-policy grammar, a compiler that emits a small Lean model, and a deterministic proof that a receipt accepted for one request cannot unlock a different request in that model. The policy runs against abstract Solana EdgeNet fixtures only. The full type system, standard library, live settlement adapters and deployed-code correspondence remain future work.

The four-chain capability interface rejects unsupported requests. Crust Shield has a separate experimental detached ML-DSA-44 demo. It does not enforce PQ policy requirements, verify Solana transactions, implement encryption, or make public-ledger activity private.

- [First policy](unlock.dio)
- [Run the P0 checks](P0.md)
- [Interoperability and Shield boundaries](INTEROP.md)
- [Repository license (proprietary)](LICENSE)
