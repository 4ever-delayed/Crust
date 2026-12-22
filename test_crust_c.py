"""Tests for the Crust C11 subset analyzer (crust_c/).

Covers deterministic IR, fail-closed rejection, the swap_quote
counterexample and verified fix, the capped debit profile, receipt tamper detection, and the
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
DEBIT = ROOT / "fixtures" / "crust-c" / "capped_debit"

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

    def _literal_fn(self, literal):
        return (
            "uint64_t f(void) { return " + literal + "; }\n"
        )

    def _literal_value(self, literal):
        ir = lower_text(self._literal_fn(literal))
        return evaluate(ir, "f", {})

    def test_rejects_octal_literals(self):
        for literal in ("010", "00", "07", "010ULL", "08", "09", "077"):
            with self.subTest(literal=literal):
                self._reject(self._literal_fn(literal), "octal literal")

    def test_rejects_binary_literals(self):
        for literal in ("0b10", "0B10", "0b10ULL"):
            with self.subTest(literal=literal):
                self._reject(self._literal_fn(literal), "binary literal")

    def test_accepts_zero_and_hex_literals(self):
        cases = {
            "0": 0,
            "0U": 0,
            "0ULL": 0,
            "0x10": 16,
            "0X10ULL": 16,
            "10": 10,
        }
        for literal, value in cases.items():
            with self.subTest(literal=literal):
                self.assertEqual(self._literal_value(literal), value)

    @unittest.skipUnless(find_gcc(), "gcc required")
    def test_integer_literals_match_gcc(self):
        import subprocess
        accepted = ("0", "0U", "0ULL", "0x10", "0X10ULL", "10", "16")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for literal in accepted:
                src = root / "lit.c"
                src.write_text(
                    "#include <stdint.h>\n"
                    "#include <stdio.h>\n"
                    "uint64_t f(void) { return " + literal + "; }\n"
                    "int main(void) { printf(\"%llu\\n\", "
                    "(unsigned long long)f()); return 0; }\n",
                    encoding="utf-8")
                exe = root / "lit"
                built = subprocess.run(
                    ["gcc", "-std=c11", "-O0", "-o", str(exe), str(src)],
                    capture_output=True, text=True)
                self.assertEqual(built.returncode, 0, built.stderr)
                ran = subprocess.run([str(exe)], capture_output=True, text=True)
                self.assertEqual(ran.returncode, 0, ran.stderr)
                gcc_value = int(ran.stdout.strip())
                self.assertEqual(self._literal_value(literal), gcc_value)

            octal = root / "octal.c"
            octal.write_text(
                "#include <stdint.h>\n"
                "#include <stdio.h>\n"
                "uint64_t f(void) { return 010; }\n"
                "int main(void) { printf(\"%llu\\n\", "
                "(unsigned long long)f()); return 0; }\n",
                encoding="utf-8")
            exe = root / "octal"
            built = subprocess.run(
                ["gcc", "-std=c11", "-O0", "-o", str(exe), str(octal)],
                capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(int(ran.stdout.strip()), 8)
            self._reject(self._literal_fn("010"), "octal literal")

    def test_check_c_cli_accepts_the_fixtures(self):
        for path in (BUGGY, FIXED):
            code, out, err = run_cli(["check-c", str(path), "--spec", str(SPEC), "--json"])
            self.assertEqual(code, 0, err)
            report = json.loads(out)
            self.assertEqual(report["functions"], ["swap_quote"])
            self.assertEqual(report["ir_sha256"], lower_text(path.read_text())["ir_sha256"])
        code, out, err = run_cli(["check-c", str(FIXED)])
        self.assertEqual(code, 0, err)
        self.assertIn("swap_quote(", out)

    def test_empty_and_missing_sources_do_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.c"
            empty.write_text("", encoding="utf-8")
            for argv in (["check-c", str(empty)],
                         ["prove-c", str(empty), "--spec", str(SPEC), "--out", str(Path(tmp) / "r")]):
                self.assertEqual(run_cli(argv)[0], 2, argv)
            self.assertEqual(run_cli(["check-c", str(Path(tmp) / "none.c")])[0], 3)

    def test_check_c_cli_rejects_unsupported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.c"
            path.write_text("#define X 1\nuint64_t f(uint64_t x) { return x; }\n")
            code, _, err = run_cli(["check-c", str(path)])
            self.assertEqual(code, 2)
            self.assertIn("preprocessor", err)
            self.assertIn(":1:", err)


@unittest.skipUnless(find_gcc(), "gcc required")
class DifferentialTests(unittest.TestCase):
    def test_runner_is_deterministic_and_passes(self):
        from crust_c.differential import run
        first = run(seed=7, functions=400, undefined_sample=20)
        self.assertTrue(first["result"]["passed"], first["result"]["failures"])
        self.assertEqual(first, run(seed=7, functions=400, undefined_sample=20))
        self.assertGreater(first["result"]["defined"]["cases"], 1000)

    def test_runner_fails_on_wrong_arithmetic(self):
        from unittest import mock

        from crust_c import differential, semantics
        original = semantics.Interpreter._binop

        def off_by_one(self, fn, expr, env, depth):
            value = original(self, fn, expr, env, depth)
            return value + 1 if expr["op"] == "mul" and value < 100 else value

        with mock.patch.object(semantics.Interpreter, "_binop", off_by_one):
            result = differential.run(seed=7, functions=200, undefined_sample=0)["result"]
        self.assertFalse(result["passed"])
        self.assertIn("source", result["failures"][0])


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


DEBIT_BODY = "uint64_t capped_debit(uint64_t balance, uint64_t amount) { %s }"
GUARD = "if (amount > balance) { return balance; } return balance - amount;"


def _profile(body, change=None, source=None):
    """The profile chosen for a debit body, with an optional edit to the spec."""
    from crust_c import profiles
    from crust_c.verify import _spec_from_obj
    spec = json.loads((DEBIT / "spec.json").read_text())
    if change:
        change(spec)
    text = "#include <stdint.h>\n" + (source or DEBIT_BODY % body)
    return profiles.match(lower_text(text), _spec_from_obj(spec))


class DebitProfileTests(unittest.TestCase):
    def test_accepts_only_the_exact_shape(self):
        self.assertFalse(_profile(GUARD)["refutes"])
        self.assertFalse(_profile("if (balance < amount) { return balance; } return balance - amount;")["refutes"])
        self.assertTrue(_profile("return balance - amount;")["refutes"])
        self.assertTrue(_profile("if (amount >= balance) { return balance; } return balance - amount;")["refutes"])
        for body in (
            "if (amount > balance) { return 0u; } return balance - amount;",
            "if (amount > balance) { return amount; } return balance - amount;",
            "if (amount > balance) { return balance; } return amount - balance;",
            "if (amount > balance) { return balance; } return balance + amount;",
            "if (amount < balance) { return balance; } return balance - amount;",
            "if (amount == balance) { return balance; } return balance - amount;",
            "if (amount > balance) { return balance; } else { return balance - amount; }",
            "if (amount > balance) { return balance; } return balance - amount - 1u;",
            "if (amount > 100u) { return balance; } return balance - amount;",
            "if (amount > balance) { return balance; } if (amount > 9u) { return balance; } return balance - amount;",
            "uint64_t left = balance - amount; if (amount > balance) { return balance; } return left;",
        ):
            with self.subTest(body=body):
                self.assertIsNone(_profile(body))
        for source in (
            (DEBIT_BODY % GUARD).replace("uint64_t", "uint32_t"),
            (DEBIT_BODY % GUARD).replace("uint64_t", "int64_t"),
            "uint64_t capped_debit(uint64_t amount, uint64_t balance) { %s }" % GUARD,
            "uint64_t capped_debit(uint64_t balance, uint64_t amount, uint64_t cap) { %s }" % GUARD,
        ):
            with self.subTest(source=source):
                self.assertIsNone(_profile(None, source=source))

    def test_accepts_only_the_exact_spec(self):
        def put(key, value):
            return lambda spec: spec.__setitem__(key, value)
        for change in (
            lambda spec: spec.pop("refusal"),
            put("refusal", {"when": "amount >= balance", "result": "balance"}),
            put("refusal", {"when": "amount > balance", "result": "0"}),
            put("result", "balance - amount - 1"),
            put("preconditions", ["amount <= balance"]),
            put("safe_region", ["amount <= balance"]),
        ):
            self.assertIsNone(_profile(GUARD, change))
        for bad in ("amount > balance", {"when": "amount > balance"}, {"when": "amount", "result": "balance"},
                    {"when": "amount > balance", "result": "balance", "lean": "by trivial"}):
            with self.assertRaises(CError):
                _profile(GUARD, put("refusal", bad))

    def test_quote_profile_ignores_no_refusal_rule(self):
        """A refusal the quote theorem does not mention must not be accepted."""
        from crust_c import profiles
        from crust_c.spec import load_spec
        ir, spec = lower_text(FIXED.read_text()), load_spec(SPEC)
        self.assertEqual(profiles.match(ir, spec)["name"], "constant-product-quote")
        spec["refusal_asts"] = (("cmp", ">", ("id", "amount_in"), ("num", 1)), ("num", 0))
        self.assertIsNone(profiles.match(ir, spec))

    def test_check_c_reports_when_no_profile_applies(self):
        code, out, _ = run_cli(["check-c", str(DEBIT / "capped_debit.c"), "--spec", str(DEBIT / "spec.json")])
        self.assertEqual(code, 0)
        self.assertIn("success_debits, refusal_unchanged, matches_spec", out)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "other.c"
            source.write_text("#include <stdint.h>\n" + DEBIT_BODY % "return balance;")
            code, out, _ = run_cli(["check-c", str(source), "--spec", str(DEBIT / "spec.json")])
        self.assertEqual(code, 0)
        self.assertIn("outside every proof profile", out)


@unittest.skipUnless(find_lean() and find_gcc(), "lean and gcc required")
class DebitProofTests(unittest.TestCase):
    def test_proves_the_debit_and_replays_the_boundaries(self):
        receipt = prove_file(DEBIT / "capped_debit.c", DEBIT / "spec.json")["receipt"]
        self.assertEqual(receipt["verdict"], "verified")
        self.assertEqual([(o["name"], o["verdict"]) for o in receipt["obligations"]],
                         [("success_debits", "proved"), ("refusal_unchanged", "proved"), ("matches_spec", "proved")])
        got = [(*w["inputs"].values(), w["c_output"], w["spec_output"]) for w in receipt["witnesses"][:3]]
        self.assertEqual(got, [(1000, 0, 1000, 1000), (1000, 1000, 0, 0), (1000, 1001, 1000, 1000)])
        self.assertEqual(verify_receipt(receipt)[0], 0)

        for change in (
            lambda r: r["roles"].update(balance="amount", amount="balance"),
            lambda r: r.pop("profile"),
            lambda r: r["spec"]["refusal"].update(result="0"),
            lambda r: r["spec"].pop("refusal"),
            lambda r: r["obligations"][1].update(statement=": True"),
            lambda r: r["obligations"].pop(),
            lambda r: r["witnesses"].pop(),
        ):
            edited = json.loads(json.dumps(receipt))
            change(edited)
            self.assertNotEqual(verify_receipt(edited)[0], 0)

    def test_refutes_the_two_wrong_versions(self):
        for name, inputs, c_out, want in (
            ("unguarded", {"balance": 1000, "amount": 1001}, 2**64 - 1, 1000),
            ("refuses_exact", {"balance": 1000, "amount": 1000}, 1000, 0),
        ):
            receipt = prove_file(DEBIT / f"capped_debit_{name}.c", DEBIT / "spec.json")["receipt"]
            self.assertEqual((receipt["verdict"], receipt["summary"]["proved"]), ("refuted", 0))
            witness = receipt["obligations"][0]["witness"]
            self.assertEqual((witness["inputs"], witness["c_output"], witness["spec_output"]), (inputs, c_out, want))
            self.assertTrue(witness["ubsan_silent"])

    def test_parameter_names_never_reach_lean(self):
        rename = lambda s: s.replace("balance", "theorem").replace("amount", "wrapSub")
        with tempfile.TemporaryDirectory() as tmp:
            source, spec = Path(tmp) / "a.c", Path(tmp) / "a.json"
            source.write_text(rename((DEBIT / "capped_debit.c").read_text()))
            spec.write_text(rename((DEBIT / "spec.json").read_text()))
            receipt = prove_file(source, spec)["receipt"]
        self.assertEqual(receipt["verdict"], "verified")
        self.assertEqual(receipt["roles"], {"balance": "theorem", "amount": "wrapSub"})

    def test_missing_boundary_or_broken_proof_makes_no_claim(self):
        from unittest import mock
        from crust_c import debit
        with tempfile.TemporaryDirectory() as tmp:
            out, short = Path(tmp) / "receipt.json", Path(tmp) / "short.json"
            spec = json.loads((DEBIT / "spec.json").read_text())
            spec["witnesses"].pop(2)
            short.write_text(json.dumps(spec))
            argv = ["prove-c", str(DEBIT / "capped_debit.c"), "--out", str(out), "--spec"]
            code, text, err = run_cli([*argv, str(short)])
            self.assertEqual((code, text, out.exists()), (2, "", False))
            self.assertIn("one above the balance", err)
            good = debit._proofs()
            for broken in (good.replace("theorem debit_refusal", "theorem renamed"),
                           good.replace("exact Nat.sub_add_cancel h", "rfl"),
                           good.replace("exact Nat.sub_add_cancel h", "sorry")):
                self.assertNotEqual(broken, good)
                with mock.patch.object(debit, "_proofs", lambda: broken):
                    code, text, err = run_cli([*argv, str(DEBIT / "spec.json")])
                self.assertEqual((code, text, out.exists()), (2, "", False), err)
