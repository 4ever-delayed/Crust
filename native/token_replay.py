"""Run the exact no-account token arithmetic ELF in independent local LiteSVM."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from compiler.sbpf_token import compile_token
from native.token_vectors import cases, oracle


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf", type=Path)
    args = p.parse_args()
    from solders import __version__
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        raise SystemExit("Requires pinned solders 0.29.0")
    source = (Path(__file__).parent/"examples"/"token_transfer.crust").read_text()
    image = args.elf.read_bytes()
    if image != compile_token(source):
        raise SystemExit("ELF differs from canonical source build")
    vm, program, payer = LiteSVM(), Pubkey.new_unique(), Keypair()
    if not isinstance(vm.airdrop(payer.pubkey(), 1_000_000_000), TransactionMetadata):
        raise SystemExit("In-process fixture funding failed")
    vm.add_program(program,image)
    vectors = [(struct.pack("<7Q",*v), [], oracle(v)) for v in cases()]
    vectors.extend((bytes(n),[],False) for n in (0,8,55,57,64))
    vectors.append((vectors[0][0],[AccountMeta(payer.pubkey(),True,False)],False))
    costs = {"accepted": [], "rejected": []}
    for i,(data, accounts, expected) in enumerate(vectors):
        vm.expire_blockhash()
        tx = Transaction.new_signed_with_payer(
            [Instruction(program,data,accounts)],payer.pubkey(),[payer],vm.latest_blockhash())
        result = vm.simulate_transaction(tx)
        ok = result.__class__.__name__ == "SimulatedTransactionInfo"
        if ok != expected or (not ok and "Custom(1)" not in str(result.err())):
            raise SystemExit(f"Local runtime disagreement at case {i}: {result}")
        costs["accepted" if ok else "rejected"].append(result.meta().compute_units_consumed())
    print(json.dumps({
        "schema":"crust/token-arithmetic-local-runtime/v1",
        "runtime": "LiteSVM/solders "+__version__,
        "elf_sha256":hashlib.sha256(image).hexdigest(),
        "elf_bytes":len(image), "cases_matched":len(vectors),
        "compute_units": {k:{"count":len(v),"min":min(v),"max":max(v),
                            "observed":sorted(set(v))} for k,v in costs.items()},
        "state_mutated":False, "token_program":False, "native_pq":False,
        "kernel_checked":False, "broadcast":False
    },sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
