"""Tests for the Crust C11 subset analyzer (crust_c/).

Covers deterministic IR, fail-closed rejection, the swap_quote
counterexample and verified fix, receipt tamper detection, and the
crust/c-obligations/v1 manifest.
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from crust_c.canon import canonical_bytes
from crust_c.errors import CError
from crust_c.frontend import lower_text
from crust_c.prove import find_lean, prove_file
from crust_c.replay import find_gcc
from crust_c.semantics import evaluate
from crust_c.verify import verify_receipt
from crustcli.main import main

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "crust-c" / "swap_quote"
BUGGY = FIXTURE / "swap_quote_buggy.c"
FIXED = FIXTURE / "swap_quote_fixed.c"
SPEC = FIXTURE / "spec.json"

WITNESS = {
    "amount_in": 10000000000,  # pragma: allowlist secret
    "reserve_in": 1000000000,  # pragma: allowlist secret
    "reserve_out": 10000000000,  # pragma: allowlist secret
}


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class FrontendTests(unittest.TestCase):
    def test_ir_is_deterministic(self):
        text = BUGGY.read_text(encoding="utf-8")
        first = lower_text(text)
        second = lower_text(text)
        self.assertEqual(first, second)
        self.assertEqual(first["schema"], "crust/c-ir/v1")
        body = {k: v for k, v in first.items() if k != "ir_sha256"}
        import hashlib
        digest = hashlib.sha256(canonical_bytes(body)).hexdigest()
        self.assertEqual(first["ir_sha256"], digest)
        self.assertEqual(len(first["source_sha256"]), 64)

    def test_witness_interpreter_values(self):
        buggy = evaluate(lower_text(BUGGY.read_text()), "swap_quote", WITNESS)
        fixed = evaluate(lower_text(FIXED.read_text()), "swap_quote", WITNESS)
        self.assertEqual(buggy, 680608899)
        self.assertEqual(fixed, 9088422971)

    def test_bounded_for_and_const_buffer(self):
        src = """
#include <stdint.h>
static const uint64_t TAPS[4] = {1, 2, 3, 4};
uint64_t tap_sum(void) {
  uint64_t acc = 0;
  for (uint64_t i = 0; i < 4; i++) {
    acc = acc + TAPS[i];
  }
  return acc;
}
"""
        ir = lower_text(src)
        self.assertEqual(evaluate(ir, "tap_sum", {}), 10)
        self.assertEqual(lower_text(src)["ir_sha256"], ir["ir_sha256"])

    def _reject(self, src, needle):
        with self.assertRaises(CError) as caught:
            lower_text(src)
        self.assertIn(needle, str(caught.exception))
        self.assertRegex(str(caught.exception), r"^\d+:\d+:")

    def test_rejects_heap(self):
        self._reject("uint64_t f(uint64_t x) { return malloc(x); }\n", "heap")

    def test_rejects_macro(self):
        self._reject("#define X 1\nuint64_t f(uint64_t x) { return x; }\n", "preprocessor")

    def test_rejects_float(self):
        self._reject("float f(void) { return 0; }\n", "floating-point")

    def test_rejects_recursion(self):
        self._reject("uint64_t f(uint64_t x) { return f(x); }\n", "recursion")

    def test_rejects_varargs(self):
        self._reject("uint64_t f(uint64_t x, ...) { return x; }\n", "varargs")

    def test_rejects_function_pointer(self):
        self._reject(
            "uint64_t f(uint64_t (*p)(uint64_t)) { return 0; }\n",
            "function pointers")

    def test_check_c_cli_rejects_unsupported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.c"
            path.write_text("#define X 1\nuint64_t f(uint64_t x) { return x; }\n")
            code, _, err = run_cli(["check-c", str(path)])
            self.assertEqual(code, 2)
            self.assertIn("preprocessor", err)
            self.assertIn(":1:", err)


@unittest.skipUnless(find_lean() and find_gcc(), "lean and gcc required")
class ProveTests(unittest.TestCase):
    def test_buggy_witness_replay_and_lean_refutation(self):
        result = prove_file(BUGGY, SPEC)
        receipt = result["receipt"]
        self.assertEqual(receipt["schema"], "crust/c-verification-receipt/v1")
        self.assertEqual(receipt["verdict"], "refuted")
        self.assertFalse(receipt["summary"]["verified"])
        witness = receipt["witnesses"][0]
        self.assertEqual(witness["c_output"], 680608899)
        self.assertEqual(witness["spec_output"], 9088422971)
        self.assertEqual(witness["ubsan_exit_code"], 0)
        self.assertTrue(witness["ubsan_silent"])
        obligation = receipt["obligations"][0]
        self.assertEqual(obligation["verdict"], "refuted")
        self.assertEqual(obligation["theorem"], "swap_quote_counterexample")
        self.assertEqual(obligation["axioms"], [])
        self.assertNotIn("sorry", receipt["lean_artifact"])
        self.assertIn("swap_quote_counterexample", receipt["lean_artifact"])

    def test_fixed_proof_axioms_and_verify(self):
        result = prove_file(FIXED, SPEC)
        receipt = result["receipt"]
        self.assertEqual(receipt["verdict"], "verified")
        self.assertEqual(receipt["summary"]["proved"], 3)
        names = [o["name"] for o in receipt["obligations"]]
        self.assertEqual(names, ["division_defined", "matches_spec", "safe_region_equiv"])
        allowed = {"propext", "Classical.choice", "Quot.sound"}
        for obligation in receipt["obligations"]:
            self.assertEqual(obligation["verdict"], "proved")
            self.assertTrue(set(obligation["axioms"]) <= allowed)
            self.assertFalse(obligation["sorry"])
        self.assertNotIn("sorryAx", receipt["lean_artifact"])
        witness = receipt["witnesses"][0]
        self.assertEqual(witness["c_output"], 9088422971)
        self.assertEqual(witness["spec_output"], 9088422971)
        code, messages = verify_receipt(receipt)
        self.assertEqual(code, 0, messages)

    def test_verify_c_tamper_detection(self):
        receipt = prove_file(FIXED, SPEC)["receipt"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            path.write_text(json.dumps(receipt), encoding="utf-8")
            code, out, _ = run_cli(["verify-c", str(path)])
            self.assertEqual(code, 0, out)
            receipt["source_sha256"] = "0" * 64
            path.write_text(json.dumps(receipt), encoding="utf-8")
            code, _, _ = run_cli(["verify-c", str(path)])
            self.assertEqual(code, 2)
            receipt["source_sha256"] = prove_file(FIXED, SPEC)["receipt"]["source_sha256"]
            receipt["obligations"][1]["verdict"] = "refuted"
            path.write_text(json.dumps(receipt), encoding="utf-8")
            code, _, _ = run_cli(["verify-c", str(path)])
            self.assertEqual(code, 2)

    def test_obligations_manifest_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            receipt_path = Path(tmp) / "receipt.json"
            manifest_path = Path(tmp) / "obligations.json"
            code, out, err = run_cli([
                "prove-c", str(FIXED), "--spec", str(SPEC),
                "--out", str(receipt_path),
                "--obligations-out", str(manifest_path),
            ])
            self.assertEqual(code, 0, out + err)
            manifest = json.loads(manifest_path.read_text())
            self.assertEqual(manifest["schema"], "crust/c-obligations/v1")
            self.assertEqual(len(manifest["source_sha256"]), 64)
            self.assertEqual(len(manifest["ir_sha256"]), 64)
            self.assertTrue(manifest["lean_context"].startswith("import Std.Tactic"))
            self.assertEqual(len(manifest["obligations"]), 3)
            for item in manifest["obligations"]:
                for key in ("lean_context", "statement", "statement_sha256",
                            "source_sha256", "ir_sha256"):
                    self.assertIn(key, item)
                self.assertEqual(item["source_sha256"], manifest["source_sha256"])
                self.assertEqual(item["ir_sha256"], manifest["ir_sha256"])
                self.assertTrue(item["statement"].startswith("(") or item["statement"].startswith(":"))
            receipt = json.loads(receipt_path.read_text())
            self.assertEqual(receipt["schema"], "crust/c-verification-receipt/v1")

    def test_prove_c_buggy_cli_is_not_verified(self):
        code, out, _ = run_cli([
            "prove-c", str(BUGGY), "--spec", str(SPEC),
        ])
        self.assertEqual(code, 3)
        self.assertIn("NOT VERIFIED", out)
        self.assertIn("680608899", out)
        self.assertIn("9088422971", out)
        self.assertNotIn("VERIFIED: ", out.replace("NOT VERIFIED", ""))
