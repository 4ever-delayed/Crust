# bounty.crust.trade

Live Crust bounty board: backend API and frontend in one small Node.js 20+
service with no runtime dependencies.

## Run locally

```sh
cd bounty-site
PORT=3000 LEDGER_REMOTE=0 node server.mjs
# open http://localhost:3000
npm test
```

## API

| Endpoint | Description |
| --- | --- |
| `GET /api/health` | `status`, `last_sync`, `source`, slot count |
| `GET /api/bounties` | Pool totals (total, available, active, accepted, paid), all slots with live GitHub issue metadata. Filters: `?status=open|active|accepted|paid`, `?issue=235` |
| `GET /api/bounties/:slotId` | One slot plus a summary of recent issue comments (`?comments=0` skips the GitHub call) |
| `GET /api/events` | Server-Sent Events stream: `hello` on connect, `update` when the board changes |
| `POST /api/refresh` | Refresh now (rate-limited per client) |

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `PORT` / `HOST` | `3000` / `0.0.0.0` | Listen address |
| `GITHUB_REPO` | `Solizardking/Crust` | Repo holding `bounties/ledger.json` |
| `LEDGER_REF` | `main` | Branch or commit to read the ledger from |
| `GITHUB_TOKEN` | unset | Optional read-only token for higher API limits |
| `LEDGER_REMOTE` | `1` | Set `0` to serve only the local ledger file |
| `LEDGER_PATH` | auto | Explicit ledger file (`../bounties/ledger.json`, then `data/ledger.json`) |
| `SYNC_INTERVAL_MS` | `60000` | Cache lifetime / refresh interval |
| `REFRESH_RATE_LIMIT` | `6` | `POST /api/refresh` calls per client per minute |

## Deploy

See [docs/bounty-payout-setup.md](../docs/bounty-payout-setup.md#4-deploy-bountycrusttrade-on-railway-and-point-dns).
`Dockerfile` builds from the repo root (`-f bounty-site/Dockerfile`) or from
`bounty-site/` as the context. `railway.json` sets the health check.
