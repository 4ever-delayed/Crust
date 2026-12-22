"""Translate the straight-line exact_in kernel to Lean, one checked operation at a time.

The rate denominator and its predecessor become parameters, because Lean is slow on large literals.
`kernel` puts the source's 1000000 and 999999 back.
"""
from compiler import ast_nodes as A
from compiler.parser import parse_source

NAMED = {1000000: "million", 999999: "most"}
OPS = {"+": "ckAdd", "-": "ckSub", "*": "ckMul", "/": "ckDiv"}


def expr(node):
    if isinstance(node, A.IntLit):
        return NAMED.get(node.value, str(node.value))
    if isinstance(node, A.Ident):
        return node.name
    if isinstance(node, A.Call):
        return f"(← {'ckMuldiv' if node.name == 'muldiv' else 'ckCeildiv'} {' '.join(map(expr, node.args))})"
    return f"(← {OPS[node.op]} {expr(node.left)} {expr(node.right)})"


def translate(source):
    fn = parse_source(source).items[0]
    params = " ".join(n for n, _ in fn.params)
    lines = [f"def kernelOver (million most {params} : Nat) : Option Nat := do"]
    for s in fn.body.stmts:
        used = s.name in ("creator_on_output", "input_rate", "net", "swapped", "out")
        lines.append(f"  let {s.name if used else '_' + s.name} ← {expr(s.expr)[3:-1]}")
    return "\n".join(lines + [f"  return {expr(fn.body.tail)}", "",
                              f"def kernel ({params} : Nat) : Option Nat :=",
                              f"  kernelOver 1000000 999999 {params}"]) + "\n"


if __name__ == "__main__":
    from pathlib import Path
    print(translate((Path(__file__).parent / "examples/raydium_exact_in.crust").read_text()), end="")
