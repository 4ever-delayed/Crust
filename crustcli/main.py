"""Crust client CLI (see crustcli/__init__.py for the contract)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from compiler.errors import CompileError


def _cmd_check(args) -> int:
    from compiler.__main__ import _load, _load_spec
    from compiler.spec import is_spec_source
    try:
        source = args.source.read_text()
    except OSError as exc:
        print(f"crust: cannot read {args.source}: {exc}", file=sys.stderr)
        return 3
    try:
        if is_spec_source(source):
            _load_spec(args.source)
        else:
            _load(args.source)
    except CompileError as exc:
        print(exc.format(str(args.source)), file=sys.stderr)
        return 2
    print(f"{args.source}: ok")
    return 0


def _cmd_compile(args) -> int:
    import compiler.__main__ as compiler_cli
    argv = ["compile", str(args.source)]
    if args.chain:
        argv += ["--chain", args.chain]
        if args.out_dir:
            argv += ["--out-dir", str(args.out_dir)]
    else:
        argv += ["--target", args.target, "--out", str(args.out)]
    try:
        return {0: 0, 1: 2}.get(compiler_cli.main(argv), 3)
    except SystemExit as exc:  # argparse usage errors -> invalid
        return 2 if exc.code else 0


def _cmd_prove(args) -> int:
    from prover.engine import ProverError, prove_spec, receipt_bytes
    try:
        receipt = prove_spec(args.source)
    except ProverError as exc:
        print(f"crust: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"crust: {exc}", file=sys.stderr)
        return 3
    for record in receipt["obligations"]:
        line = (f"{record['name']}: {record['status']}"
                + (f" via {record['backend']}" if record["backend"] else ""))
        if record["reason"]:
            line += f" — {record['reason']}"
        print(line)
    summary = receipt["summary"]
    if args.out:
        args.out.write_bytes(receipt_bytes(receipt))
        print(f"receipt -> {args.out}")
    if summary["verified"]:
        print(f"VERIFIED: {summary['proved']}/{summary['total']} "
              "obligations proved (model-level)")
        return 0
    print(f"NOT VERIFIED: {summary['proved']}/{summary['total']} proved, "
          f"{summary['failed']} failed, "
          f"{summary['not_attempted']} not attempted (model-level)")
    return 3


def _cmd_verify(args) -> int:
    from prover.engine import verify_receipt
    try:
        receipt = json.loads(args.receipt.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        print(f"crust: cannot read receipt: {exc}", file=sys.stderr)
        return 3
    code, messages = verify_receipt(receipt)
    stream = sys.stdout if code == 0 else sys.stderr
    for message in messages:
        print(message, file=stream)
    return code


def _cmd_gate(args) -> int:
    from prover.gate import run_gate
    return 0 if run_gate() == 0 else 3


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="crust",
        description="Crust toolchain client: check, compile, prove "
                    "and verify Crust chain specs (model-level).")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="parse and type-check a .crust file")
    p.add_argument("source", type=Path)
    p.set_defaults(func=_cmd_check)
    p = sub.add_parser("compile", help="compile a .crust file")
    p.add_argument("source", type=Path)
    p.add_argument("--target", choices=["python", "ir-json"])
    p.add_argument("--out", type=Path)
    p.add_argument("--chain",
                   choices=["solana", "bitcoin", "ethereum", "zcash"])
    p.add_argument("--out-dir", type=Path)
    p.set_defaults(func=_cmd_compile)
    p = sub.add_parser("prove", help="compile and prove a chain spec")
    p.add_argument("source", type=Path)
    p.add_argument("--out", type=Path, help="write the receipt JSON here")
    p.set_defaults(func=_cmd_prove)
    p = sub.add_parser("verify", help="re-check a toolchain receipt")
    p.add_argument("receipt", type=Path)
    p.set_defaults(func=_cmd_verify)
    p = sub.add_parser("gate", help="run the frozen corpus gate")
    p.set_defaults(func=_cmd_gate)
    args = parser.parse_args(argv)
    if args.command == "compile" and not args.chain and not args.target:
        parser.error("compile requires --target or --chain")
    if args.command == "compile" and args.chain and not args.out_dir:
        parser.error("--chain compilation requires --out-dir")
    if args.command == "compile" and not args.chain and not args.out:
        parser.error("--target compilation requires --out")
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
