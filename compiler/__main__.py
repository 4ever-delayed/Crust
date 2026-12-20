"""Crust compiler CLI.

    python3 -m compiler check <file.crust>
    python3 -m compiler compile <file.crust> --target python|ir-json --out <path>
    python3 -m compiler compile <spec.crust> --chain solana|bitcoin|ethereum|zcash --out-dir <dir>

The --chain form compiles a chain spec (see compiler/spec.py) into a
verification package: a Lean model module (<spec>.lean) and an
obligations manifest (<spec>.obligations.json, crust/obligations/v1).

Exit status: 0 on success, 1 on any compile error (diagnostic on stderr),
2 on usage errors. Works from the repository root; paths are used as given.
"""
import argparse
import sys
from pathlib import Path

from .codegen_py import generate_python
from .errors import CompileError
from .ir import dumps, lower_module
from .parser import parse_source
from .typecheck import check_module

CHAINS = ["solana", "bitcoin", "ethereum", "zcash"]


def _load(path: Path):
    try:
        source = path.read_text()
    except OSError as exc:
        raise CompileError(f"cannot read file: {exc}")
    module = parse_source(source)
    protections = check_module(module)
    return module, protections


def _load_spec(path: Path):
    from .spec import check_spec, is_spec_source, parse_spec_source
    try:
        source = path.read_text()
    except OSError as exc:
        raise CompileError(f"cannot read file: {exc}")
    if not is_spec_source(source):
        raise CompileError(
            "not a chain spec: this path expects a file whose first "
            "declaration is a `spec` block")
    return check_spec(parse_spec_source(source)), source


def _compile_chain(args) -> int:
    from chains import get_chain
    from .codegen_lean import (canonical_json, generate_module,
                               obligations_manifest)
    spec, source = _load_spec(args.source)
    if args.chain != spec.chain:
        raise CompileError(
            f"chain mismatch: --chain {args.chain} but the spec declares "
            f"chain {spec.chain}")
    chain_module = get_chain(spec.chain)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    lean_path = args.out_dir / f"{spec.name}.lean"
    manifest_path = args.out_dir / f"{spec.name}.obligations.json"
    lean_path.write_text(generate_module(spec, chain_module))
    manifest_path.write_bytes(
        canonical_json(obligations_manifest(spec, source)) + b"\n")
    print(f"{args.source}: compiled -> {lean_path} + {manifest_path} "
          f"(chain {spec.chain}, model-level)")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="crust-compiler")
    sub = parser.add_subparsers(dest="command", required=True)
    p_check = sub.add_parser("check", help="parse and type-check a .crust file")
    p_check.add_argument("source", type=Path)
    p_compile = sub.add_parser("compile", help="compile a .crust file")
    p_compile.add_argument("source", type=Path)
    p_compile.add_argument("--target", choices=["python", "ir-json"])
    p_compile.add_argument("--out", type=Path)
    p_compile.add_argument("--chain", choices=CHAINS,
                           help="compile a chain spec into a verification "
                                "package (requires --out-dir)")
    p_compile.add_argument("--out-dir", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "compile" and args.chain:
            if not args.out_dir:
                parser.error("--chain compilation requires --out-dir")
            return _compile_chain(args)
        if args.command == "compile":
            if not args.target:
                parser.error("compile requires --target or --chain")
            if not args.out:
                parser.error("--target compilation requires --out")
        if args.command == "check":
            from .spec import is_spec_source
            try:
                source = args.source.read_text()
            except OSError as exc:
                raise CompileError(f"cannot read file: {exc}")
            if is_spec_source(source):
                _load_spec(args.source)
                print(f"{args.source}: ok")
                return 0
        module, protections = _load(args.source)
    except CompileError as exc:
        print(exc.format(str(args.source)), file=sys.stderr)
        return 1

    if args.command == "check":
        print(f"{args.source}: ok")
        return 0

    if args.target == "ir-json":
        output = dumps(lower_module(module, protections))
    else:
        output = generate_python(module, protections)
    try:
        args.out.write_text(output)
    except OSError as exc:
        print(f"{args.source}: error: cannot write output: {exc}", file=sys.stderr)
        return 1
    print(f"{args.source}: compiled -> {args.out} ({args.target})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
