# Experimental Solana web3.js 4.x compatibility

Research only. Proposed exact version: `@solana/web3.js@4.0.0-experimental-20261223183733` (owner-provided version; package availability and integrity not yet independently confirmed).

Crust's current TypeScript SDK is dependency-free and returns unsigned instruction descriptions. Keep that path unchanged. The experimental package belongs in an isolated, opt-in compatibility project, not the production dependency graph, hosted Studio or deployment commands.

## Acceptance checks

- Confirm the exact package version, npm integrity metadata and official publisher. Pin the exact version plus dependency lockfile; do not rely on a moving experimental tag.
- Verify import/typecheck and version compatibility locally using a fresh environment without wallet credentials, private keys or RPC tokens.
- Compare simple offline arithmetic and ABI field encodings using invented addresses and a pinned, harmless counter fixture. Record each supported API and version, and report unknown results or mismatches. No signature handling, transaction submission, deployment or live network testing.
- Keep legacy stable behavior unchanged; use a separate receipt that names the experimental package, source and dependency digest.
- Review experimental upstream changes before broadening adoption. Do not claim native PQ support just because the npm package imports.

References: [official web3.js repository](https://github.com/solana-foundation/solana-web3.js), [npm package](https://www.npmjs.com/package/@solana/web3.js), [Crust SDK](../sdk/README.md).

No package was installed and this version was not executed in preparing this document.
