"""Isolated checks for exact wide muldiv and the native Claim (opcode 2) image."""
from pathlib import Path
import importlib.util
import random
import struct
import unittest

from compiler.errors import CompileError
from compiler.sbpf_finance_wide import (CHUNK, SMALL_BITS, compile_finance_wide,
                                        muldiv_probe_image)

SRC = Path(__file__).with_name("native").joinpath("examples/finance_wide.crust").read_text()
U = 2**64 - 1
EDGES = [0, 1, 2, 3, 2**21 - 1, 2**21, 2**32 - 1, 2**32, 2**32 + 1, 2**42 - 1,
         2**42, 2**42 + 1, 2**63 - 1, 2**63, U - 1, U]


def muldiv(a, b, d):
    if d == 0 or a * b // d > U:
        return None
    return a * b // d


def claim(paid, raised, used, purchased):
    if not (raised > 0 and paid <= raised and used <= raised):
        return None
    return (1, paid * purchased // raised, paid * (raised - used) // raised, 0, 0, 0)


def small_share(a, x, d):
    """The three-division path, with every intermediate checked against u64."""
    def w(v):
        assert 0 <= v <= U, v
        return v
    ah, al, br = a >> CHUNK, a & ((1 << CHUNK) - 1), x % d
    t = w(ah * br)
    return w(w(a * (x // d)) + w((t // d) << CHUNK) + w(w(((t % d) << CHUNK)) + w(al * br)) // d)


class WideSourceTest(unittest.TestCase):
    def test_source_scope(self):
        image = compile_finance_wide(SRC)
        self.assertEqual(image, compile_finance_wide(SRC + "\n// reproducible\n"))
        for bad in (SRC.replace("paid <= raised", "paid < raised"),
                    SRC.replace("raised - used", "raised"),
                    SRC.replace("muldiv(paid, purchased, raised)", "muldiv(purchased, paid, raised)"),
                    SRC + "\nfn extra() -> u64 { 0 }",
                    SRC + "\nfn muldiv(a: u64, b: u64, d: u64) -> u64 { a }"):
            with self.assertRaises(CompileError):
                compile_finance_wide(bad)

    def test_small_divisor_identity(self):
        rng = random.Random(4202)
        top = 2**SMALL_BITS - 1
        cases = [(a, x, d) for d in (1, 2, 2**21, top - 1, top) for a in (0, 1, d // 2, d - 1, d)
                 for x in (0, 1, d - 1, d, d + 1, U - 1, U)]
        for _ in range(20000):
            d = rng.randint(1, top)
            cases.append((rng.randint(0, d), rng.getrandbits(rng.randint(1, 64)), d))
        for a, x, d in cases:
            self.assertEqual(small_share(a, x, d), a * x // d, (a, x, d))


@unittest.skipUnless(importlib.util.find_spec("solders"), "native replay extra required")
class WideRuntimeTest(unittest.TestCase):
    def runner(self, image):
        from solders.account import Account
        from solders.instruction import AccountMeta, Instruction
        from solders.keypair import Keypair
        from solders.litesvm import LiteSVM
        from solders.pubkey import Pubkey
        from solders.transaction import Transaction
        from solders.transaction_metadata import TransactionMetadata
        vm = LiteSVM()
        payer = Keypair.from_seed(bytes(range(32)))
        vm.airdrop(payer.pubkey(), 10**12)
        pid, key = Pubkey.from_bytes(bytes([42]) * 32), Pubkey.from_bytes(bytes([43]) * 32)
        vm.add_program(pid, image)
        origin = Account(10_000_000, b"\xff" * 48, pid)

        def run(payload):
            vm.expire_blockhash()
            vm.set_account(key, origin)
            ix = Instruction(pid, payload, [AccountMeta(key, False, True)])
            tx = Transaction.new_signed_with_payer([ix], payer.pubkey(), [payer], vm.latest_blockhash())
            ok = isinstance(vm.send_transaction(tx), TransactionMetadata)
            return ok, struct.unpack("<6Q", bytes(vm.get_account(key).data))
        return run

    def check(self, run, payload, expected):
        ok, out = run(payload)
        if expected is None:
            self.assertFalse(ok, payload.hex())
            self.assertEqual(out, (U,) * 6, "rejection must leave the account unchanged")
        else:
            self.assertTrue(ok, payload.hex())
            self.assertEqual(out, expected)

    def test_muldiv_helper(self):
        run = self.runner(muldiv_probe_image())
        rng = random.Random(1701)
        cases = [(a, b, d) for a in EDGES for b in EDGES for d in EDGES]
        cases += [(2**64 - 1, 2**64 - 1, 2**64 - 1), (2**63, 2, 1), (2**63, 2, 2),
                  (2**32, 2**32, 1), (2**32, 2**32, 2), (0xFFFFFFFF00000001, 0xFFFFFFFF, 0xFFFFFFFF00000000)]
        for _ in range(1500):
            a, b, d = (rng.getrandbits(rng.choice([1, 16, 31, 32, 33, 48, 63, 64])) for _ in range(3))
            cases.append((a, b, d))
            if d:  # quotient pinned at the u64 boundary, with a remainder
                target = rng.choice([U, U - 1, rng.getrandbits(64)]) * d + rng.randrange(d)
                a = rng.randrange(1, 2**64)
                if target // a <= U:
                    cases.append((a, target // a, d))
        for a, b, d in cases:
            q = muldiv(a, b, d)
            self.check(run, struct.pack("<10Q", 0, a, b, d, *[0] * 6),
                       None if q is None else (1, q, U, U, U, U))

    def test_claim(self):
        run = self.runner(compile_finance_wide(SRC))
        rng = random.Random(2202)
        cases = [(a, b, c, d) for a in EDGES for b in EDGES for c in (0, 1, b, U) for d in (0, 1, 2**42, U)]
        cases += [(1, 3, 2, 5), (1, 10, 11, 5), (0, 0, 0, U), (4, 3, 0, U), (3, 3, 3, U)]
        for _ in range(3000):
            b = rng.getrandbits(rng.choice([1, 21, 22, 32, 41, 42, 43, 48, 63, 64]))
            a = rng.choice([0, b, rng.randint(0, b), rng.randint(0, b), rng.getrandbits(64)])
            c = rng.choice([0, b, rng.randint(0, b), rng.randint(0, b), rng.getrandbits(64)])
            d = rng.choice([0, U, rng.getrandbits(64), rng.getrandbits(rng.randint(1, 64))])
            cases.append((a, b, c, d))
        seen = {"small": 0, "wide": 0, "reject": 0}
        for a, b, c, d in cases:
            expected = claim(a, b, c, d)
            seen["reject" if expected is None else "small" if b < 2**SMALL_BITS else "wide"] += 1
            self.check(run, struct.pack("<10Q", 2, a, b, c, d, *[0] * 5), expected)
        self.assertTrue(all(n > 500 for n in seen.values()), seen)
        valid = struct.pack("<10Q", 2, 1, 3, 2, 5, *[0] * 5)
        self.check(run, valid, (1, 1, 0, 0, 0, 0))
        self.check(run, valid[:-1], None)
        for other in (0, 1, 3, 9, 10, 14, 15):
            self.check(run, struct.pack("<10Q", other, 1, 3, 2, 5, *[0] * 5), None)


if __name__ == "__main__":
    unittest.main()
