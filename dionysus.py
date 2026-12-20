#!/usr/bin/env python3
"""Dionysus P0 compiler: parse native policy syntax and emit Lean declarations."""
import argparse
import re
from pathlib import Path

KEYWORDS = {"policy","chain","asset","amount","recipient","finality","bind",
            "solana","edgenet","sol","lamports","quote","finalized","request"}
GRAMMAR = re.compile(r"""
  policy\s+([a-z][a-z0-9_]{0,63})\s*\{
  \s*chain\s+solana\.edgenet\s*;
  \s*asset\s+sol\s*;
  \s*amount\s+([1-9][0-9]{0,19})\s+lamports\s*;
  \s*recipient\s+quote\s*;
  \s*finality\s+finalized\s*;
  \s*bind\s+request\s*;\s*\}
""", re.VERBOSE | re.ASCII)

def parse(source):
    match = GRAMMAR.fullmatch(source.strip()) if len(source) <= 4096 else None
    if not match:
        raise ValueError("Expected a P0 policy with EdgeNet SOL, quote recipient, finalized and request binding.")
    name, amount = match.groups()
    amount = int(amount)
    if name in KEYWORDS or amount > (2**64 - 1):
        raise ValueError("Reserved name or lamports out of range.")
    return name, amount

def emit(source):
    name, amount = parse(source)
    # Prefix names, and interpolate only validated identifier and integer.
    return (f"import Receipt\n\n"
            f"def policy_{name} : Dionysus.Policy := ⟨{amount}⟩\n"
            f"example : Dionysus.permits policy_{name} 41 5 "
            f"⟨.edgeNet, 41, 5, {amount}, true⟩ := by decide\n"
            f"example : ¬ Dionysus.permits policy_{name} 42 5 "
            f"⟨.edgeNet, 41, 5, {amount}, true⟩ := by decide\n")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    args = p.parse_args()
    try:
        print(emit(args.source.read_text()), end="")
    except (ValueError, OSError) as e:
        p.exit(1, f"dionysus: {e}\n")

if __name__ == "__main__":
    main()
