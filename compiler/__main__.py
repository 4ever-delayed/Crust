"""Crust compiler CLI.

    python3 -m compiler check <file.crust>
    python3 -m compiler compile <file.crust> --target python|ir-json --out <path>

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


def _load(path: Path):
    try:
        source = path.read_text()
    except OSError as exc:
        raise CompileError(f"cannot read file: {exc}")
    module = parse_source(source)
    protections = check_module(module)
    return module, protections


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="crust-compiler")
    sub = parser.add_subparsers(dest="command", required=True)
    p_check = sub.add_parser("check", help="parse and type-check a .crust file")
    p_check.add_argument("source", type=Path)
    p_compile = sub.add_parser("compile", help="compile a .crust file")
    p_compile.add_argument("source", type=Path)
    p_compile.add_argument("--target", choices=["python", "ir-json"], required=True)
    p_compile.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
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
