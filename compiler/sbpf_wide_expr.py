"""Native lowering for ordinary straight-line u64 functions with muldiv.

Reads one exact 48-byte writable output account and 80-byte instruction.
The u64 arguments are the instruction words starting at word zero.
Writes the computed u64 into the first eight bytes; a trap writes nothing.
"""
from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .sbpf_finance_amm import CallAsm
from .sbpf_finance_wide import (
    ADDI, EXIT, IX, JNEI, LDX, LSHI, MOV, MOVI, OUT, STX, elf, emit_muldiv, prelude,
)


def compile_wide_expr(source):
    mod = parse_source(source)
    check_module(mod)
    if len(mod.items) != 1 or not isinstance(mod.items[0], A.FnDecl):
        raise CompileError("sbpf-wide-expr expects one function")
    fn = mod.items[0]
    if fn.ret_type != "u64" or len(fn.params) > 10 or any(t != "u64" for _, t in fn.params):
        raise CompileError("sbpf-wide-expr expects up to ten u64 arguments and a u64 result")
    asm = CallAsm()
    prelude(asm, "reject")
    slots = 0
    env = {}

    def slot():
        nonlocal slots
        slots += 1
        if slots > 62:
            raise CompileError("sbpf-wide-expr exceeds its stack-frame budget")
        return -8 * slots

    def expr(node, dst):
        if isinstance(node, A.Ident) and node.name in env:
            asm.op(LDX, dst, 10, env[node.name])
        elif isinstance(node, A.IntLit):
            words = [(node.value >> i) & 0xffff for i in (48, 32, 16, 0)]
            asm.op(MOVI, dst, i=words[0])
            for word in words[1:]:
                asm.op(LSHI, dst, i=16)
                if word:
                    asm.op(ADDI, dst, i=word)
        elif isinstance(node, A.Ident) and node.name == "U64_MAX":
            asm.op(MOVI, dst, i=-1)
        elif isinstance(node, A.Call) and node.name == "muldiv":
            args = []
            for arg in node.args:
                expr(arg, 2)
                a = slot()
                asm.op(STX, 10, 2, a)
                args.append(a)
            for reg, a in zip((6, 7, 8), args):
                asm.op(LDX, reg, 10, a)
            asm.call("muldiv")
            if dst != 0:
                asm.op(MOV, dst, 0)
            asm.jmp(JNEI, 5, 0, "reject", 0)
        else:
            raise CompileError("sbpf-wide-expr supports literals, variables, lets and muldiv calls",
                               node.line, node.col)

    for i, (name, _) in enumerate(fn.params):
        a = slot()
        asm.op(LDX, 2, 1, IX + 8 + 8 * i)
        asm.op(STX, 10, 2, a)
        env[name] = a
    for stmt in fn.body.stmts:
        if not isinstance(stmt, A.Let):
            raise CompileError("sbpf-wide-expr expects lets followed by a tail expression")
        expr(stmt.expr, 2)
        a = slot()
        asm.op(STX, 10, 2, a)
        env[stmt.name] = a
    if fn.body.tail is None:
        raise CompileError("sbpf-wide-expr expects a tail expression")
    expr(fn.body.tail, 2)
    asm.op(STX, 1, 2, OUT)
    asm.op(MOVI, 0, i=0)
    asm.op(EXIT)
    asm.label("reject")
    asm.op(MOVI, 0, i=1)
    asm.op(EXIT)
    asm.label("muldiv")
    emit_muldiv(asm, "muldiv.fail", short=True)
    asm.op(MOV, 0, 6)
    asm.op(MOVI, 5, i=0)
    asm.op(EXIT)
    asm.label("muldiv.fail")
    asm.op(MOVI, 5, i=1)
    asm.op(EXIT)
    return elf(asm.code())
