# Contributing to Crust

Crustaceans everywhere are welcome to give feedback. You don't need to write
Lean or run the software to spot unclear docs, suggest a synthetic example,
or tell us what would make Studio easier to use.

## For everyone

- Use the [public issue templates](https://github.com/Solizardking/Crust/issues/new/choose)
  for general bugs, docs feedback, and language or fixture proposals.
- Include the affected page or revision, what you expected, and a small
  synthetic example if helpful. Report security concerns privately per
  [SECURITY.md](SECURITY.md).
- If you'd like to submit a patch, ask a maintainer to confirm permission
  and contribution terms before starting. Public visibility is not an
  open-source license. The [proprietary license](LICENSE) remains in effect.

Follow the [community conduct guide](CODE_OF_CONDUCT.md).

## For authorized collaborators

1. Use a branch; do not push directly to main.
2. Read [language semantics](docs/language.md), [interop boundaries](INTEROP.md),
   [P0](P0.md), and [P1](P1.md).
3. Start with a minimal synthetic fixture and explain the expected behavior.
4. Preserve exact protection requirements, amount units, evidence categories,
   deterministic semantics, and the independent checker boundary.
5. Include tests, discuss any specification change, and open a small PR.
6. Report exactly what was checked and what remains unverified.

Run locally from the root (Python 3.10+):

    python3 -m unittest -v
    python3 -m unittest discover -s conformance/tests -p 'check_*.py' -v
    python3 -m studio

For the PQ lane, install the pinned dependency in an isolated environment and
run the Shield tests and detached demo in DEVELOPER-PREVIEW.md. For proof
changes, replay the exact pinned Lean toolchain using P0.md and P1.md, audit
axioms, and retain the relevant logs/digests for review.

## Contribution priorities

- Compiler diagnostics, documentation, accessibility, and examples.
- Typed language/stdlib conformance cases and deterministic receipt replay.
- Negative fixtures for independent PQ, encryption, finality, and boundary requests.
- Chain-specific fixture vocabularies and reviewed proof obligations.

No production keys, signatures for real payment intents, secrets, private
witnesses, live transactions, or sensitive chain evidence in examples or tests.
Keep external network actions opt-in. A successful fixture, hash, RPC identity
response, or generated Lean artifact is not a deployed-code correctness claim.

Security-sensitive findings should follow [SECURITY.md](SECURITY.md), not an
ordinary issue. Review the [release gates](RELEASE-CHECKLIST.md) before exposing
any source or preview to a public audience.
