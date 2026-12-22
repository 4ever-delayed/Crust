# How Studio handles keys, networks and builds

| Rule | What Studio does |
| --- | --- |
| Keys stay with you | There is no field for a private key. Requests that carry one are refused. Messages are signed in your own wallet, and deploys run from your own terminal |
| Mainnet is read-only | Studio reads balances and accounts. It gives no mainnet deploy commands unless whoever runs the server sets `CRUST_STUDIO_MAINNET=1`, and even then it never signs or sends |
| Builds are confined | Each build runs in its own process, with no server secrets, a 30-second deadline, 20 seconds of CPU, 3 GB of memory and four builds at a time. On Linux systems that allow it, the process has no network |
| Quotas | 30 builds a minute and 10 cloud machine starts or tasks in 10 minutes, for each network address |
| Networks prove themselves | EdgeNet, devnet and mainnet show as verified only after the endpoint returns the pinned genesis hash. A custom RPC gets the same check |

## Evidence for a build

Each build shows a panel, and `POST /api/compile-native` returns the same data as `evidence`:

- **SHA-256** of the source and the output, and whether two builds gave the same bytes.
- **Toolchain:** the Crust commit when the host reports it, a hash over every compiler source file, and the Python version.
- **Proof scope:** only proofs about these exact bytes, with the receipt. Otherwise it says that nothing is proved.
- **Replay:** `sbpf-token`, `sbpf-token-supply`, `sbpf-ctc1-vault`, `sbpf-draft-amm` and `sbpf-finance-full` run in a local Solana VM on each build. Other targets say "Not run".

Change the source and the panel says that it is out of date. A replay is a test, not a proof, and neither is a security audit.

## Limits

- The genesis check shows which network an endpoint claims to serve. A dishonest endpoint can still lie about balances.
- Key detection knows common field names and the JSON array format. It does not recognise every way to paste a key.
- Quotas are held in memory and restart with the server.
- Running code in a cloud machine still needs no sign-in on the hosted Studio. See the open items in [AUDIT.md](../AUDIT.md).
