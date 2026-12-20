import unittest
from pathlib import Path
from dionysus import parse, emit

SOURCE = Path(__file__).with_name("unlock.dio").read_text()

class SyntaxTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse(SOURCE), ("unlock", 1_000_000))

    def test_emit(self):
        self.assertIn("def policy_unlock : Dionysus.Policy := ⟨1000000⟩", emit(SOURCE))

    def test_reject(self):
        for bad in [SOURCE.replace("edgenet","mainnet"), SOURCE.replace("finalized","confirmed"),
                    SOURCE.replace("1000000","0"), SOURCE.replace("1000000",str(2**64)),
                    SOURCE.replace("bind request;",""), SOURCE.replace("unlock","policy"),
                    SOURCE + "\nimport Unsafe"]:
            with self.subTest(source=bad), self.assertRaises(ValueError):
                parse(bad)


class CapabilityTests(unittest.TestCase):
    def test_all_24_combinations_fail_closed_except_one(self):
        from adapters import Chain, Capability, negotiate
        for chain in Chain:
            for cap in Capability:
                for mode in ("fixture", "live"):
                    with self.subTest(chain=chain, cap=cap, mode=mode):
                        if chain is Chain.SOLANA and cap is Capability.PAYMENT_OBSERVATION and mode == "fixture":
                            self.assertEqual(negotiate(chain, cap, mode=mode), "solana.edgenet.fixture")
                        else:
                            with self.assertRaises(NotImplementedError):
                                negotiate(chain, cap, mode=mode)

    def test_unknown_capability(self):
        from adapters import Chain, negotiate
        with self.assertRaises(ValueError):
            negotiate(Chain.SOLANA, "weak-fallback", mode="fixture")

if __name__ == "__main__":
    unittest.main()
