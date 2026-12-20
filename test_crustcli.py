"""Tests for the crust client CLI (crustcli/): exit-code conventions
(0 ok, 2 invalid, 3 unverifiable/failed) and the honesty rule that a
receipt with open obligations is never summarized as verified."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from crustcli.main import main
from prover.engine import find_lean

ROOT = Path(__file__).resolve().parent
SOLANA = ROOT / "chains" / "examples" / "solana_transfer.crust"

FALSE_SPEC = """spec false_claim {
  chain solana;
  obligation impossible {
    statement: "∀ (a b : Nat), a * b = b * a";
  }
}
"""


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_check_ok(self):
        code, out, _ = run_cli(["check", str(SOLANA)])
        self.assertEqual(code, 0)
        self.assertIn("ok", out)

    def test_check_existing_language_still_works(self):
        code, _, _ = run_cli(["check", str(ROOT / "unlock.crust")])
        self.assertEqual(code, 0)
        code, _, _ = run_cli(["check", str(ROOT / "stdlib" / "amounts.crust")])
        self.assertEqual(code, 0)

    def test_check_invalid_is_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.crust"
            bad.write_text("spec x {\n  chain dogecoin;\n}\n")
            code, _, _ = run_cli(["check", str(bad)])
            self.assertEqual(code, 2)

    def test_check_missing_file_is_3(self):
        code, _, _ = run_cli(["check", "/nonexistent/nope.crust"])
        self.assertEqual(code, 3)

    def test_compile_chain_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run_cli(["compile", str(SOLANA), "--chain",
                                  "solana", "--out-dir", tmp])
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / "solana_transfer.lean").is_file())
            manifest = json.loads(
                (Path(tmp) / "solana_transfer.obligations.json").read_text())
            self.assertEqual(manifest["schema"], "crust/obligations/v1")
            self.assertEqual(len(manifest["obligations"]), 5)


@unittest.skipUnless(find_lean(), "lean toolchain not available")
class CliProveVerifyTests(unittest.TestCase):
    def test_prove_and_verify_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt_path = str(Path(tmp) / "receipt.json")
            code, out, _ = run_cli(["prove", str(SOLANA), "--out",
                                    receipt_path])
            self.assertEqual(code, 0)
            self.assertIn("VERIFIED: 5/5", out)
            code, out, _ = run_cli(["verify", receipt_path])
            self.assertEqual(code, 0, out)

    def test_prove_false_spec_is_3_and_never_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "false.crust"
            path.write_text(FALSE_SPEC)
            code, out, _ = run_cli(["prove", str(path)])
            self.assertEqual(code, 3)
            self.assertIn("NOT VERIFIED", out)
            self.assertNotIn("VERIFIED: ", out.replace("NOT VERIFIED", ""))

    def test_verify_tampered_receipt_is_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt_path = Path(tmp) / "receipt.json"
            code, _, _ = run_cli(["prove", str(SOLANA), "--out",
                                  str(receipt_path)])
            self.assertEqual(code, 0)
            receipt = json.loads(receipt_path.read_text())
            receipt["summary"]["proved"] = 99
            receipt_path.write_text(json.dumps(receipt))
            code, _, _ = run_cli(["verify", str(receipt_path)])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
