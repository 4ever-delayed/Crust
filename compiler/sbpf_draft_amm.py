"""Source-driven draft AMM kernels with a fixed Solana ABI adapter."""
from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .sbpf_finance_wide import (emit_muldiv,
                                LDX, LDXB, STX, ADD, SUB, MUL, DIV, MOD,
                                LSHI, RSHI, MOV, MOVI, OR, JA, JEQI, JNEI, JNE, JGT, JGE, EXIT)
from .sbpf_finance_amm import CallAsm, JEQ, JLT, JLE

# Discriminators and error codes (mirror of native/draft_amm_reference.py).
INIT = 7219264073434610652
SWAP_X_FOR_Y = 17307000065081790255
SWAP_Y_FOR_X = 1376161705249209404

ERR_SHAPE = 1
ERR_NO_LIQUIDITY = 6002

OUT = 96
IX = 10368
TAG = IX + 8          # 10376
ARG1 = IX + 16        # 10384
ARG2 = IX + 24        # 10392
PROG_ID = IX + 32     # 10400
KIND, XOFF, YOFF = OUT, OUT + 8, OUT + 16   # 96, 104, 112


def _signed32(v):
    v &= 0xFFFFFFFF
    return v - (1 << 32) if v >= (1 << 31) else v


def _load64(asm, reg, value):
    """reg = value (full 64-bit), clobbering only reg and r0. No mask reg."""
    hi = (value >> 32) & 0xFFFFFFFF
    lo = value & 0xFFFFFFFF
    asm.op(MOVI, reg, i=_signed32(hi)); asm.op(LSHI, reg, i=32)
    asm.op(MOVI, 0, i=_signed32(lo)); asm.op(LSHI, 0, i=32); asm.op(RSHI, 0, i=32)
    asm.op(OR, reg, 0)


class Expressions:
    """Inline a bounded, checked subset of the typed Crust expression AST.

    r1 is the ABI input pointer. Expressions return in r0; live operands
    are spilled while compiling siblings and inlined call arguments.
    """

    def __init__(self, asm, functions):
        self.asm, self.functions = asm, functions
        self.depth = 3  # ABI scratch at -8, -16, -24

    def slot(self):
        self.depth += 1
        if self.depth > 64:
            raise CompileError("draft AMM expression exceeds stack budget")
        return -8 * self.depth

    def fail(self, node):
        raise CompileError("unsupported draft AMM expression", node.line, node.col)

    def call(self, name, args, scope, active=()):
        a = self.asm
        if name == "muldiv":
            # Exact split: floor(x*b/d) = floor(x/d)*b + floor((x%d)*b/d).
            # b <= d bounds the result by x; d <= 2^31 bounds the low product.
            if (isinstance(args[1], A.IntLit) and isinstance(args[2], A.IntLit)
                    and 0 <= args[1].value <= args[2].value <= 0x7fffffff
                    and args[2].value != 0):
                self.expr(args[0], scope, active)
                a.op(MOVI, 3, i=args[1].value); a.op(MOVI, 4, i=args[2].value)
                a.op(MOV, 2, 0); a.op(DIV, 2, 4); a.op(MUL, 2, 3)
                a.op(MOD, 0, 4); a.op(MUL, 0, 3); a.op(DIV, 0, 4); a.op(ADD, 0, 2)
                return
            slots = []
            for arg in args:
                if isinstance(arg, A.Ident) and arg.name in scope:
                    slots.append(scope[arg.name])
                else:
                    self.expr(arg, scope, active)
                    slots.append((10, self.slot()))
                    a.op(STX, 10, 0, slots[-1][1])
            for reg, loc in zip((6, 7, 8), slots):
                a.op(LDX, reg, *loc)
            slow, done = a.fresh("md.slow"), a.fresh("md.fast.done")
            a.jmp(JEQI, 8, 0, "arithmetic_error", 0)
            a.op(MOV, 0, 6); a.op(OR, 0, 7); a.op(RSHI, 0, i=32)
            a.jmp(JNEI, 0, 0, slow, 0)
            a.op(MOV, 0, 6); a.op(MUL, 0, 7); a.op(DIV, 0, 8)
            a.jmp(JA, 0, 0, done)
            a.label(slow); a.call("md")
            a.jmp(JNEI, 5, 0, "arithmetic_error", 0)
            a.label(done)
            return
        if name in active or name not in self.functions or len(active) >= 16:
            raise CompileError(f"unsupported draft AMM call: {name}")
        fn = self.functions[name]
        if fn.body.tail is None or len(args) != len(fn.params):
            self.fail(fn)
        local = {}
        for (param, _), arg in zip(fn.params, args):
            if isinstance(arg, A.Ident) and arg.name in scope:
                local[param] = scope[arg.name]
            else:
                self.expr(arg, scope, active)
                local[param] = (10, self.slot())
                a.op(STX, 10, 0, local[param][1])
        active = (*active, name)
        for stmt in fn.body.stmts:
            if not isinstance(stmt, A.Let):
                self.fail(stmt)
            self.expr(stmt.expr, local, active)
            local[stmt.name] = (10, self.slot())
            a.op(STX, 10, 0, local[stmt.name][1])
        self.expr(fn.body.tail, local, active)

    def expr(self, e, scope, active):
        depth = self.depth
        self.lower(e, scope, active)
        self.depth = depth

    def lower(self, e, scope, active):
        a, error = self.asm, "arithmetic_error"
        if isinstance(e, A.Ident):
            if e.name in scope:
                a.op(LDX, 0, *scope[e.name])
            elif e.name == "U64_MAX":
                _load64(a, 2, (1 << 64) - 1)
                a.op(MOV, 0, 2)
            else:
                self.fail(e)
        elif isinstance(e, (A.IntLit, A.BoolLit)):
            value = int(e.value)
            if 0 <= value <= 0x7fffffff:
                a.op(MOVI, 0, i=value)
            else:
                _load64(a, 2, value)
                a.op(MOV, 0, 2)
        elif isinstance(e, A.Call):
            self.call(e.name, e.args, scope, active)
        elif isinstance(e, A.BinOp) and e.op in ("&&", "||"):
            done = a.fresh("logic.done")
            self.expr(e.left, scope, active)
            a.jmp(JEQI if e.op == "&&" else JNEI, 0, 0, done, 0)
            self.expr(e.right, scope, active)
            a.label(done)
        elif isinstance(e, A.If) and isinstance(e.otherwise, A.Block):
            no, done = a.fresh("if.no"), a.fresh("if.done")
            self.jump_false(e.cond, scope, active, no)
            for block, label in ((e.then, no), (e.otherwise, done)):
                if block.stmts or block.tail is None:
                    self.fail(block)
                self.expr(block.tail, scope, active)
                if label == no:
                    a.jmp(JA, 0, 0, done)
                a.label(label)
        elif isinstance(e, A.Compare) and len(e.ops) == 1:
            op, right = e.ops[0]
            self.pair(e.first, right, scope, active)
            yes, done = a.fresh("cmp.yes"), a.fresh("cmp.done")
            a.jmp({"==": JEQ, "!=": JNE, "<": JLT, "<=": JLE, ">": JGT, ">=": JGE}[op], 2, 0, yes)
            a.op(MOVI, 0, i=0)
            a.jmp(JA, 0, 0, done)
            a.label(yes); a.op(MOVI, 0, i=1); a.label(done)
        elif isinstance(e, A.BinOp) and e.op in ("+", "-", "*", "/"):
            self.pair(e.left, e.right, scope, active)
            if e.op == "+":
                a.op(ADD, 0, 2)
                a.jmp(JLT, 0, 2, error)
            elif e.op == "-":
                a.jmp(JLT, 2, 0, error)
                a.op(SUB, 2, 0); a.op(MOV, 0, 2)
            elif e.op == "*":
                a.op(MOV, 6, 2); a.op(MOV, 7, 0); a.op(MOVI, 8, i=1)
                a.call("md"); a.jmp(JNEI, 5, 0, error, 0)
            else:
                a.jmp(JEQI, 0, 0, error, 0)
                a.op(DIV, 2, 0); a.op(MOV, 0, 2)
        else:
            self.fail(e)

    def jump_false(self, e, scope, active, label):
        a = self.asm
        if isinstance(e, A.BinOp) and e.op == "&&":
            self.jump_false(e.left, scope, active, label)
            self.jump_false(e.right, scope, active, label)
        elif isinstance(e, A.BinOp) and e.op == "||":
            rhs, yes = a.fresh("or.rhs"), a.fresh("or.yes")
            self.jump_false(e.left, scope, active, rhs)
            a.jmp(JA, 0, 0, yes)
            a.label(rhs)
            self.jump_false(e.right, scope, active, label)
            a.label(yes)
        elif isinstance(e, A.Compare) and len(e.ops) == 1:
            op, right = e.ops[0]
            if op in ("==", "!=") and isinstance(right, A.IntLit) and right.value <= 0x7fffffff:
                self.expr(e.first, scope, active)
                a.jmp(JNEI if op == "==" else JEQI, 0, 0, label, right.value)
            else:
                depth = self.depth
                self.pair(e.first, right, scope, active)
                a.jmp({"==": JNE, "!=": JEQ, "<": JGE, "<=": JGT, ">": JLE, ">=": JLT}[op], 2, 0, label)
                self.depth = depth
        else:
            self.expr(e, scope, active)
            a.jmp(JEQI, 0, 0, label, 0)

    def pair(self, left, right, scope, active):
        if isinstance(left, A.Ident) and left.name in scope:
            self.expr(right, scope, active)
            self.asm.op(LDX, 2, *scope[left.name])
            return
        self.expr(left, scope, active)
        slot = self.slot()
        self.asm.op(STX, 10, 0, slot)
        self.expr(right, scope, active)
        self.asm.op(LDX, 2, 10, slot)


def _image(functions):
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp
    op(LDX, 2, 1, 0); jmp(JNEI, 2, 0, "reject_shape", 1)
    op(LDXB, 2, 1, 10); jmp(JNEI, 2, 0, "reject_shape", 1)
    op(LDX, 2, 1, 88); jmp(JNEI, 2, 0, "reject_shape", 24)
    op(LDX, 2, 1, IX); jmp(JNEI, 2, 0, "reject_shape", 24)
    for j in range(0, 32, 8):
        op(LDX, 2, 1, 48+j); op(LDX, 3, 1, PROG_ID+j)
        jmp(JNE, 2, 3, "reject_shape")

    op(LDX, 2, 1, TAG)
    for tag, label in ((INIT, "init"), (SWAP_X_FOR_Y, "xy"), (SWAP_Y_FOR_X, "yx")):
        _load64(asm, 3, tag); jmp(JEQ, 2, 3, label)
    jmp(JA, 0, 0, "arithmetic_error")

    def emit(name, *locations):
        scope = {f"a{i}": loc for i, loc in enumerate(locations)}
        args = [A.Ident(name=k) for k in scope]
        Expressions(asm, functions).call(name, args, scope)

    def abi(*offsets):
        return [(1, off) for off in offsets]

    asm.label("init")
    emit("init_error", *abi(KIND, ARG1, ARG2))
    jmp(JNEI, 0, 0, "ret")
    for f, slot in (("init_kind", -8), ("init_x", -16), ("init_y", -24)):
        emit(f, *abi(ARG1, ARG2))
        op(STX, 10, 0, slot)
    for off, slot in ((KIND, -8), (XOFF, -16), (YOFF, -24)):
        op(LDX, 0, 10, slot); op(STX, 1, 0, off)
    op(MOVI, 0, i=0); op(EXIT)

    for label, rin, rout in (("xy", XOFF, YOFF), ("yx", YOFF, XOFF)):
        asm.label(label)
        emit("swap_pre_error", *abi(KIND, ARG1))
        jmp(JNEI, 0, 0, "ret")
        emit("quote", *abi(rin, rout, ARG1))
        op(STX, 10, 0, -8)
        emit("swap_quote_error", (10, -8), *abi(rout, ARG2))
        jmp(JNEI, 0, 0, "ret")
        emit("next_in", *abi(rin, ARG1)); op(STX, 10, 0, -16)
        emit("next_out", (1, rout), (10, -8))
        op(LDX, 2, 10, -16)
        op(STX, 1, 2, rin); op(STX, 1, 0, rout)
        op(MOVI, 0, i=0); op(EXIT)

    asm.label("reject_shape"); op(MOVI, 0, i=ERR_SHAPE); op(EXIT)
    asm.label("arithmetic_error"); op(MOVI, 0, i=ERR_NO_LIQUIDITY)
    asm.label("ret"); op(EXIT)
    asm.label("md")
    emit_muldiv(asm, "md.fail", short=True)
    op(MOV, 0, 6); op(MOVI, 5, i=0); op(EXIT)
    asm.label("md.fail"); op(MOVI, 5, i=1); op(EXIT)

    from .sbpf_finance_wide import elf
    return elf(asm.code())


def compile_draft_amm(source):
    """Lower Crust kernels into the fixed 0tx sBPF ABI adapter."""
    module = parse_source(source)
    check_module(module)
    functions = {it.name: it for it in module.items if isinstance(it, A.FnDecl)}
    signatures = {"init_error": 3, "init_kind": 2, "init_x": 2, "init_y": 2,
                  "swap_pre_error": 2, "quote": 3, "swap_quote_error": 3,
                  "next_in": 2, "next_out": 2}
    for name, arity in signatures.items():
        fn = functions.get(name)
        if fn is None or [t for _, t in fn.params] != ["u64"] * arity or fn.ret_type != "u64":
            raise CompileError(f"draft AMM expects {name} with {arity} u64 inputs and u64 result")
    return _image(functions)
