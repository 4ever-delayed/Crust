"""Offline full-account replay against a separately pinned upstream oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import sys

PIN = "d9db05979dbe443e50ad96aaa45c0f5a1b36365a"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf", type=Path)
    p.add_argument("oracle_repo", type=Path)
    p.add_argument("--full", action="store_true", help="test integrated operations 1–14")
    args = p.parse_args()
    def git(*parts):
        return subprocess.check_output(["git","-C",str(args.oracle_repo),*parts], text=True).strip()
    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain", "--", "vectors"):
        p.error("the oracle checkout must be pinned and clean")
    sys.path.insert(0,str(args.oracle_repo.resolve() / "vectors"))
    from generate import candidate
    from oracle import oracle
    from solders import __version__
    from solders.account import Account
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        p.error("expected Solders 0.29.0")
    raw = args.elf.read_bytes()
    payer = Keypair.from_seed(bytes(range(32)))
    pid, out = (Pubkey.from_bytes(bytes([i])*32) for i in (71,72))
    vm = LiteSVM()
    if not isinstance(vm.airdrop(payer.pubkey(),10**12),TransactionMetadata):
        raise RuntimeError("local payer funding failed")
    vm.add_program(pid,raw)
    origin = Account(10_000_000,bytes([255])*48,pid)
    rng = random.Random(804216)
    results = {}
    operations = range(1,15) if args.full else range(3,9)
    count = len(operations)*2000
    for op in operations:
        hits = misses = 0
        for i in range(2000):
            payload = list(candidate(op,rng))
            if i % 2:
                for _ in range(i%4 + 1):
                    idx = rng.randint(1,9)
                    payload[idx] = rng.choice([0,1,2**64-1,rng.getrandbits(64)])
            expected = oracle(payload)
            vm.expire_blockhash()
            vm.set_account(out,origin)
            ins = Instruction(pid,struct.pack("<10Q",*payload),[AccountMeta(out,False,True)])
            tx = Transaction.new_signed_with_payer([ins],payer.pubkey(),[payer],vm.latest_blockhash())
            accepted = isinstance(vm.send_transaction(tx),TransactionMetadata)
            after = vm.get_account(out)
            if expected[0]:
                hits += 1
                want = Account(origin.lamports,struct.pack("<6Q",*expected),pid)
            else:
                misses += 1
                want = origin
            if accepted != bool(expected[0]) or after != want:
                raise RuntimeError((op,i,payload,expected,accepted,after))
        results[op] = dict(accepted=hits,rejected=misses)
    print(json.dumps(dict(schema="crust/finance-full-fresh/v1" if args.full else "crust/finance-heavy-fresh/v1",
                          case_count=count, matched=count, oracle_commit=PIN, solders=__version__,
                          elf_sha256=hashlib.sha256(raw).hexdigest(), operations=results),indent=2))

if __name__ == "__main__":
    main()
