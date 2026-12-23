"""Studio's five-minute path: build, prove, see a broken rule, and take a receipt the command line accepts."""
import json
import re
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from studio import sandbox
from tests.test_studio_safety import Server

ROOT = Path(__file__).resolve().parents[1]
BUDGET = (ROOT / "examples/programs/agent_budget.crust").read_text(encoding="utf-8")
PAGE = (ROOT / "studio/index.html").read_text(encoding="utf-8")
SCRIPT = (ROOT / "studio/studio.js").read_text(encoding="utf-8")
CHECK = "    require amount <= budget.limit - budget.spent;\n"


@unittest.skipUnless(find_spec("z3"), "needs z3-solver")
class ProveTest(Server):
    def prove(self, source):
        return self.post("/api/prove-program", {"source": source})

    def test_a_proof_comes_with_its_program_and_a_receipt_that_checks(self):
        from verify.program import check_receipt
        code, made = self.prove(BUDGET)
        self.assertEqual(code, 200, made)
        self.assertEqual((made["receipt"]["status"], made["evidence"]["proof"]["status"]), ("proved", "proved"))
        self.assertEqual(made["sha256"], made["receipt"]["elf_sha256"])
        self.assertEqual(made["evidence"]["built_twice"], "same bytes")
        self.assertEqual((made["filename"], made["idl"]["metadata"]["name"]), ("agent_budget.so", "agent_budget"))
        self.assertEqual(check_receipt(BUDGET, made["receipt"]), [])

    def test_a_broken_rule_comes_with_an_input_that_breaks_it(self):
        code, made = self.prove(BUDGET.replace(CHECK, ""))
        self.assertEqual((code, made["evidence"]["proof"]["status"]), (200, "failed"))
        broken = [r for r in made["receipt"]["rules"] if r["status"] != "proved"]
        self.assertEqual([(r["instruction"], r["status"]) for r in broken], [("spend", "broken")])
        self.assertIn("example", broken[0])

    def test_no_rules_is_not_shown_as_proved(self):
        code, made = self.prove("program t; instruction go(x: u64) { require x > 0; }")
        self.assertEqual((code, made["evidence"]["proof"]["status"]), (200, "bytes"))

    def test_other_files_and_mistakes_get_a_plain_answer(self):
        code, answer = self.prove("fn hello() -> str { \"hi\" }")
        self.assertEqual((code, "program name;" in answer["error"]), (422, True))
        self.assertIn("playground.crust:2:", self.prove("program t;\ninstruction go(x: u64) { require x; }")[1]["error"])

    def test_a_proof_that_takes_too_long_claims_nothing(self):
        with patch.object(sandbox, "WALL_SECONDS", 0.001), \
                patch.object(sandbox.run, "__kwdefaults__", {"wall_seconds": 0.001}):
            code, answer = self.prove(BUDGET)
        self.assertEqual(code, 422)
        self.assertIn("Nothing was proved", answer["error"])

    def test_proofs_count_towards_the_build_quota(self):
        self.assertEqual([self.prove("nope")[0] for _ in range(6)], [422] * 5 + [429])


class PageTest(unittest.TestCase):
    def test_every_part_the_script_uses_is_on_the_page(self):
        ids = set(re.findall(r'\bid="([^"]+)"', PAGE))
        used = set(re.findall(r'\$\("([^"]+)"\)', SCRIPT)) | {f"first-{n}" for n in (1, 2, 3, 4)}
        self.assertEqual(used - ids - set(re.findall(r'\.id = "([^"]+)"', SCRIPT)) - {"hero-wallet-btn"}, set())   # the script allows for that one being absent
        self.assertIn('<option value="sbpf-program">', PAGE)

    def test_the_line_the_page_removes_is_in_the_starter(self):
        self.assertIn(CHECK, BUDGET)
        self.assertIn(json.dumps(CHECK), SCRIPT)


if __name__ == "__main__":
    unittest.main()
