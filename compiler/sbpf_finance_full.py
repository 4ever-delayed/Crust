"""Combine three reviewed Crust profiles behind one native ABI dispatcher."""
import struct

from .errors import CompileError
from .sbpf_finance import compile_finance
from .sbpf_finance_swap import compile_swap
from .sbpf_finance_wide import Asm, IX, LDX, EXIT, JGTI, JLTI, JA, MOVI, elf, prelude, compile_finance_wide

ROW = struct.Struct("<BBhi")
ELF_HEADER = 120

def common_tail(image):
    # Check every byte of the expected shared guard prefix before cutting it.
    # Rejection branches in the prefix must lead to a reject-and-return.
    p = Asm()
    prelude(p, "reject")
    p.label("reject")
    want = list(ROW.iter_unpack(p.code()))
    rows = list(ROW.iter_unpack(image[ELF_HEADER:]))
    if len(rows) <= len(want):
        raise CompileError("short finance profile")
    for i, (opcode, regs, off, imm) in enumerate(want):
        c, r, o, m = rows[i]
        if (c,r,m) != (opcode,regs,imm) :
            raise CompileError("finance ABI prefix differs")
        if opcode in (0x55,0x5d):
            dest = i+1+o
            if not len(want)<=dest<len(rows) or rows[dest][0]!=EXIT:
                # Other reviewed emitters use MOVI r0, 1 followed by exit.
                if not len(want)<=dest<len(rows)-1 or rows[dest]!=(MOVI,0,0,1) or rows[dest+1]!=(EXIT,0,0,0):
                    raise CompileError("finance prefix must branch to refusal")
            elif rows[dest]!=(EXIT,0,0,0):
                raise CompileError("unexpected refusal instruction")
        elif o != off:
            raise CompileError("finance prefix uses a different load offset")
    # Fail closed if any retained jump would target the removed prefix.
    # The maintained subset contains no calls; all branches are relative.
    for i, (c, _, off, _) in enumerate(rows[len(want):],len(want)):
        if c in (0x85, 0x8d):
            raise CompileError("unexpected call in finance profile")
        if (c & 7) in (5,6) and c != EXIT and not len(want) <= i+1+off < len(rows):
            raise CompileError("finance branch escapes its profile body")
    return rows[len(want):]

def compile_full(wide, heavy, small):
    from .parser import parse_source
    names = {f.name for f in parse_source(wide).items if hasattr(f,"name")}
    if "wallet_ok" not in names:
        raise CompileError("both Wallet and Claim profiles required")
    names = {f.name for f in parse_source(small).items if hasattr(f,"name")}
    if not {"available","block_fit","vested","rent_minimum","rent_allowed",
            "compute_budget","priority_score"} <= names:
        raise CompileError("all six lightweight operations required")
    parts = (
        ("wide", common_tail(compile_finance_wide(wide))),
        ("heavy", common_tail(compile_swap(heavy))),
        ("small", common_tail(compile_finance(small))),
    )
    a=Asm()
    prelude(a,"reject")
    a.op(LDX,2,1,IX+8)
    a.jmp(JLTI,2,0,"reject",1)
    a.jmp(JGTI,2,0,"reject",14)
    a.jmp(JLTI,2,0,"wide",3)
    a.jmp(JLTI,2,0,"heavy",9)
    a.jmp(JA,0,0,"small")
    a.label("reject")
    a.op(MOVI,0,i=1)
    a.op(EXIT)
    for name, rows in parts:
        a.label(name)
        for c,regs,off,imm in rows:
            a.op(c,regs&15,regs>>4,off,imm)
    return elf(a.code())
