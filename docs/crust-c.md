# Crust-C: what is supported and how it is tested

Crust-C models a small set of C11 integer code. Anything outside the set is
refused with a line and column. This page covers the integer rules. The
[swap-quote example](../fixtures/crust-c/swap_quote/README.md) shows a proof.

## Support matrix

Proofs and the interpreter use a fixed model. GCC runs use one target,
x86-64 Linux with 64-bit `long`. The model does not depend on that choice
because `long`, `int`, `short` and `char` are refused.

| Area | Accepted | Refused or undefined |
| --- | --- | --- |
| Types | `uint8_t` to `uint64_t`, `int32_t`, `int64_t`, `unsigned __int128` | `int`, `long`, `char`, `short`, `int8_t`, `int16_t`, floats, pointers, structs |
| Literals | Decimal and `0x`. No suffix is `int32_t`, or `int64_t` if larger. `u` is 32-bit, `ll` and `ull` are 64-bit | Octal, binary, and any single `l` suffix |
| Promotion | `uint8_t` and `uint16_t` become `int32_t` before arithmetic and shifts | |
| Mixed types | Two unsigned widths, or signed with an unsigned type at least as wide | Two signed widths, or a signed type wider than the unsigned one |
| Bitwise | Unsigned operands | Signed operands, and `~` on a type narrower than 32 bits |
| Shifts | Unsigned amount, or a literal | A signed amount is refused. An amount past the width, a negative value shifted either way, and signed overflow are undefined |
| Unsigned arithmetic | Wraps at the width | Division by zero is undefined |
| Signed arithmetic | Division truncates toward zero | Overflow, division by zero and minimum / -1 are undefined |
| Casts | To any unsigned type that is at least as wide as a signed source, and between unsigned types | Signed to a narrower unsigned type is refused. A value that does not fit a signed target stops the interpreter |
| Control flow | `if`, early return, calls within the file, `for` with constant bounds | `while`, recursion, macros, external calls |

Two entries are stricter than C. Converting an out-of-range value to a signed
type, and shifting a negative value right, are implementation-defined in C11.
Crust-C reports both as undefined instead of choosing GCC's answer.

`prove-c` accepts much less than this table. It proves one shape: the
constant-product quote in the example.

## Differential runner

```bash
python3 -m crust_c.differential --seed 1 --out /tmp/differential.json
```

The runner generates small integer functions from a seed and compares the
interpreter with GCC.

- **Defined:** GCC at `-O0` and `-O2` must return the interpreter's value, and
  UBSan must stay quiet.
- **Undefined:** a sample runs under UBSan. The receipt counts what UBSan
  reported and what it did not. Silence never counts as agreement.
- **Refused:** 20 sources outside the subset must be refused for the right reason.
- **Controls:** the run fails unless it catches two deliberately wrong versions
  of the arithmetic.

It is testing on generated inputs, not a proof.

## Baseline

```bash
fixtures/crust-c/baseline.sh /tmp/crust-c-baseline
```

This needs GCC and Lean 4.36.0. It checks the Lean model, runs the tests and
fails if any are skipped, runs the differential twice and requires identical
output, then replays the example. Results go to three folders:

| Folder | Contents |
| --- | --- |
| `reference/` | The proved receipt, test log, axiom list and differential receipt |
| `refuted/` | The wrapping kernel, refuted with a counterexample |
| `unproved/` | The error from `prove-c` without Lean. No receipt is written |
