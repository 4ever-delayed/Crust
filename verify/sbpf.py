"""Crust Verify, bytecode front end: prove a compiled finance opcode for all inputs.

``prove(image, opcode)`` executes the shipped sBPF bytes symbolically.  The
nine instruction words and the six account words are unconstrained 64-bit
variables; every path through the program is explored with Z3 deciding
which branches are feasible.  At each exit the engine asks Z3 for an input
on which the program's result differs from the specification (accept or
reject, and on accept all six output words).  ``unsat`` on every path means
there is no such input: the bytes implement the specification for all
2^576 instruction inputs, not for a sample.

If an input is found it is returned as a counterexample and can be replayed
on the real VM (see ``test_verify``).

Scope, stated plainly:

* The object proved is the ELF text, not the compiler.
* The instruction semantics are this file's model of sBPF (64-bit ALU,
  unsigned and signed jumps, 8-byte loads and stores, internal calls).
  ``test_verify`` checks the model against LiteSVM on fresh inputs.
* The serialized input has the canonical shape the prelude accepts: one
  writable 48-byte account owned by the program and 80 instruction bytes.
  Other shapes are covered by replay tests, not by this proof.
* Compute units are not modelled.
* A path that exceeds the step bound, or a query Z3 cannot decide within the
  time limit, is reported as ``unknown``, never as proved.
"""
import struct
import time

import z3

MASK = (1 << 64) - 1
INPUT = 0x4_0000_0000
STACK = 0x2_0000_0000 + 0x1000
OUT, IX = 96, 10392
HEADER = 120


class Unsupported(Exception):
    pass


def bv(x):
    return z3.BitVecVal(x, 64) if isinstance(x, int) else x


def fold(e):
    """Return a Python int when the expression is a constant."""
    if isinstance(e, int):
        return e & MASK
    e = z3.simplify(e)
    return e.as_long() if z3.is_bv_value(e) else e


def sext(imm):
    return imm & MASK


def _alu(name, a, b):
    if isinstance(a, int) and isinstance(b, int):
        return {"add": a + b, "sub": a - b, "mul": a * b, "or": a | b, "and": a & b,
                "lsh": a << (b & 63), "rsh": a >> (b & 63),
                "div": a // b if b else 0, "mod": a % b if b else 0}[name] & MASK
    a, b = bv(a), bv(b)
    return fold({"add": lambda: a + b, "sub": lambda: a - b, "mul": lambda: a * b,
                 "or": lambda: a | b, "and": lambda: a & b,
                 "lsh": lambda: a << (b & 63), "rsh": lambda: z3.LShR(a, b & 63),
                 "div": lambda: z3.UDiv(a, b), "mod": lambda: z3.URem(a, b)}[name]())


def _signed(x):
    return x - (1 << 64) if x >> 63 else x


def _cmp(name, a, b):
    if isinstance(a, int) and isinstance(b, int):
        return {"eq": a == b, "ne": a != b, "gt": a > b, "ge": a >= b, "lt": a < b, "le": a <= b,
                "slt": _signed(a) < _signed(b)}[name]
    a, b = bv(a), bv(b)
    return z3.simplify({"eq": lambda: a == b, "ne": lambda: a != b, "gt": lambda: z3.UGT(a, b),
                        "ge": lambda: z3.UGE(a, b), "lt": lambda: z3.ULT(a, b),
                        "le": lambda: z3.ULE(a, b), "slt": lambda: a < b}[name]())


ALU = {0x0f: "add", 0x1f: "sub", 0x2f: "mul", 0x3f: "div", 0x4f: "or", 0x5f: "and",
       0x6f: "lsh", 0x7f: "rsh", 0x9f: "mod"}
JMP = {0x1d: "eq", 0x5d: "ne", 0x2d: "gt", 0x3d: "ge", 0xad: "lt", 0xbd: "le", 0xcd: "slt"}


def decode(text):
    return [struct.unpack_from("<BBhi", text, 8 * k) for k in range(len(text) // 8)]


def template(op_word, v, acct):
    """Serialized input the runtime builds for one 48-byte account and 80 ix bytes."""
    pid, key = bytes([42]) * 32, bytes([43]) * 32
    head = struct.pack("<Q4B4x32s32sQQ", 1, 0xFF, 0, 1, 0, key, pid, 10_000_000, 48)
    mem = {INPUT + 8 * i: struct.unpack_from("<Q", head, 8 * i)[0] for i in range(len(head) // 8)}
    for i, w in enumerate(acct):
        mem[INPUT + OUT + 8 * i] = w
    mem[INPUT + IX] = 80
    for i, w in enumerate([op_word, *v]):
        mem[INPUT + IX + 8 + 8 * i] = w
    for i in range(4):
        mem[INPUT + IX + 88 + 8 * i] = struct.unpack_from("<Q", pid, 8 * i)[0]
    return mem


class State:
    def __init__(self, mem):
        self.reg = [0] * 11
        self.reg[1], self.reg[10] = INPUT, STACK
        self.mem, self.pc, self.frames, self.steps = mem, 0, [], 0

    def fork(self):
        s = State.__new__(State)
        s.reg, s.mem, s.pc = list(self.reg), dict(self.mem), self.pc
        s.frames, s.steps = list(self.frames), self.steps
        return s


class Engine:
    def __init__(self, text, timeout_ms=60_000, max_steps=4000):
        self.code = decode(text)
        self.solver = z3.Solver()
        self.solver.set("timeout", timeout_ms)
        self.max_steps = max_steps
        self.paths = []           # (kind, r0, account words, path condition count)
        self.unknown = 0

    def feasible(self, cond):
        if z3.is_true(cond):
            return True
        if z3.is_false(cond):
            return False
        self.solver.push()
        self.solver.add(cond)
        r = self.solver.check()
        self.solver.pop()
        if r == z3.unknown:
            raise Unsupported("solver could not decide a branch")
        return r == z3.sat

    def load(self, s, addr, size):
        if not isinstance(addr, int):
            raise Unsupported("symbolic address")
        if size == 8:
            if addr not in s.mem:
                raise Unsupported(f"read of unwritten memory at {addr:#x}")
            return s.mem[addr]
        word = s.mem.get(addr & ~7)
        if not isinstance(word, int):
            raise Unsupported("byte load from symbolic memory")
        return (word >> (8 * (addr & 7))) & 0xFF

    def run(self, s, on_exit):
        """Depth-first exploration; solver assertions mirror the path condition."""
        while True:
            s.steps += 1
            if s.steps > self.max_steps:
                self.unknown += 1
                on_exit("unbounded", s)
                return
            op, regs, off, imm = self.code[s.pc]
            dst, src = regs & 15, regs >> 4
            R = s.reg
            if op == 0x18:                                   # lddw
                R[dst] = (imm & 0xFFFFFFFF) | ((self.code[s.pc + 1][3] & 0xFFFFFFFF) << 32)
                s.pc += 2
                continue
            if op == 0xb7:
                R[dst] = sext(imm)
            elif op == 0xbf:
                R[dst] = R[src]
            elif op in ALU or (op & 0x0f) == 0x07 and (op | 0x08) in ALU:
                name = ALU[op | 0x08]
                rhs = R[src] if op & 0x08 else sext(imm)
                if name in ("div", "mod"):
                    zero = _cmp("eq", rhs, 0)
                    if zero is True or (zero is not False and self.feasible(zero)):
                        if zero is True:
                            on_exit("fault", s)
                            return
                        t = s.fork()
                        self.solver.push(); self.solver.add(zero)
                        on_exit("fault", t)
                        self.solver.pop()
                        self.solver.add(z3.Not(zero))
                R[dst] = _alu(name, R[dst], rhs)
            elif op == 0x79:
                R[dst] = self.load(s, _alu("add", R[src], sext(off)), 8)
            elif op == 0x71:
                R[dst] = self.load(s, _alu("add", R[src], sext(off)), 1)
            elif op in (0x7b, 0x7a):
                addr = _alu("add", R[dst], sext(off))
                if not isinstance(addr, int) or addr & 7:
                    raise Unsupported("symbolic or unaligned store")
                s.mem[addr] = R[src] if op == 0x7b else sext(imm)
            elif op == 0x05:
                s.pc += off
            elif op in JMP or (op & 0x0f) == 0x05 and (op | 0x08) in JMP:
                cond = _cmp(JMP[op | 0x08], R[dst], R[src] if op & 0x08 else sext(imm))
                if cond is True or cond is False:
                    taken = cond
                elif z3.is_true(cond) or z3.is_false(cond):
                    taken = z3.is_true(cond)
                else:
                    yes, no = self.feasible(cond), self.feasible(z3.Not(cond))
                    if yes and no:
                        t = s.fork()
                        t.pc += off + 1
                        self.solver.push(); self.solver.add(cond)
                        self.run(t, on_exit)
                        self.solver.pop()
                        self.solver.add(z3.Not(cond))
                        taken = False
                    else:
                        taken = yes
                        self.solver.add(cond if yes else z3.Not(cond))
                if taken:
                    s.pc += off
            elif op == 0x85 and src == 1:                    # internal call, pc-relative
                s.frames.append((s.pc + 1, R[6:10], R[10]))
                R[10] = R[10] + 0x1000
                s.pc += imm
            elif op == 0x95:
                if s.frames:
                    ret, saved, fp = s.frames.pop()
                    R[6:10], R[10] = saved, fp
                    s.pc = ret
                    continue
                on_exit("exit", s)
                return
            else:
                raise Unsupported(f"opcode {op:#x} at {s.pc}")
            s.pc += 1


def prove(image, opcode, spec, timeout_ms=60_000, assume=None):
    """Prove the image against ``spec`` for one opcode (or ``None`` for unknown opcodes).

    ``spec(op, v)`` returns ``(accept, [six output words])`` as Z3 terms.
    Returns a dict with ``status`` in {"proved", "counterexample", "unknown"}.
    """
    started = time.time()
    v = [z3.BitVec(f"v{i}", 64) for i in range(1, 10)]
    acct = [z3.BitVec(f"account{i}", 64) for i in range(6)]
    op_word = opcode if isinstance(opcode, int) else z3.BitVec("op", 64)
    eng = Engine(image[HEADER:], timeout_ms)
    if opcode is None:
        eng.solver.add(z3.Or(op_word == 0, z3.UGT(op_word, 14)))
    if assume is not None:
        eng.solver.add(assume(v))
    accept, want = spec(op_word, v)
    result = dict(opcode=opcode, paths=0, accepting=0, rejecting=0, status="proved")

    def on_exit(kind, s):
        result["paths"] += 1
        if kind == "unbounded":
            if result["status"] == "proved":  # a counterexample already found stays final
                result["status"] = "unknown"
                result["reason"] = "a path exceeded the step bound"
            return
        if kind == "fault":
            ok = z3.BoolVal(False)
        else:
            r0 = bv(s.reg[0])
            words = [bv(s.mem[INPUT + OUT + 8 * i]) for i in range(6)]
            ok = r0 == 0
        if kind == "exit":
            good = z3.If(accept, z3.And(r0 == 0, *[w == x for w, x in zip(words, want)]), r0 == 1)
        else:
            good = z3.Not(accept)
        eng.solver.push()
        eng.solver.add(z3.Not(good))
        r = eng.solver.check()
        if r == z3.sat and result["status"] != "counterexample":
            m = eng.solver.model()
            val = lambda x: m.eval(x, model_completion=True).as_long()
            result["status"] = "counterexample"
            result["counterexample"] = dict(
                input=[val(bv(op_word))] + [val(x) for x in v],
                program=dict(kind=kind, r0=None if kind == "fault" else val(bv(s.reg[0])),
                             account=None if kind == "fault" else [val(w) for w in words]),
                spec=dict(accept=bool(z3.is_true(m.eval(accept, model_completion=True))),
                          account=[val(x) for x in want]))
        elif r == z3.unknown and result["status"] == "proved":
            result["status"] = "unknown"
            result["reason"] = "solver timeout on an exit condition"
        eng.solver.pop()
        eng.solver.push()
        eng.solver.add(ok)
        feasible_accept = eng.solver.check() == z3.sat
        eng.solver.pop()
        result["accepting" if feasible_accept else "rejecting"] += 1

    try:
        eng.run(State(template(op_word, v, acct)), on_exit)
    except Unsupported as e:
        if result["status"] == "proved":  # never overwrite a counterexample
            result["status"], result["reason"] = "unknown", str(e)
    result["seconds"] = round(time.time() - started, 2)
    return result


def execute(image, words, account=(MASK,) * 6, trace=None):
    """Run the model on concrete inputs: returns (accepted, six account words).

    ``trace``, if given, receives the program counter of every instruction.
    """
    eng = Engine(image[HEADER:])
    if trace is not None:
        code = eng.code

        class Traced(list):
            def __getitem__(self, pc):
                trace.append(pc)
                return code[pc]
        eng.code = Traced(code)
    out = {}

    def on_exit(kind, s):
        out["kind"], out["r0"] = kind, s.reg[0]
        out["account"] = tuple(s.mem[INPUT + OUT + 8 * i] for i in range(6))
    eng.run(State(template(words[0], list(words[1:]), list(account))), on_exit)
    ok = out["kind"] == "exit" and out["r0"] == 0
    return ok, out["account"] if ok else tuple(account)
