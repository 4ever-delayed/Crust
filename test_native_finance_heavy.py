import hashlib
from pathlib import Path
import unittest

from compiler.errors import CompileError
from compiler.sbpf_finance_swap import compile_swap

ROOT = Path(__file__).resolve().parent

class NativeHeavyFinance(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / "native/examples/finance_swap.crust").read_text()

    def test_pinned_artifact(self):
        image = compile_swap(self.source)
        self.assertEqual(len(image), 18160)
        self.assertEqual(hashlib.sha256(image).hexdigest(),
                         "8d899c86cce420198f0d91c12b748a2fa5df3244272a293a35847c859f139fbf")

    def test_reject_changed_algorithm(self):
        with self.assertRaises(CompileError):
            compile_swap(self.source.replace("amount, x + amount", "amount, x"))

if __name__ == "__main__":
    unittest.main()
