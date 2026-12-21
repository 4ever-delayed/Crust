"""Native Crust lowering for the 0tx draft-proof AMM replay spec.

One writable, program-owned 24-byte account ``[kind, x, y]`` and 24-byte
instruction data ``[tag, arg1, arg2]`` (all little-endian u64). ``tag`` is an
Anchor sha256-prefix discriminator; dispatch is on the full 64-bit value.
Errors are returned as ``InstructionError::Custom(code)`` (r0 = code on EXIT);
success returns r0 = 0 and writes the 24-byte account back. No syscalls, so no
``Program log:`` / ``Program data:`` output on any path.

Semantics: ``native/draft_amm_reference.py`` (the swap/init oracle).
Quote uses the shared exact 128-bit floor division ``md`` (from
``sbpf_finance_wide.emit_muldiv``), so ``net * out / (in + net)`` is exact.

Aligned Solana ABI offsets for a 24-byte account (verified against the
48-byte finance layout, whose ix-length field sits at 10392):
  account data  : OUT   = 96         kind@96  x@104  y@112
  ix-length     : IX    = 10368
  ix data       : IX+8  = 10376      tag@10376 arg1@10384 arg2@10392
  program id    : IX+32 = 10400
"""
import struct

from . import ast_nodes as A
from .errors import CompileError
from .parser import parse_source
from .typecheck import check_module
from .sbpf_finance_wide import (Asm, emit_muldiv,
                                LDX, LDXB, STX, ADD, SUB, MUL, DIV,
                                LSHI, RSHI, MOV, MOVI, OR, JA, JEQI, JNEI, JNE, EXIT)
from .sbpf_finance_amm import CallAsm, JEQ, JLT, JGE, CALL

# Discriminators and error codes (mirror of native/draft_amm_reference.py).
INIT = 7219264073434610652
SWAP_X_FOR_Y = 17307000065081790255
SWAP_Y_FOR_X = 1376161705249209404
POOL_HEADER = 13577703138238765809

ERR_SHAPE = 1
ERR_ALREADY_INIT = 2013
ERR_SLIPPAGE = 6000
ERR_ZERO_INPUT = 6001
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


def _image():
    asm = CallAsm()
    op, jmp = asm.op, asm.jmp

    # --- shape + ownership guards ---------------------------------------
    op(LDX, 2, 1, 0);   jmp(JNEI, 2, 0, "reject_shape", 1)     # one account
    op(LDXB, 2, 1, 10); jmp(JNEI, 2, 0, "reject_shape", 1)     # writable
    op(LDX, 2, 1, 88);  jmp(JNEI, 2, 0, "reject_shape", 24)    # 24 data bytes
    op(LDX, 2, 1, IX);  jmp(JNEI, 2, 0, "reject_shape", 24)    # 24 ix bytes
    for j in range(0, 32, 8):                                   # owner == program id
        op(LDX, 2, 1, 48 + j); op(LDX, 3, 1, PROG_ID + j); jmp(JNE, 2, 3, "reject_shape")

    # --- dispatch on the 64-bit tag -------------------------------------
    op(LDX, 2, 1, TAG)                       # r2 = tag
    _load64(asm, 3, INIT);        jmp(JEQ, 2, 3, "do_init")
    _load64(asm, 3, SWAP_X_FOR_Y); jmp(JEQ, 2, 3, "do_swap_x")
    _load64(asm, 3, SWAP_Y_FOR_X); jmp(JEQ, 2, 3, "do_swap_y")
    jmp(JA, 0, 0, "reject_noliq")            # unknown tag -> 6002

    # --- init -----------------------------------------------------------
    asm.label("do_init")
    op(LDX, 2, 1, KIND);  jmp(JNEI, 2, 0, "reject_already")    # kind != 0 -> 2013
    op(LDX, 2, 1, ARG1);  jmp(JEQI, 2, 0, "reject_zero")       # arg1 == 0 -> 6001
    op(LDX, 3, 1, ARG2);  jmp(JEQI, 3, 0, "reject_zero")       # arg2 == 0 -> 6001
    _load64(asm, 5, POOL_HEADER)
    op(STX, 1, 5, KIND); op(STX, 1, 2, XOFF); op(STX, 1, 3, YOFF)
    op(MOVI, 0, i=0); op(EXIT)

    # --- swaps: set (in_off, out_off) then fall into the shared body -----
    asm.label("do_swap_x")
    op(MOVI, 8, i=XOFF); op(MOVI, 9, i=YOFF); jmp(JA, 0, 0, "swap_body")
    asm.label("do_swap_y")
    op(MOVI, 8, i=YOFF); op(MOVI, 9, i=XOFF)

    asm.label("swap_body")
    # r8 = in_off, r9 = out_off (byte offsets into the account record)
    op(STX, 10, 8, -8); op(STX, 10, 9, -16)     # stash offsets across the md call
    op(LDX, 2, 1, KIND); _load64(asm, 3, POOL_HEADER); jmp(JNE, 2, 3, "reject_noliq")
    op(LDX, 6, 1, ARG1); jmp(JEQI, 6, 0, "reject_zero")        # amount == 0 -> 6001
    # net = amount - amount*3/1000
    op(MOV, 2, 6); op(MOVI, 0, i=3); op(MUL, 2, 0)
    op(MOVI, 0, i=1000); op(DIV, 2, 0)          # r2 = fee = amount*3/1000
    op(MOV, 7, 6); op(SUB, 7, 2)                # r7 = net
    # reserve_in (r0) + net -> r8 ; reserve_out -> r7arg... set md inputs
    op(ADD, 8, 1); op(LDX, 0, 8, 0)             # r0 = reserve_in  (r8 was in_off; +r1 = ptr)
    op(ADD, 9, 1); op(LDX, 3, 9, 0)             # r3 = reserve_out
    op(MOV, 6, 7)                               # r6 = net
    op(MOV, 8, 0); op(ADD, 8, 7)                # r8 = reserve_in + net
    op(MOV, 7, 3)                               # r7 = reserve_out
    asm.call("md")                              # r0 = floor(net*out/(in+net)), r5 = flag
    jmp(JNEI, 5, 0, "reject_noliq")             # quotient > u64 -> 6002
    jmp(JEQI, 0, 0, "reject_noliq")             # quote == 0 -> 6002
    # reload offsets/reserves (md clobbered r2-r9); keep quote in r0
    op(LDX, 8, 10, -8); op(ADD, 8, 1)           # r8 = &reserve_in
    op(LDX, 9, 10, -16); op(ADD, 9, 1)          # r9 = &reserve_out
    op(LDX, 3, 9, 0); jmp(JGE, 0, 3, "reject_noliq")   # quote >= reserve_out -> 6002
    op(LDX, 3, 1, ARG2); jmp(JLT, 0, 3, "reject_slip") # quote < minimum -> 6000
    # apply: reserve_in += amount ; reserve_out -= quote
    op(LDX, 2, 8, 0); op(LDX, 6, 1, ARG1); op(ADD, 2, 6); op(STX, 8, 2, 0)
    op(LDX, 3, 9, 0); op(SUB, 3, 0); op(STX, 9, 3, 0)
    op(MOVI, 0, i=0); op(EXIT)

    # --- reject exits (r0 = Custom code) --------------------------------
    asm.label("reject_shape");   op(MOVI, 0, i=ERR_SHAPE); op(EXIT)
    asm.label("reject_already"); op(MOVI, 0, i=ERR_ALREADY_INIT); op(EXIT)
    asm.label("reject_slip");    op(MOVI, 0, i=ERR_SLIPPAGE); op(EXIT)
    asm.label("reject_zero");    op(MOVI, 0, i=ERR_ZERO_INPUT); op(EXIT)
    asm.label("reject_noliq");   op(MOVI, 0, i=ERR_NO_LIQUIDITY); op(EXIT)

    # --- md: r0 = floor(r6*r7/r8), r5 = 0, or r5 = 1 on overflow/zero ----
    asm.label("md")
    emit_muldiv(asm, "md.fail", short=True, nonzero=True)
    op(MOV, 0, 6); op(MOVI, 5, i=0); op(EXIT)
    asm.label("md.fail"); op(MOVI, 5, i=1); op(EXIT)

    from .sbpf_finance_wide import elf
    return elf(asm.code())


def compile_draft_amm(source):
    """Type-check the canonical draft-AMM source, then emit the fixed image.
    The source documents the kernel; the image is its hand-verified lowering
    (checked byte-for-byte by native/draft_amm_replay.py against the oracle)."""
    module = parse_source(source)
    check_module(module)
    names = {it.name for it in module.items if isinstance(it, A.FnDecl)}
    required = {"init", "swap_x_for_y", "swap_y_for_x"}
    if not required.issubset(names):
        raise CompileError(
            "sbpf-draft-amm expects fns init, swap_x_for_y, swap_y_for_x")
    return _image()
