"""Rootbit × Crust bridge: translation, packaging, audit, peephole, LiteSVM."""
from __future__ import annotations

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

from compiler.rootbit_bridge import compile_rootbit, infer_kernel
from compiler.rootbit_pack import pack_artifact, unpack_verified
from compiler.rootbit_parse import parse_rootbit
from compiler.sbpf_finance_wide import elf as compact_elf
from compiler.sbpf_peep import optimize_elf
from crustcli.main import main
from native.rootbit_compare import add_liquidity_cases, compare_elfs, vault_cases
from verify.cu_report import decode_text, parse_elf
from verify.rootbit_audit import audit, profile_add_liquidity

ROOT = Path(__file__).resolve().parent
EX = ROOT / "examples" / "rootbit-bridge"
VAULT = EX / "vault_coverage.root"
ADD = EX / "add_liquidity.root"
PRORATA = EX / "prorata.root"
PRORATA_IR = EX / "prorata.ir.json"


def run_cli(argv):
    import contextlib
    import io
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def insn(op, dst=0, src=0, off=0, imm=0):
    return struct.pack("<BBhi", op, dst | (src << 4), off, imm)


class ParseTests(unittest.TestCase):
    def test_vault_coverage_shape(self):
        program = parse_rootbit(VAULT.read_text(encoding="utf-8"))
        self.assertEqual(program.name, "vault_coverage")
        self.assertEqual(infer_kernel(program), "wide-expr")

    def test_add_liquidity_maps_to_finance_full(self):
        program = parse_rootbit(ADD.read_text(encoding="utf-8"))
        self.assertEqual(infer_kernel(program), "finance-full")

    def test_hash_comments_and_fail_closed(self):
        parse_rootbit("# note\n" + VAULT.read_text(encoding="utf-8"))
        with self.assertRaises(Exception):
            parse_rootbit("program x\ninvoke foo\naccept\n")


class CompileTests(unittest.TestCase):
    def test_vault_emits_wide_expr_and_matches_native(self):
        result = compile_rootbit(VAULT)
        self.assertEqual(result["kernel"], "wide-expr")
        self.assertIn("gross - reserved", result["crust_source"].replace("(", "").replace(")", "")
                      or result["crust_source"])
        self.assertEqual(result["elf"][:4], b"\x7fELF")
        self.assertEqual(result["receipt"]["download"]["raw_elf_bytes"], len(result["elf"]))
        self.assertFalse(result["receipt"]["runtime"]["cu_measured"])

    def test_add_liquidity_emits_finance_full(self):
        result = compile_rootbit(ADD)
        self.assertEqual(result["kernel"], "finance-full")
        from compiler.sbpf_finance_full import compile_finance_full
        native = compile_finance_full((ROOT / "native/examples/finance_amm.crust").read_text())
        self.assertEqual(result["elf"], native)

    def test_json_ir_prorata(self):
        result = compile_rootbit(PRORATA_IR)
        self.assertEqual(result["kernel"], "wide-expr")
        self.assertIn("muldiv", result["crust_source"])

    def test_cli_compile_writes_three_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            code, stdout, err = run_cli([
                "rootbit-compile", str(VAULT), "--out-dir", str(out),
            ])
            self.assertEqual(code, 0, err)
            self.assertTrue((out / "vault_coverage.so").is_file())
            self.assertTrue((out / "vault_coverage.crust").is_file())
            receipt = json.loads((out / "vault_coverage.receipt.json").read_text())
            self.assertEqual(receipt["schema"], "crust/rootbit-compile/v1")
            self.assertIn("Runtime CU", receipt["runtime"]["note"])

    def test_missing_source_is_3(self):
        code, _, err = run_cli(["rootbit-compile", "/no/such.root", "--out", "/tmp/x.so"])
        self.assertEqual(code, 3)


class PackTests(unittest.TestCase):
    def test_round_trip_does_not_claim_cu(self):
        raw = compile_rootbit(VAULT)["elf"]
        packed, receipt = pack_artifact(raw)
        self.assertEqual(unpack_verified(packed, receipt["raw_elf"]["sha256"]), raw)
        self.assertFalse(receipt["runtime_cu_measured"])
        self.assertFalse(receipt["deployable_elf_bytes_changed"])
        self.assertEqual(receipt["kind"], "download-compression")

    def test_unpack_rejects_wrong_digest(self):
        raw = compile_rootbit(VAULT)["elf"]
        packed, _ = pack_artifact(raw)
        with self.assertRaises(Exception):
            unpack_verified(packed, "0" * 64)


class AuditAndPeepTests(unittest.TestCase):
    def test_audit_separates_cu_and_download_and_profiles_add_liquidity(self):
        elf = compile_rootbit(ADD)["elf"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "finance.so"
            path.write_bytes(elf)
            report = audit(elf_path=path, source_path=ADD)
        self.assertIn("runtime_cu", report)
        self.assertIn("download_size", report)
        self.assertIsNotNone(report["add_liquidity"]["entry_pc"])
        self.assertGreater(report["add_liquidity"]["instruction_count"], 5)
        self.assertTrue(report["add_liquidity"]["asm"])

    def test_add_liquidity_profile_on_decoded_image(self):
        elf = compile_rootbit(ADD)["elf"]
        image = parse_elf(elf)
        insns = decode_text(image["text"], version=image["sbpf_version"], functions=image["functions"])
        profile = profile_add_liquidity(insns, image)
        self.assertEqual(profile["opcode"], 5)
        self.assertTrue(any("ldxdw" in line for line in profile["asm"]))

    def test_peephole_removes_identity_mov_and_keeps_exit(self):
        code = b"".join([
            insn(0xB7, 0, imm=1),
            insn(0xBF, 2, 2),          # mov r2, r2
            insn(0x95),
        ])
        raw = compact_elf(code)
        new, report = optimize_elf(raw)
        self.assertGreaterEqual(report["removed_instructions"], 1)
        self.assertLess(len(new), len(raw))
        self.assertTrue(report["proof_recheck_required"])
        self.assertFalse(report["runtime_cu_measured"])

    def test_cli_audit_and_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            so = Path(tmp) / "vault.so"
            so.write_bytes(compile_rootbit(VAULT)["elf"])
            code, out, err = run_cli(["rootbit-audit", str(so)])
            self.assertEqual(code, 0, err)
            self.assertIn("runtime CU", out)
            gz = Path(tmp) / "vault.so.gz"
            code, out, err = run_cli(["rootbit-pack", str(so), "--out", str(gz)])
            self.assertEqual(code, 0, err)
            self.assertIn("Runtime CU is unchanged", out)


@unittest.skipUnless(__import__("importlib").util.find_spec("solders"), "Solders required")
class LiteSVMTests(unittest.TestCase):
    def test_vault_compile_fixtures_and_compare(self):
        crust = compile_rootbit(VAULT, fixtures=EX / "vault_coverage.fixtures.json")
        self.assertTrue(crust["receipt"]["litesvm"]["available"])
        self.assertEqual(crust["receipt"]["litesvm"]["mismatches"], 0)
        again = compile_rootbit(VAULT)["elf"]
        report = compare_elfs(crust["elf"], again, profile="vault-coverage", seed=4242, generated=8)
        self.assertEqual(report["output_mismatches"], 0)
        self.assertTrue(report["includes_rejections"])
        self.assertTrue(report["state_equivalence_checked"])
        self.assertGreater(report["before"]["summary"]["accepted"]["cases"], 0)
        self.assertGreater(report["before"]["summary"]["rejected"]["cases"], 0)

    def test_add_liquidity_litesvm_accept_and_reject(self):
        result = compile_rootbit(ADD, fixtures=EX / "add_liquidity.fixtures.json")
        self.assertEqual(result["receipt"]["litesvm"]["mismatches"], 0)
        self.assertTrue(result["receipt"]["runtime"]["cu_measured"])
        report = compare_elfs(
            result["elf"], result["elf"], profile="add-liquidity", seed=99, generated=8,
        )
        self.assertEqual(report["output_mismatches"], 0)
        self.assertTrue(report["includes_rejections"])
        cases = add_liquidity_cases(99, 4)
        self.assertTrue(all(len(item) == 80 for item in cases))

    def test_vault_cases_cover_underflow_stages(self):
        fixtures = vault_cases(518125, 20)
        self.assertEqual(len(fixtures), 13 + 40)
        from native.rootbit_compare import vault_oracle
        stages = {vault_oracle(item)[0] for item in fixtures}
        self.assertEqual(stages, {True, False})

    def test_peephole_verify_on_finance_identity(self):
        elf = compile_rootbit(ADD)["elf"]
        new, report = optimize_elf(elf)
        # Even a no-op rewrite must keep LiteSVM outputs identical.
        checked = compare_elfs(elf, new, profile="add-liquidity", seed=7, generated=4)
        self.assertEqual(checked["output_mismatches"], 0)
        self.assertEqual(hashlib.sha256(elf).hexdigest(), report["before"]["sha256"])


if __name__ == "__main__":
    unittest.main()
