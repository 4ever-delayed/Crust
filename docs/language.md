# Crust language and compiler

Crust is its own language: authors write `.crust` source, the compiler
(`compiler/`, pure Python stdlib) checks it and emits typed IR, Python,
or — via the original P0 path in `crust.py` — Lean declarations for
the independent checker. Lean is not the language runtime, and a
compiled policy is not a proof about deployed bytecode.

## Source grammar

A `.crust` file is a sequence of items of two kinds.

### Policy declarations (the P0 grammar, unchanged)

Fixed field order, every field mandatory, exactly as `unlock.crust`:

```
policy <name> {
  chain solana.edgenet;
  asset sol;
  amount <positive u64, no leading zeros> lamports;
  recipient quote;
  finality finalized;
  pq_signature none | pq_required;
  encryption none | aead_required | pq_aead_required;
  boundary public_fixture | isolated;
  bind request;
}
```

The compiler validates a policy exactly the way `crust.parse()` and
`core.lower()` do: the grammar admits only `solana.edgenet` / `sol` /
`quote` / `finalized` / `request`, and the protection request must pass
the `adapters.negotiate()` selection gate — only the combination
(fixture mode, no PQ signature, no encryption, public fixture boundary)
is selectable. Anything else is a compile error with a source position,
never a silent downgrade.

### Function declarations (the core-language layer)

```
fn name(param: type, ...) -> type { ... }
```

Types: `u64`, `bool`, `str`. Statements: `let` (optional annotation),
`return`, expression statements, and a final tail expression.
Expressions: integer/string/bool literals, identifiers, calls,
`if … else` (an `else` is required unless the `if` is a statement whose
block returns), `match` with literal / binding / `_` wildcard arms
(a wildcard or binding arm is required — non-exhaustive matches are a
compile error), `&&`, `||`, `!`, chained comparisons
(`lo <= x <= hi` means `lo <= x && x <= hi`, each operand evaluated
once), and `+ - * / %` on `u64`.

Semantics that matter:

- **Checked arithmetic.** `u64` arithmetic traps on overflow,
  underflow and division by zero. It never wraps. `U64_MAX` is a
  builtin constant; `trap(msg)` aborts with a message; `assert(cond)`
  traps when the condition is false.
- **Fail closed.** Unknown identifiers/functions, type mismatches,
  duplicate bindings (shadowing is not permitted), oversized integer
  literals and duplicate match patterns are compile errors carrying
  `file:line:col`.
- **Determinism.** Compiling the same source twice yields identical
  bytes for both backends.

## Compiler usage

From the repository root (Python 3.10+, no dependencies):

```
python3 -m compiler check unlock.crust
python3 -m compiler compile unlock.crust --target ir-json --out unlock.ir.json
python3 -m compiler compile unlock.crust --target python  --out unlock.py
```

Exit status is 0 on success, 1 on any compile error (diagnostic on
stderr). The IR is `crust/ir/v1`: policies in `core.py`'s shapes
(`{"name", "amount": {"atoms"}}` plus the target profile and the full
protection request) and functions as typed expression trees.

### Backends

- **ir-json** — the typed IR described above.
- **python** — for function modules, a function-by-function translation
  with checked-arithmetic helpers; for policy modules, the policy as
  data plus a self-contained runtime reproducing `core.step` /
  `core.evaluate` / `core.recheck` on plain dicts (quote and evidence
  as dicts, state as a tuple of `(target, receipt_id)` pairs). Receipts
  produced by compiled Python are byte-identical to the interpreter's,
  digests included; the differential tests in `test_compiler.py` prove
  this for acceptance, replay, every mismatch class, all four targets
  and live-mode refusal. The generated policy runtime assumes
  well-typed dict inputs — `core.py`'s dataclass type checks have no
  dict-level counterpart.

`compiler.interp` is the reference interpreter for the function layer;
the Python backend must agree with it on every input, and
`test_compiler.py` / `test_stdlib.py` run both on every case.

## Standard library (`stdlib/`, written in Crust)

| Module | Contents |
| --- | --- |
| `amounts.crust` | `checked_add/sub/mul`, `add_within`, `in_range` (chained comparison), `saturating_add/sub`, `min_u64`, `max_u64` |
| `policy.crust` | `selectable` (the `adapters.negotiate` decision as Crust code — tested against the full 96-combination matrix), `finality_for`, `permits`, `live_permitted`, `fixture_mode` |
| `receipt.crust` | Receipt-v1 constants (`receipt_schema`, `receipt_claim`, `receipt_mode`), `kernel_proof_attached`, `chain_anchor_attached`, `verdict_accepted`, `verdict_class` |
| `chains.crust` | `profile_asset`, `profile_evidence`, `profile_executes`, `validate_fixture` (tested against `core.validate_fixture`), `require_fixture` |

## NOT yet supported (honest list)

- No other policy grammar: no other chains/assets/finality kinds in
  policy declarations, no policy composition, no imports between `.crust`
  files (stdlib modules are standalone; consumers vendor copies).
- No aggregates: no records, tuples, lists, enums or generics in the
  function layer; no string operations beyond equality; no loops
  (recursion only); no closures; no shadowing.
- No new backends for policy/function modules: no sBPF, EVM, Wasm or
  native code generation, and no self-hosting claim. The Lean emission
  path for policies remains the original P0 `crust.py`, not this
  compiler. (Chain *specs* are a separate declaration kind with
  their own Lean verification-package backend — see
  `docs/crust-toolchain.md`; that backend emits models and
  obligations, never program code.)
- No correspondence proof between the compiler/interpreter and the
  Lean models — agreement is established by differential testing only.
- `if` without `else` is accepted only in statement position when the
  block returns; the checker's divergence test is the approximation
  documented in `compiler/typecheck.py`.
- No live adapters, networking, signing, encryption or settlement —
  everything remains fixture-only and fails closed, per INTEROP.md.
