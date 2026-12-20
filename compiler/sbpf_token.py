"""Specialized sBPF v3 no-account token arithmetic checker, NOT a token program."""
import struct
from .errors import CompileError
from .ir import lower_module
from .parser import parse_source
from .typecheck import check_module

ROLES = ("balance", "recipient", "amount", "nonce",
         "next_balance", "next_recipient", "next_nonce")
_REFERENCE = """fn token_transfer(balance: u64, recipient: u64, amount: u64, nonce: u64,
    next_balance: u64, next_recipient: u64, next_nonce: u64) -> bool {
    amount != 0 && amount <= balance && balance - amount == next_balance &&
    amount <= next_recipient && next_recipient - amount == recipient &&
    next_nonce != 0 && next_nonce - 1 == nonce
}"""


def _typed(source):
    module = parse_source(source)
    return lower_module(module, check_module(module))


def _offsets(source):
    candidate, reference = _typed(source), _typed(_REFERENCE)
    if candidate["policies"] or len(candidate["functions"]) != 1:
        raise CompileError("sbpf-token requires one canonical arithmetic predicate")
    f = candidate["functions"][0]
    names = tuple(p["name"] for p in f["params"])
    if len(names) != len(ROLES) or set(names) != set(ROLES):
        raise CompileError("sbpf-token requires seven named operands")
    for obj in (candidate, reference):
        obj["functions"][0]["params"].sort(key=lambda p: p["name"])
    if candidate != reference:
        raise CompileError("sbpf-token refuses noncanonical token arithmetic")
    return {role: 16 + 8 * names.index(role) for role in ROLES}


def compile_token(source):
    offsets = _offsets(source)
    rows, rejects = [], []
    def emit(op, dst=0, src=0, off=0, imm=0):
        rows.append((op, dst, src, off, imm))
    def reject(op, dst, src=0, imm=0):
        rejects.append(len(rows))
        emit(op, dst, src, imm=imm)
    def load(dst, role):
        emit(0x79, dst, 1, offsets[role])

    emit(0xb7, 0, imm=1)
    emit(0x79, 2, 1, 0)
    reject(0x55, 2, imm=0)
    emit(0x79, 2, 1, 8)
    reject(0x55, 2, imm=56)
    load(3, "amount")
    reject(0x15, 3, imm=0)
    for left, right in (("balance", "next_balance"), ("next_recipient", "recipient")):
        load(2, left)
        reject(0xad, 2, 3)
        emit(0x1f, 2, 3)
        load(4, right)
        reject(0x5d, 2, 4)
    emit(0xb7, 3, imm=1)
    load(2, "next_nonce")
    reject(0x15, 2, imm=0)
    emit(0x1f, 2, 3)
    load(4, "nonce")
    reject(0x5d, 2, 4)
    emit(0xb7, 0, imm=0)
    exit_index = len(rows)
    emit(0x95)
    for index in rejects:
        op, dst, src, _, imm = rows[index]
        rows[index] = (op, dst, src, exit_index - index - 1, imm)
    code = b"".join(struct.pack("<BBhi", op, dst | (src << 4), off, imm)
                    for op, dst, src, off, imm in rows)
    base = 1 << 32
    header = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01", 3, 247, 1,
                         base, 64, 0, 3, 64, 56, 1, 0, 0, 0)
    return header + struct.pack("<IIQQQQQQ", 1, 1, 120, base, base,
                                len(code), len(code), 8) + code
