import hashlib
from pathlib import Path
import unittest
from compiler.errors import CompileError
from compiler.sbpf_finance_full import compile_full

ROOT=Path(__file__).resolve().parent/"native"/"examples"
def profiles():
    return [(ROOT/name).read_text() for name in ("finance_wide.crust","finance_swap.crust","finance.crust")]

class FinanceFullTests(unittest.TestCase):
    def test_integrated_binary_is_exact(self):
        elf=compile_full(*profiles())
        self.assertEqual(len(elf),22408)
        self.assertEqual(hashlib.sha256(elf).hexdigest(),"98800b21776755a403a6c64cceb12835d696bdf16044e07debca2bced519d263")

    def test_missing_subprofile_fails_closed(self):
        w,h,s=profiles()
        with self.assertRaises(CompileError):
            compile_full(w,h,s.split("fn priority_score",1)[0])
