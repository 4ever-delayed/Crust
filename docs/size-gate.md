# Size gate

`tools/size_gate.py` is a CI regression gate over the sizes of the
artifacts the compiler emits for the example programs and chain specs.
It exists to lock in the compile-time network target's measured table
(PR #220): a change that silently makes an example program bigger, or
that changes the default build's bytes, fails CI instead of landing
unnoticed.

## What it measures

The gate compiles a pinned set of examples with the in-process
compiler — the exact bytes `crust compile` emits — and records each
artifact's size and sha256:

| Set | Sources | Targets | Artifact |
| --- | --- | --- | --- |
| Programs | `examples/programs/*.crust` (6) | `both`, `devnet`, `mainnet` | sBPF ELF |
| Chain specs | `chains/examples/*.crust` (5) | default only | Lean model module |

Programs are network-scoped: each is built under all three
`--network` targets from PR #220. Chain specs have no network target;
each is compiled once and marked `network_scoped: false` in the
baseline. The measured values live in `tools/size-baseline.json`
(schema `crust/size-baseline/v1`).

## When it fails

`python3 tools/size_gate.py` exits 1 when:

- any measured size **increases** over the baseline, on any target;
- a **default output's hash drifts** — the `both` ELF for a program,
  the Lean module for a spec — even at the same size: the default
  build stays byte-identical unless the baseline is regenerated;
- an example has no baseline entry, a baseline entry's source is
  gone, or an example no longer compiles.

Size decreases are printed as improvements and never fail on size
grounds; on a non-default target they pass outright. A smaller
default output still changes its pinned hash, so it fails on drift
until `--write` locks the improvement in. Hash drift on a
non-default target at the same or a smaller size is printed as a
warning, not a failure. `--json-report` prints the comparison as
JSON; `--report-file <path>` writes it (the workflow uploads it as
the `size-report` artifact).

## The size trend

Every CI run's report used to live only in the per-run `size-report`
artifact. The trend file — `tools/size-trend.jsonl`, one JSON object
per line, append-only — archives the measurements in-repo, so drift
over time is a `git log` / file read away:

```json
{"commit": "fc7f722", "entries": {"program:launch_curve": {"both": {"bytes": 17048, "sha256": "1ed8c0f7…"}, "devnet": {"bytes": 12872, "sha256": "94d29c65…"}, "mainnet": {"bytes": 12872, "sha256": "5ff0ff32…"}}, "…": "…"}, "recorded_at": "2026-12-23", "verdict": "pass"}
```

Each line carries the date (`recorded_at`), the short sha of the
commit that was measured (`commit`, or `"unknown"` outside a git
checkout), the check's `verdict` (`"pass"` / `"fail"`), and the run's
measured entries — every example's per-target `bytes` and `sha256`,
in the same shape as the gate's JSON report.

Who writes it:

- **CI, on pushes to `main` only.** The `size-trend` job in
  `.github/workflows/size-gate.yml` runs the gate with
  `--append-trend` and, if the file changed, commits it back as
  `github-actions[bot]` with a `[size-trend]` commit marker. That
  marker skips the job on the bot's own commit, so the archive
  cannot retrigger itself. A failing gate is recorded too — its
  `"fail"` verdict lands in the trend while the `size-gate` job
  still fails the workflow. Pull-request runs never write: check
  and artifact upload only, exactly as before.
- **Locally**, with `python3 tools/size_gate.py --append-trend`
  (add `--trend-file <path>` to write elsewhere). The append never
  changes the check's verdict or exit code.

One dedupe rule: if the file's last line already records the same
commit with identical entries, the append is skipped — re-running
the gate on an unchanged tree is not a new data point.

Reading drift: compare the `bytes` for an entry/target across lines
as new entries land. (In the seed entry, `program:launch_curve`
shows the network target's shape: 12,872 bytes on `devnet` and
`mainnet` against 17,048 on `both`.) A `"fail"` line whose sizes match
its neighbours means the default output's hash drifted (or an
example stopped compiling) at unchanged sizes; the run's artifact
has the failure text.

## Updating the baseline

Regenerating the baseline is an explicit act, never a side effect:

```sh
python3 tools/size_gate.py --write
git add tools/size-baseline.json
git commit
```

Review the diff like any other change: every size that moved and
every default hash that changed should be explainable by the change
that caused it.

## Scope

The gate observes emitted sizes and hashes only. A green run says the
examples compile to the pinned bytes — nothing about correctness,
proofs, or on-chain behavior. Model-level, like everything in this
repository. The comparison rules are unit-tested in
`tests/test_size_gate.py`, which also checks the committed baseline
against the tree.
