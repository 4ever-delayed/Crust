"""Tests for kb.py (stdlib unittest)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kb  # noqa: E402


def run_cli(*args, root=None):
    cmd = [sys.executable, str(HERE / "kb.py")]
    if root is not None:
        cmd += ["--root", str(root)]
    cmd += list(args)
    return subprocess.run(cmd, capture_output=True, text=True)


def row_ids(stdout):
    ids = []
    for line in stdout.splitlines():
        if line.startswith("- `"):
            ids.append(line.split("`")[1])
    return ids


class KBCopy(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="crust-kb-test-"))
        self.root = self.tmp / "kb"
        shutil.copytree(HERE, self.root, ignore=shutil.ignore_patterns("__pycache__", "handovers"))
        (self.root / "handovers").mkdir(exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lesson(self, name):
        return self.root / "learnings" / name

    def assertInvalid(self, needle):
        errors, _, _ = kb.validate(self.root)
        self.assertTrue(errors, "validate unexpectedly passed")
        self.assertTrue(any(needle in e for e in errors), f"{needle!r} not in {errors}")
        p = run_cli("validate", root=self.root)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)


class SearchTests(unittest.TestCase):
    def test_offline_cargo(self):
        p = run_cli("search", "offline cargo")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(row_ids(p.stdout), ["offline-cargo-registry-blocker"])

    def test_exact_elf(self):
        p = run_cli("search", "exact-ELF")
        self.assertEqual(p.returncode, 0, p.stderr)
        ids = row_ids(p.stdout)
        self.assertIn("lean-exact-elf-vs-model", ids)
        self.assertTrue(set(ids) <= {"lean-exact-elf-vs-model", "four-stage-separation"}, ids)

    def test_proxy_ip(self):
        p = run_cli("search", "proxy IP")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(row_ids(p.stdout), ["hub-auth-and-proxy-ip"])

    def test_search_reads_index_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            shutil.copy(HERE / "INDEX.md", root / "INDEX.md")  # no learnings/ dir at all
            matches, errors = kb.search_index(root, "proxy IP")
            self.assertEqual([m["id"] for m in matches], ["hub-auth-and-proxy-ip"])
            self.assertEqual(errors, [])

    def test_open_respects_max(self):
        p = run_cli("search", "crust", "--open", "--max", "2")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertLessEqual(p.stdout.count("===== learnings/"), 2)
        p = run_cli("search", "crust", "--max", "6")
        self.assertEqual(p.returncode, 2)

    def test_no_match(self):
        p = run_cli("search", "zzzz-no-such-term")
        self.assertEqual(p.returncode, 1)


class ValidateTests(KBCopy):
    def test_repo_passes(self):
        errors, n_idx, n_files = kb.validate(HERE)
        self.assertEqual(errors, [])
        self.assertEqual(n_idx, n_files)
        self.assertTrue(6 <= n_files <= 8, n_files)
        p = run_cli("validate")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_copy_passes(self):
        self.assertEqual(kb.validate(self.root)[0], [])

    def test_missing_frontmatter_field(self):
        f = self.lesson("lean-exact-elf-vs-model.md")
        lines = [l for l in f.read_text().split("\n") if not l.startswith("evidence:")]
        f.write_text("\n".join(lines))
        self.assertInvalid("missing or empty frontmatter field 'evidence'")

    def test_missing_verified_at(self):
        f = self.lesson("four-stage-separation.md")
        f.write_text("\n".join(l for l in f.read_text().split("\n") if not l.startswith("verified_at:")))
        self.assertInvalid("missing or empty frontmatter field 'verified_at'")

    def test_bad_verified_at(self):
        f = self.lesson("four-stage-separation.md")
        f.write_text(f.read_text().replace("verified_at: 2026-12-21", "verified_at: yesterday"))
        self.assertInvalid("is not a YYYY-MM-DD date")

    def test_no_frontmatter(self):
        f = self.lesson("hub-auth-and-proxy-ip.md")
        f.write_text("# no frontmatter\n")
        self.assertInvalid("missing frontmatter")

    def test_confidence_rejected(self):
        f = self.lesson("hub-auth-and-proxy-ip.md")
        f.write_text(f.read_text().replace("saves:", "confidence: 0.9\nsaves:", 1))
        self.assertInvalid("'confidence' is not allowed")

    def test_unknown_category(self):
        f = self.lesson("target-classification-before-benchmarks.md")
        f.write_text(f.read_text().replace("category: targets", "category: gotcha"))
        self.assertInvalid("unknown category 'gotcha'")

    def test_unknown_scope(self):
        f = self.lesson("target-classification-before-benchmarks.md")
        f.write_text(f.read_text().replace("scope: native-sbpf-v3", "scope: alle"))
        self.assertInvalid("unknown scope 'alle'")

    def test_missing_index_entry_orphan_lesson(self):
        idx = self.root / "INDEX.md"
        idx.write_text("".join(l for l in idx.read_text().splitlines(True) if "hub-auth-and-proxy-ip" not in l))
        self.assertInvalid("orphan lesson")

    def test_index_entry_without_lesson(self):
        self.lesson("hub-auth-and-proxy-ip.md").unlink()
        self.assertInvalid("missing lesson")

    def test_merged_index_lines(self):
        idx = self.root / "INDEX.md"
        text = idx.read_text()
        lines = text.split("\n")
        i = next(n for n, l in enumerate(lines) if l.startswith("- `four-stage"))
        lines[i] = lines[i] + lines[i + 1]  # drop the newline between two rows
        del lines[i + 1]
        idx.write_text("\n".join(lines))
        self.assertInvalid("merged index lines")

    def test_missing_trailing_newline(self):
        idx = self.root / "INDEX.md"
        idx.write_text(idx.read_text().rstrip("\n"))
        self.assertInvalid("does not end with a newline")

    def test_category_mismatch(self):
        idx = self.root / "INDEX.md"
        idx.write_text(idx.read_text().replace("| toolchain | ctc1-preview |", "| safety | ctc1-preview |"))
        self.assertInvalid("differs from frontmatter")


class HandoverTests(KBCopy):
    def test_three_appends_no_duplication(self):
        for n in ("first entry", "second entry", "third entry"):
            p = run_cli("append-handover", "hub", n, root=self.root)
            self.assertEqual(p.returncode, 0, p.stderr)
        text = (self.root / "handovers" / "hub.stand.md").read_text()
        entries = [l for l in text.splitlines() if l.startswith("- ")]
        self.assertEqual(len(entries), 3, text)
        for n in ("first entry", "second entry", "third entry"):
            self.assertEqual(text.count(n), 1, text)
        self.assertEqual(text.count("# Handover: hub"), 1)
        self.assertTrue(entries[0].endswith("first entry") and entries[2].endswith("third entry"))
        self.assertTrue(text.endswith("\n"))

    def test_direct_api_appends(self):
        for i in range(5):
            kb.append_handover(self.root, "kb", f"entry {i}")
        text = (self.root / "handovers" / "kb.stand.md").read_text()
        self.assertEqual(len([l for l in text.splitlines() if l.startswith("- ")]), 5)

    def test_rejects_traversal(self):
        outside = self.tmp / "evil.stand.md"
        for area in ("../evil", "../../evil", "..", "a/../../evil", "/tmp/evil", "Hub", "a.b", ""):
            p = run_cli("append-handover", area, "x", root=self.root)
            self.assertEqual(p.returncode, 2, f"{area!r}: {p.stdout}{p.stderr}")
            with self.assertRaises(ValueError):
                kb.append_handover(self.root, area, "x")
        self.assertFalse(outside.exists())
        self.assertFalse((self.root / "evil.stand.md").exists())
        self.assertEqual(list((self.root / "handovers").glob("*.stand.md")), [])

    def test_rejects_symlink(self):
        victim = self.tmp / "victim.txt"
        victim.write_text("keep\n")
        (self.root / "handovers" / "link.stand.md").symlink_to(victim)
        p = run_cli("append-handover", "link", "x", root=self.root)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(victim.read_text(), "keep\n")

    def test_rejects_empty_text(self):
        p = run_cli("append-handover", "hub", "   ", root=self.root)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
