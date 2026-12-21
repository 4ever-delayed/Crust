#!/usr/bin/env python3
"""Index-first Crust learnings knowledge base (Python 3 stdlib only).

Commands:
  search <query> [--max 5] [--open]
  validate
  append-handover <area> <text>
"""
from __future__ import annotations

import argparse
import datetime as _dt
import fcntl
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INDEX = "INDEX.md"
LEARNINGS = "learnings"
HANDOVERS = "handovers"

REQUIRED_FIELDS = ("id", "category", "scope", "verified_at", "evidence", "saves")
CATEGORIES = frozenset({"verification", "targets", "toolchain", "service", "safety", "workflow"})
SCOPES = frozenset({
    "all-crust-runs", "native-sbpf-v3", "ctc1-preview", "lean-proof",
    "crust-bot-hub", "external-input", "studio",
})
FORBIDDEN_FIELDS = frozenset({"confidence"})

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INDEX_LINE_RE = re.compile(r"^- `([^`]+)` \| ([^|]+?) \| ([^|]+?) \| (\S.*)$")
MAX_DEFAULT = 5
MAX_LIMIT = 5
MAX_HANDOVER_CHARS = 2000


# ----------------------------------------------------------------- index

def read_index(root: Path):
    """Return (entries, errors). entries: list of dicts in file order."""
    path = root / INDEX
    entries, errors = [], []
    if not path.is_file():
        return entries, [f"{INDEX}: missing"]
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        errors.append(f"{INDEX}: file does not end with a newline")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return entries, errors + [f"{INDEX}: not valid UTF-8"]
    seen = {}
    for lineno, line in enumerate(text.split("\n"), 1):
        if not line.startswith("- "):
            if "- `" in line and "` |" in line:
                errors.append(f"{INDEX}:{lineno}: lesson row not at start of line (merged line?)")
            continue
        if line.count("- `") > 1:
            errors.append(f"{INDEX}:{lineno}: merged index lines (more than one lesson on one line)")
            continue
        m = INDEX_LINE_RE.match(line)
        if not m:
            errors.append(f"{INDEX}:{lineno}: malformed index row (expected '- `<id>` | <category> | <scope> | <summary>')")
            continue
        lid, cat, scope, summary = (g.strip() for g in m.groups())
        if not ID_RE.match(lid):
            errors.append(f"{INDEX}:{lineno}: invalid id {lid!r}")
        if lid in seen:
            errors.append(f"{INDEX}:{lineno}: duplicate id {lid!r} (first at line {seen[lid]})")
        seen.setdefault(lid, lineno)
        entries.append({"id": lid, "category": cat, "scope": scope,
                        "summary": summary, "line": lineno, "raw": line})
    return entries, errors


# ------------------------------------------------------------- frontmatter

def parse_frontmatter(text: str):
    """Strict flat 'key: value' frontmatter. Returns (fields, errors)."""
    errors = []
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, ["missing frontmatter (file must start with '---')"]
    fields = {}
    closed = False
    for i in range(1, len(lines)):
        line = lines[i]
        if line.strip() == "---":
            closed = True
            break
        if not line.strip():
            errors.append(f"frontmatter line {i + 1}: blank line not allowed")
            continue
        if ":" not in line:
            errors.append(f"frontmatter line {i + 1}: expected 'key: value'")
            continue
        raw_key, value = line.split(":", 1)
        key, value = raw_key.strip(), value.strip()
        if raw_key != key or not re.fullmatch(r"[a-z_]+", key):
            errors.append(f"frontmatter line {i + 1}: invalid key {raw_key!r}")
            continue
        if key in fields:
            errors.append(f"frontmatter: duplicate key {key!r}")
        fields[key] = value
    if not closed:
        errors.append("frontmatter not closed with '---'")
    return fields, errors


def check_lesson(path: Path):
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {}, [f"{path.name}: cannot read ({exc.__class__.__name__})"]
    fields, fm_errors = parse_frontmatter(text)
    errors = [f"{path.name}: {e}" for e in fm_errors]
    for key in REQUIRED_FIELDS:
        if not fields.get(key):
            errors.append(f"{path.name}: missing or empty frontmatter field {key!r}")
    for key in fields:
        if key in FORBIDDEN_FIELDS:
            errors.append(f"{path.name}: field {key!r} is not allowed (use verified_at + evidence)")
        elif key not in REQUIRED_FIELDS:
            errors.append(f"{path.name}: unknown frontmatter field {key!r}")
    lid = fields.get("id", "")
    if lid and lid != path.stem:
        errors.append(f"{path.name}: id {lid!r} does not match filename")
    if lid and not ID_RE.match(lid):
        errors.append(f"{path.name}: invalid id {lid!r}")
    cat = fields.get("category")
    if cat and cat not in CATEGORIES:
        errors.append(f"{path.name}: unknown category {cat!r} (allowed: {', '.join(sorted(CATEGORIES))})")
    scope = fields.get("scope")
    if scope and scope not in SCOPES:
        errors.append(f"{path.name}: unknown scope {scope!r} (allowed: {', '.join(sorted(SCOPES))})")
    va = fields.get("verified_at")
    if va:
        ok = bool(DATE_RE.match(va))
        if ok:
            try:
                _dt.date.fromisoformat(va)
            except ValueError:
                ok = False
        if not ok:
            errors.append(f"{path.name}: verified_at {va!r} is not a YYYY-MM-DD date")
    return fields, errors


# -------------------------------------------------------------- validate

def validate(root: Path):
    entries, errors = read_index(root)
    ldir = root / LEARNINGS
    files = sorted(ldir.glob("*.md")) if ldir.is_dir() else []
    if not ldir.is_dir():
        errors.append(f"{LEARNINGS}/: missing")
    lessons = {}
    for f in files:
        fields, errs = check_lesson(f)
        errors += errs
        lessons[f.stem] = fields
    by_id = {e["id"]: e for e in entries}
    for stem in lessons:
        if stem not in by_id:
            errors.append(f"{LEARNINGS}/{stem}.md: no entry in {INDEX} (orphan lesson)")
    for lid, e in by_id.items():
        if lid not in lessons:
            errors.append(f"{INDEX}:{e['line']}: entry {lid!r} has no {LEARNINGS}/{lid}.md (missing lesson)")
            continue
        fields = lessons[lid]
        for key in ("category", "scope"):
            if fields.get(key) and fields[key] != e[key]:
                errors.append(f"{INDEX}:{e['line']}: {key} {e[key]!r} for {lid!r} differs from frontmatter {fields[key]!r}")
    return errors, len(entries), len(files)


# ---------------------------------------------------------------- search

def _tokens(q: str):
    return [t for t in re.split(r"\s+", q.strip().lower()) if t]


def search_index(root: Path, query: str):
    """Search INDEX.md only. Returns (matches, errors)."""
    entries, errors = read_index(root)
    toks = _tokens(query)
    if not toks:
        return [], errors
    scored = []
    for e in entries:
        hay = e["raw"].lower()
        hits = sum(1 for t in toks if t in hay)
        if hits:
            scored.append((len(toks) - hits, e))
    full = [e for s, e in scored if s == 0]
    chosen = full if full else [e for s, e in sorted(scored, key=lambda x: x[0])]
    return chosen, errors


def _safe_lesson_path(root: Path, lid: str):
    if not ID_RE.match(lid):
        return None
    base = (root / LEARNINGS).resolve()
    p = (base / f"{lid}.md").resolve()
    if p.parent != base or not p.is_file():
        return None
    return p


# -------------------------------------------------------------- handover

def _handover_path(root: Path, area: str) -> Path:
    if not isinstance(area, str) or not SLUG_RE.match(area):
        raise ValueError("invalid area: use 1-64 chars of lowercase letters, digits, '-' (no '/', '.', or '..')")
    base = root / HANDOVERS
    base.mkdir(parents=True, exist_ok=True)
    base_real = base.resolve()
    target = base_real / f"{area}.stand.md"
    if target.is_symlink():
        raise ValueError("refusing to write through a symlink")
    if target.resolve().parent != base_real:
        raise ValueError("path escapes handovers/")
    return target


def append_handover(root: Path, area: str, text: str, now: _dt.datetime | None = None) -> Path:
    text = " ".join(str(text).split())
    if not text:
        raise ValueError("empty handover text")
    if len(text) > MAX_HANDOVER_CHARS:
        raise ValueError(f"handover text longer than {MAX_HANDOVER_CHARS} characters")
    path = _handover_path(root, area)
    stamp = (now or _dt.datetime.now().astimezone()).isoformat(timespec="seconds")
    entry = f"- {stamp} {text}\n".encode("utf-8")
    lock_path = path.parent / ".handover.lock"
    lock_fd = os.open(lock_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            size = os.fstat(fd).st_size
            data = entry
            if size == 0:
                data = f"# Handover: {area}\n\n".encode("utf-8") + entry
            else:
                with open(path, "rb") as rf:
                    rf.seek(size - 1)
                    if rf.read(1) != b"\n":
                        data = b"\n" + entry
            view = memoryview(data)
            while view:
                n = os.write(fd, view)  # O_APPEND: always written at end of file
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)
    return path


# ------------------------------------------------------------------- cli

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="kb.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="search INDEX.md first")
    s.add_argument("query")
    s.add_argument("--max", type=int, default=MAX_DEFAULT, help="max lesson files to open (1-5, default 5)")
    s.add_argument("--open", action="store_true", help="also print up to --max matching lesson files")
    sub.add_parser("validate", help="validate index and lesson frontmatter")
    h = sub.add_parser("append-handover", help="append a timestamped handover entry")
    h.add_argument("area")
    h.add_argument("text")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()

    if a.cmd == "search":
        if not 1 <= a.max <= MAX_LIMIT:
            print(f"error: --max must be between 1 and {MAX_LIMIT}", file=sys.stderr)
            return 2
        matches, errors = search_index(root, a.query)
        for e in errors:
            print(f"warning: {e}", file=sys.stderr)
        if not matches:
            print(f"no index rows match {a.query!r}")
            return 1
        print(f"{len(matches)} index match(es) in {INDEX}:")
        for e in matches:
            print(e["raw"])
        if a.open:
            for e in matches[: a.max]:
                p = _safe_lesson_path(root, e["id"])
                print(f"\n===== {LEARNINGS}/{e['id']}.md =====")
                print(p.read_text(encoding="utf-8").rstrip("\n") if p else "(lesson file missing or unsafe path)")
            if len(matches) > a.max:
                print(f"\n({len(matches) - a.max} more match(es) not opened; narrow the query)")
        return 0

    if a.cmd == "validate":
        errors, n_idx, n_files = validate(root)
        if errors:
            for e in errors:
                print(f"FAIL: {e}")
            print(f"validate: {len(errors)} problem(s); {n_idx} index rows, {n_files} lesson files")
            return 1
        print(f"validate: OK ({n_idx} index rows, {n_files} lesson files, 1-to-1)")
        return 0

    if a.cmd == "append-handover":
        try:
            p = append_handover(root, a.area, a.text)
        except (ValueError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"appended to {HANDOVERS}/{p.name}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
