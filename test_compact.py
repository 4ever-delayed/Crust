import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from compiler.compact import compact_source
from compiler.errors import CompileError
from compiler.spec import parse_spec_source
from crustcli.main import _watch_compact

ROOT = Path(__file__).resolve().parent


class CompactionTests(unittest.TestCase):
    def test_four_specs_preserve_all_statements(self):
        for path in sorted((ROOT / "chains/examples").glob("*.crust")):
            with self.subTest(path=path.name):
                source = path.read_text(encoding="utf-8")
                compact = compact_source(source)
                a, b = map(parse_spec_source, [source, compact])
                self.assertEqual((a.name, a.chain), (b.name, b.chain))
                self.assertEqual(
                    [(o.name, o.statement, o.proof, o.fidelity) for o in a.obligations],
                    [(o.name, o.statement, o.proof, o.fidelity) for o in b.obligations])
                self.assertLess(len(compact.encode()), len(source.encode()))
                self.assertEqual(compact_source(compact), compact)

    def test_preserves_quotes_unicode_and_token_boundaries(self):
        self.assertEqual(compact_source('foo 2 / / = > "∀ // \\n" // note\n'),
                         'foo 2/ /= >"∀ // \\n"')
        with self.assertRaises(CompileError):
            compact_source('"unterminated')

    def test_watch_recovers_after_incomplete_edit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "draft.crust"
            path.write_text('"start')
            gen = _watch_compact(path, interval=0)
            self.assertEqual(next(gen)["status"], "invalid")
            path.write_text('"start" // draft')
            self.assertEqual(next(gen)["source"], '"start"')
            path.unlink()
            self.assertEqual(next(gen)["status"], "unavailable")
            path.write_text("a b")
            self.assertEqual(next(gen)["source"], "a b")
            gen.close()

    def test_cli_explain_and_compact(self):
        source = "chains/examples/solana_transfer.crust"
        base = [sys.executable, "-m", "crustcli"]
        exp = json.loads(subprocess.check_output(base + ["explain", source, "--json"], cwd=ROOT))
        self.assertEqual(exp["verdict"], "not_checked")
        self.assertFalse(exp["bytecode_verified"])
        self.assertFalse(exp["on_chain_verified"])
        self.assertEqual(len(exp["proof_goals"]), 5)
        compact = subprocess.check_output(base + ["compact", source], cwd=ROOT)
        report = json.loads(subprocess.check_output(base + ["compact", source, "--json"], cwd=ROOT))
        self.assertEqual(compact, report["source"].encode())
        self.assertEqual(len(compact), report["compact_bytes"])


if __name__ == "__main__":
    unittest.main()
