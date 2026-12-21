<p align="center">
  <img src="docs/assets/crust-hero.svg" alt="Crust: a .crust spec flows through Lean 4 into sBPF v3, an IDL, and generated clients" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a>
  · <a href="README.de.md">Deutsch</a>
  · <a href="GETTING_STARTED.md"><strong>Universal Quickstart</strong></a>
  · <a href="docs/i18n/README.es.md">Español</a>
  · <a href="docs/i18n/README.fr.md">Français</a>
  · <a href="docs/i18n/README.zh-CN.md">中文</a>
  · <a href="docs/i18n/README.ja.md">日本語</a>
  · <a href="docs/i18n/README.ko.md">한국어</a>
</p>

# Crust — Universal Quickstart

This page uses short sentences. You can follow it in any native language.

Crust reads a `.crust` spec. Crust proves that spec in Lean 4. Crust can also build an sBPF v3 program, an IDL, and client code. Crust can measure that program in LiteSVM.

Run every command from the repository root. `./crust` and `python3 -m crustcli` start the same program.

A proof checks a model. A bench result is a local measurement on synthetic inputs. This repository does not deploy a program. These numbers are not network fees. They are not an audit. They are not a public ranking.

The full English document is [README.md](README.md). The license is [LICENSE](LICENSE).

<p align="center">
  <img src="docs/assets/crust-pipeline.svg" alt="Toolchain stages: spec, prove, verify, sBPF v3, IDL, clients, bench" width="100%">
</p>

## Words

| Word | Meaning |
| --- | --- |
| spec | A `.crust` file. It states what must be true. |
| obligation | One statement inside a spec. Lean checks it. |
| receipt | A JSON file. It records what the checker did. |
| prove | Build the receipt with Lean 4. |
| verify | Check a receipt again. |
| IDL | A JSON description of instructions, accounts, and errors. |
| client | Generated Rust or TypeScript. It packs instruction bytes. It does not sign and it does not send transactions. |
| bench | A local LiteSVM run. It prints compute units (CU). |

## Flow

| Step | Input | Command | Output |
| --- | --- | --- | --- |
| 1. Install | This repository | `python3`, and the pip command below | `./crust` on Python 3.10+ |
| 2. Prove | [`chains/demos/x402_settlement.crust`](chains/demos/x402_settlement.crust) | `./crust prove` | A receipt. **19 / 19** obligations proved |
| 3. Verify | That receipt, or the committed receipt | `./crust verify` | The same verdict, checked again |
| 4. Export IDL & Clients | [`fixtures/rootbit-abi-1/v1/`](fixtures/rootbit-abi-1/v1/) | `./crust idl-import`, `./crust idl-export`, `./crust client-gen` | Anchor IDL, Codama JSON, Rust, CPI, and TypeScript |
| 5. Benchmark | Draft AMM and Schedule B demos | `./crust bench` | A local LiteSVM receipt |

<a id="install"></a>

## 1. Install

1. Use Python 3.10 or newer.
2. Open a terminal in the repository root. The file `./crust` is in this directory.
3. For a LiteSVM bench, install the pinned package. The file [`native/requirements-replay.txt`](native/requirements-replay.txt) requires `solders==0.29.0`:

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

4. For `./crust prove`, install Lean 4.36.0. The file [`lean-toolchain`](lean-toolchain) contains one line: `leanprover/lean4:v4.36.0`.

You do not need a wallet. You do not need an RPC endpoint.

<a id="prove"></a>

## 2. Prove

This command proves the x402 settlement spec and writes a receipt:

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
```

The spec declares 19 obligations. The committed receipt on `main` reports **19 / 19** proved, 0 failed, and 0 not attempted. The fidelity label is `model-level`. The checker is Lean 4.36.0.

| Field | Value |
| --- | --- |
| Schema | `crust/verification-receipt/v1` |
| Verdict | `proved` |
| Obligations | **19 / 19** proved, 0 failed, 0 not attempted |
| Fidelity | `model-level` |
| Checker | Lean 4.36.0 |
| Source SHA-256 | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

The committed file is [`chains/demos/receipts/x402_settlement.receipt.json`](chains/demos/receipts/x402_settlement.receipt.json).

You can also check the standalone Lean model. That file has 26 theorems and no `sorry`:

```bash
lean -DwarningAsError=true native/X402Settlement.lean
```

<a id="verify"></a>

## 3. Verify

Verify compiles the source embedded in the receipt and runs the kernel again:

```bash
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
```

Exit code 0 means the receipt checked. This command does not deploy a program.

<a id="export"></a>

## 4. Export IDL & Clients

Use the committed Rootbit ABI fixture in [`fixtures/rootbit-abi-1/v1/`](fixtures/rootbit-abi-1/v1/). The source file is [`manifest.rootbit-abi-1.json`](fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json). The same steps are written in [`ABI-SUBSET.md`](fixtures/rootbit-abi-1/v1/ABI-SUBSET.md).

```bash
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --check
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --json > /tmp/vault.abi.json
./crust idl-export /tmp/vault.abi.json --format anchor > /tmp/vault.idl.json
./crust idl-export /tmp/vault.abi.json --format codama > /tmp/vault.codama.json
./crust client-gen /tmp/vault.abi.json --out-dir /tmp/vault-clients
```

| Command | Input | Output |
| --- | --- | --- |
| `idl-import --check` | `manifest.rootbit-abi-1.json` | A check on the terminal. No new file. |
| `idl-import --json` | The same manifest | A `crust/anchor-abi/v1` manifest on standard output |
| `idl-export --format anchor` | `/tmp/vault.abi.json` | Anchor 0.30+ IDL JSON |
| `idl-export --format codama` | `/tmp/vault.abi.json` | Codama JSON |
| `client-gen --out-dir` | `/tmp/vault.abi.json` | `rust/`, `cpi/` (`#![no_std]`), and `ts/` |

`idl-import` of this file does not write a `.crust` skeleton. The clients pack instruction bytes and account metas. The clients do not sign, open RPC, or send transactions.

The same commands accept the x402 ABI and the draft AMM Anchor IDL:

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

Guides: [anchor IDL](docs/anchor-idl.md), [client generation](docs/client-gen.md), [x402 settlement](docs/x402-settlement.md).

<a id="benchmark"></a>

## 5. Benchmark

Install step 1 first. These commands compile the draft AMM, profile the ELF, and replay both bench demos:

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

<p align="center">
  <img src="docs/assets/crust-benchmarks.svg" alt="Mean CU by pool size: Crust main below Rootbit 3.5 on all eight sizes, with zero losses" width="100%">
</p>

The 802-swap receipt is [`native/receipts/draft-amm-802.json`](native/receipts/draft-amm-802.json). `cu-report` on the current `sbpf-draft-amm` image reproduces this hash.

| Item | Value |
| --- | --- |
| Losses across 802 swaps | **0** |
| ELF | **4,744 bytes**, 570 instructions, 0 stack accesses |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| Init | **37 CU** |
| 500K pool, in-repo 100-swap fixture | mean **73.0 CU** |

| Pool (each side) | Crust #112 mean | Rootbit 3.5 mean | Crust main mean | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

| Starting Y | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

Crust CU uses local solders 0.29.0. Rootbit CU is the `rootbit_cu` column of the pinned 0sumTX CSV (Rootbit v3.5 candidate, LiteSVM 0.13.1). This replay does not load a Rootbit ELF. W/T/L counts each swap. A tie is equal CU. A tie is not a loss. All 802 swaps matched the expected pool state.

`./crust bench` on this tree writes a `crust/bench-receipt/v1` receipt:

| Demo | ELF | Instructions | Accepted CU (mean / min / max) | Rejected CU (mean / min / max) | Pass |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

Draft AMM SHA-256 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`. Schedule B SHA-256 `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`.

Do not mix these CU numbers with the 14-workload finance suite. That suite is a different ELF: 10,184 B, mean CU **154.4093** against Rootbit v2.5.0 mean CU **237.2446**, on **140,000** wins, 0 ties, and 0 losses. Later Rootbit builds are smaller. This repository does not report a measurement against those later builds.

Reproduce the 802-swap run: [benchmarks/draft-amm-802](benchmarks/draft-amm-802/README.md). More numbers: [README.md](README.md). Docs: [docs/INDEX.md](docs/INDEX.md).

<p align="center"><strong>CRUST — Write the spec. Check the evidence.</strong></p>
