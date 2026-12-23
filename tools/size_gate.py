#!/usr/bin/env python3
"""CI size-regression gate for the Crust example programs and chain specs.

    python3 tools/size_gate.py                 # check against the baseline
    python3 tools/size_gate.py --write         # regenerate the baseline
    python3 tools/size_gate.py --json-report   # check, report as JSON
    python3 tools/size_gate.py --report-file size-report.json
    python3 tools/size_gate.py --append-trend  # check, then record the run
                                               # in tools/size-trend.jsonl

The gate compiles a pinned set of examples with the in-process compiler
(the exact bytes `crust compile` emits) and compares sizes and sha256
hashes against the committed baseline in tools/size-baseline.json:

  * programs (examples/programs/*.crust) are network-scoped: each is
    compiled to an sBPF ELF under --network both|devnet|mainnet
    (PR #220's compile-time target) and every target is measured;
  * chain specs (chains/examples/*.crust) are not network-scoped: each
    is compiled once, at the default, to its Lean model module.

Check fails (exit 1) when:

  * any measured size INCREASES over the baseline, on any target;
  * the default output's hash drifts (programs: the `both` ELF;
    specs: the Lean module) — the default build must stay
    byte-identical unless the baseline is deliberately regenerated;
  * an example has no baseline entry, a baseline entry's source is
    gone, or an example no longer compiles.

Size decreases are printed as improvements and never fail on size
grounds; a smaller default output still drifts its pinned hash, so
it fails on drift until --write locks it in. Hash drift on a
non-default target at the same or a smaller size is reported as a
warning, not a failure.

Updating the baseline is an explicit act, never a side effect:

    python3 tools/size_gate.py --write
    git add tools/size-baseline.json && git commit

Scope: this gate observes emitted sizes and hashes only. It says
nothing about correctness — model-level, like everything in this
repo. Exit codes: 0 pass, 1 regression or drift, 2 usage/baseline
errors. Standard library only; the compiler packages are imported
from the repository root.

With --append-trend, a check run also appends one line to the trend
file (tools/size-trend.jsonl): the date, the commit measured, the
verdict, and the run's measured sizes and hashes. The trend is the
in-repo history of emitted sizes — drift over time without digging
through CI artifacts. Appending is deduped (same commit + identical
entries as the last line is a no-op) and never changes the verdict
or the exit code. CI appends on pushes to main only; see
docs/size-gate.md.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BASELINE_SCHEMA = "crust/size-baseline/v1"
DEFAULT_BASELINE = Path(__file__).resolve().parent / "size-baseline.json"
DEFAULT_TREND = Path(__file__).resolve().parent / "size-trend.jsonl"
PROGRAM_GLOB = ("examples/programs", "*.crust")
SPEC_GLOB = ("chains/examples", "*.crust")
NETWORK_TARGETS = ("both", "devnet", "mainnet")
DEFAULT_TARGET = {"program": "both", "spec": "default"}

UPDATE_HINT = ("If this change is intentional, regenerate the baseline with:\n"
               "    python3 tools/size_gate.py --write\n"
               "and commit tools/size-baseline.json with your change.")


def _measure(data: bytes) -> dict:
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def measure_programs(root: Path) -> list:
    from compiler.program_sbpf import compile_program_elf
    entries = []
    for path in sorted((root / PROGRAM_GLOB[0]).glob(PROGRAM_GLOB[1])):
        source = path.read_text(encoding="utf-8")
        targets = {net: _measure(compile_program_elf(source, net))
                   for net in NETWORK_TARGETS}
        entries.append({
            "id": f"program:{path.stem}",
            "kind": "program",
            "source": path.relative_to(root).as_posix(),
            "network_scoped": True,
            "artifact": "elf",
            "targets": targets,
        })
    return entries


def measure_specs(root: Path) -> list:
    from chains import get_chain
    from compiler.codegen_lean import generate_module
    from compiler.spec import check_spec, parse_spec_source
    entries = []
    for path in sorted((root / SPEC_GLOB[0]).glob(SPEC_GLOB[1])):
        source = path.read_text(encoding="utf-8")
        spec = check_spec(parse_spec_source(source))
        model = generate_module(spec, get_chain(spec.chain))
        entries.append({
            "id": f"spec:{path.stem}",
            "kind": "spec",
            "source": path.relative_to(root).as_posix(),
            "network_scoped": False,
            "chain": spec.chain,
            "artifact": "lean",
            "targets": {"default": _measure(model.encode("utf-8"))},
        })
    return entries


def measure_all(root: Path) -> list:
    return measure_programs(root) + measure_specs(root)


def build_baseline(entries: list) -> dict:
    return {
        "schema": BASELINE_SCHEMA,
        "fidelity": "model-level",
        "note": ("Emitted-size baseline for the example programs and chain "
                 "specs, measured with the in-process compiler (the bytes "
                 "`crust compile` emits). Regenerate with: "
                 "python3 tools/size_gate.py --write. The gate fails on "
                 "any size increase and on any drift of a default "
                 "output's sha256; see docs/size-gate.md."),
        "entries": entries,
    }


def canonical_json(obj) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


def compare(baseline: dict, current: list) -> dict:
    """Compare freshly measured entries against the baseline.

    Returns a report dict: failures and warnings are human-readable
    lines; `ok` is True only when there are no failures."""
    failures, warnings, improvements = [], [], []
    base = {e["id"]: e for e in baseline.get("entries", [])}
    now = {e["id"]: e for e in current}
    for entry_id in sorted(set(base) | set(now)):
        if entry_id not in base:
            failures.append(
                f"{entry_id}: no baseline entry (new example?) — "
                f"the baseline must be regenerated to admit it")
            continue
        if entry_id not in now:
            failures.append(
                f"{entry_id}: source {base[entry_id]['source']} is gone "
                f"but the baseline still pins it")
            continue
        b_targets, n_targets = base[entry_id]["targets"], now[entry_id]["targets"]
        default = DEFAULT_TARGET[now[entry_id]["kind"]]
        for target in sorted(set(b_targets) | set(n_targets)):
            if target not in b_targets or target not in n_targets:
                failures.append(f"{entry_id} [{target}]: target set changed")
                continue
            b, n = b_targets[target], n_targets[target]
            label = f"{entry_id} [{target}]"
            if n["size"] > b["size"]:
                failures.append(
                    f"{label}: size grew {b['size']} -> {n['size']} bytes "
                    f"(+{n['size'] - b['size']})")
            elif n["size"] < b["size"]:
                improvements.append(
                    f"{label}: size shrank {b['size']} -> {n['size']} bytes "
                    f"(-{b['size'] - n['size']}) — run --write to lock it in")
            if n["sha256"] != b["sha256"]:
                if target == default:
                    failures.append(
                        f"{label}: default output hash drifted "
                        f"{b['sha256'][:12]}… -> {n['sha256'][:12]}… "
                        f"at {n['size']} bytes")
                else:
                    warnings.append(
                        f"{label}: hash changed "
                        f"{b['sha256'][:12]}… -> {n['sha256'][:12]}… "
                        f"(size {n['size']}, not the default target — "
                        f"reported, not gated)")
    return {"ok": not failures, "failures": failures,
            "warnings": warnings, "improvements": improvements}


def current_commit(root: Path) -> str:
    """Short sha of the commit being measured, or "unknown" when the
    tree is not a git checkout or git is unavailable."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=10)
        sha = out.stdout.strip()
        if out.returncode == 0 and sha:
            return sha
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def build_trend_record(report: dict, current: list, commit: str,
                       recorded_at: str) -> dict:
    """One trend-file line for a check run, built from the run's own
    report: the verdict plus every measured entry's per-target bytes
    and sha256, keyed by entry id."""
    return {
        "recorded_at": recorded_at,
        "commit": commit,
        "verdict": "pass" if report["ok"] else "fail",
        "entries": {
            entry["id"]: {
                target: {"bytes": m["size"], "sha256": m["sha256"]}
                for target, m in entry["targets"].items()
            }
            for entry in current
        },
    }


def append_trend(path: Path, record: dict) -> bool:
    """Append `record` as one JSON line to the trend file at `path`.

    Append-only with one dedupe rule: when the file's last entry
    already records the same commit with identical entries, nothing
    is written and False is returned (a re-run of the gate on an
    unchanged tree is not a new data point)."""
    if path.exists():
        lines = [line for line in
                 path.read_text(encoding="utf-8").splitlines()
                 if line.strip()]
        if lines:
            try:
                last = json.loads(lines[-1])
            except ValueError:
                last = None
            if (isinstance(last, dict)
                    and last.get("commit") == record["commit"]
                    and last.get("entries") == record["entries"]):
                return False
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    return True


def _print_human(report: dict, current: list) -> None:
    for entry in current:
        parts = ", ".join(
            f"{t} {m['size']} B sha256 {m['sha256'][:8]}…"
            for t, m in entry["targets"].items())
        scope = "network-scoped" if entry["network_scoped"] else \
            f"chain {entry['chain']}, not network-scoped"
        print(f"{entry['id']:<28} {entry['source']} ({scope}): {parts}")
    for line in report["improvements"]:
        print(f"improvement: {line}")
    for line in report["warnings"]:
        print(f"warning: {line}")
    if report["ok"]:
        print("size gate: PASS (no size grew, no default output drifted)")
    else:
        for line in report["failures"]:
            print(f"FAIL: {line}")
        print("size gate: FAIL")
        print(UPDATE_HINT)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="size_gate", description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true",
                        help="regenerate the baseline from the current tree")
    parser.add_argument("--json-report", action="store_true",
                        help="print the comparison report as JSON")
    parser.add_argument("--report-file", type=Path,
                        help="also write the JSON report to this path")
    parser.add_argument("--append-trend", action="store_true",
                        help="after the check, append this run to the "
                             "size trend file (check mode only; never "
                             "changes the verdict or the exit code)")
    parser.add_argument("--trend-file", type=Path, default=DEFAULT_TREND,
                        help="trend file for --append-trend "
                             "(default: tools/size-trend.jsonl)")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE,
                        help="baseline file (default: tools/size-baseline.json)")
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="repository root (default: this repo)")
    args = parser.parse_args(argv)

    try:
        current = measure_all(args.root)
    except Exception as exc:  # compile error, unreadable source, ...
        print(f"size gate: an example failed to compile: {exc}",
              file=sys.stderr)
        return 1

    if args.write:
        args.baseline.write_bytes(canonical_json(build_baseline(current)))
        print(f"wrote {args.baseline} ({len(current)} entries)")
        return 0

    if not args.baseline.exists():
        print(f"size gate: baseline {args.baseline} not found.\n{UPDATE_HINT}",
              file=sys.stderr)
        return 2
    try:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"size gate: cannot read baseline: {exc}", file=sys.stderr)
        return 2
    if baseline.get("schema") != BASELINE_SCHEMA:
        print(f"size gate: baseline schema {baseline.get('schema')!r} "
              f"!= {BASELINE_SCHEMA!r}.\n{UPDATE_HINT}", file=sys.stderr)
        return 2

    report = compare(baseline, current)
    report["entries"] = current
    if args.report_file:
        args.report_file.write_bytes(canonical_json(
            {k: report[k] for k in ("ok", "failures", "warnings",
                                    "improvements", "entries")}))
    if args.json_report:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print_human(report, current)
    if args.append_trend:
        record = build_trend_record(
            report, current, current_commit(args.root),
            datetime.now(timezone.utc).date().isoformat())
        try:
            appended = append_trend(args.trend_file, record)
        except OSError as exc:
            print(f"size trend: append to {args.trend_file} failed: {exc}",
                  file=sys.stderr)
        else:
            if appended:
                print(f"size trend: appended {record['verdict']} entry for "
                      f"commit {record['commit']} to {args.trend_file}",
                      file=sys.stderr)
            else:
                print(f"size trend: skipped — the last entry already "
                      f"records commit {record['commit']} with identical "
                      f"entries", file=sys.stderr)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
