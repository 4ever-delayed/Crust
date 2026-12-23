# Experimental Solana web3.js 4.x compatibility

Research lane. Exact version: `@solana/web3.js@4.0.0-experimental-20261223183733`, the `experimental` dist-tag on npm, published by `solana-devs`. It is installed only inside [`sdk/web3-experimental`](../sdk/web3-experimental/README.md), pinned by that folder's lockfile.

Crust's current TypeScript SDK is dependency-free and returns unsigned instruction descriptions. Keep that path unchanged. The experimental package belongs in an isolated, opt-in compatibility project, not the production dependency graph, hosted Studio or deployment commands.

## Acceptance checks

- Confirm the exact package version, npm integrity metadata and official publisher. Pin the exact version plus dependency lockfile; do not rely on a moving experimental tag.
- Verify import/typecheck and version compatibility locally using a fresh environment without wallet credentials, private keys or RPC tokens.
- Compare simple offline arithmetic and ABI field encodings using invented addresses and a pinned, harmless counter fixture. Record each supported API and version, and report unknown results or mismatches. No signature handling, transaction submission, deployment or live network testing.
- Keep legacy stable behavior unchanged; use a separate receipt that names the experimental package, source and dependency digest.
- Review experimental upstream changes before broadening adoption. Do not claim native PQ support just because the npm package imports.

References: [official web3.js repository](https://github.com/solana-foundation/solana-web3.js), [npm package](https://www.npmjs.com/package/@solana/web3.js), [Crust SDK](../sdk/README.md).

## What was built

Crust is a lean typed-codec layer beside web3.js, not a replacement for its runtime. web3.js keeps
`Connection`, `TransactionV2`, `estimateAndSetResourceLimits`, `setPriorityFeeLamports`, `sign` and
`sendTransaction`. Crust supplies the proved program and the fixed-width instruction codec.

`sdk/web3-experimental` installs the pinned package, proves `agent_budget.crust`, builds its `spend`
instruction with the Crust TypeScript SDK, and runs the `TransactionV2` flow against a loopback RPC
lane that executes the v2 bytes in LiteSVM. See its README for what the lane does and does not do.
