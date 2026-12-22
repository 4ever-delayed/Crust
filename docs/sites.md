# crust.trade, Studio, the installer and MCP

One process serves every public Crust site. `studio/gateway.py` picks the site from the host name.

| Address | What it serves |
| --- | --- |
| `https://crust.trade` | The website in `site/`, plus `/SKILL.md`, `/CRUST.md`, `/llms.txt` and `/install.sh` |
| `https://crust.trade/mcp` | The public MCP server. POST only |
| `https://studio.crust.trade` | Crust Studio |
| `https://install.crust.trade` | `install.sh`, as plain text |

Any other host gets Studio, as before. The website and installer hosts expose no Studio API: only `POST /mcp` and `GET /api/health` pass through.

## Run it locally

```sh
python3 -m studio                  # Studio on http://127.0.0.1:8040
python3 -m studio --site landing   # the website
```

## Files with a second copy

`site/` can also be served as plain files, so it holds copies that tests keep identical:

```sh
cp SKILL.md install.sh site/
cp CRUST.md site/CRUST.md && cp CRUST.md site/crust.md
python3 -m studio.toolchain > site/programs.json
```

Served as plain files, the live build panel on the home page says that the compiler did not answer. The rest works.

## Deploy on Render

`render.yaml` describes the service. It uses the `Dockerfile`, checks `/api/health`, and lists the three domains.

1. Add `crust.trade`, `studio.crust.trade` and `install.crust.trade` to the service under **Settings, Custom Domains**. Render adds `www.crust.trade` for you.
2. In Cloudflare DNS, add a `CNAME` for `@`, `studio` and `install`, each pointing to the service's `onrender.com` name. Set each one to **DNS only** until Render shows its certificate.
3. Set `GITHUB_OAUTH_REDIRECT_URI` to `https://studio.crust.trade/oauth/redirect`, and add the same address to the GitHub App's callback URLs. GitHub sign-in in Studio needs both.

Then check it:

```sh
curl -fsS https://crust.trade/api/health
curl -fsS https://studio.crust.trade/api/health
curl -fsSL https://install.crust.trade | head -5
curl -fsS https://crust.trade/mcp -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"crust_devnet_compare","arguments":{"program":"token"}}}'
```

## Limits

- Check, compile and compare share a limit of 60 calls a minute for each caller. Behind Render the caller comes from `CF-Connecting-IP`, and behind Railway from `X-Real-IP`.
- `crust_devnet_compare` reads six fixed addresses from the public devnet RPC and keeps each answer for two minutes.
- MCP cannot sign, deploy, or run uploaded Python, Lean or native code.
