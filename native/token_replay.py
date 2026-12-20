"""Deterministic fixture checks for the CTC1 native classical slice."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import struct

from crust_token import Cell, CLASSICAL, HYBRID, MAX


def replay(elf):
    from solders import __version__
    from solders.account import Account
    from solders.instruction import AccountMeta, Instruction
    from solders.keypair import Keypair
    from solders.litesvm import LiteSVM
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    from solders.transaction_metadata import TransactionMetadata
    if __version__ != "0.29.0":
        raise ValueError("use pinned Solders 0.29.0")
    rows=[]
    for label in ("ok","overdraft","overflow","zero","wrong-nonce","wrong-epoch",
                  "nonce-exhausted","hybrid-source","hybrid-recipient","wrong-mint",
                  "missing-signer","wrong-authority","readonly","alias","wrong-owner",
                  "short-cell","bad-header","short-instruction"):
        vm=LiteSVM()
        program=Pubkey.new_unique()
        vm.add_program(program,elf)
        src,dst,payer=Keypair(),Keypair(),Keypair()
        minted=b"m"*32
        a=Cell(minted,bytes(src.pubkey()),100,0,1,CLASSICAL)
        b=Cell(minted,bytes(dst.pubkey()),50,0,1,CLASSICAL)
        if label=="overflow": b=replace(b,balance=MAX)
        if label=="wrong-mint": b=replace(b,mint=b"n"*32)
        if label=="wrong-authority": a=replace(a,authority=bytes(dst.pubkey()))
        if label=="hybrid-source": a=replace(a,mode=HYBRID)
        if label=="hybrid-recipient": b=replace(b,mode=HYBRID)
        if label=="nonce-exhausted": a=replace(a,nonce=MAX)
        ra,rb=a.encode(),b.encode()
        if label=="short-cell": ra=ra[:-1]
        if label=="bad-header": rb=b"XXXX"+rb[4:]
        oa=Pubkey.default() if label=="wrong-owner" else program
        lamports=vm.minimum_balance_for_rent_exemption(96)+1
        vm.set_account(src.pubkey(),Account(lamports,ra,oa))
        vm.set_account(dst.pubkey(),Account(lamports,rb,program))
        vm.airdrop(payer.pubkey(),1_000_000_000)
        amount=101 if label=="overdraft" else 0 if label=="zero" else 30
        ix=struct.pack("<QQQ",amount,1 if label=="wrong-nonce" else a.nonce,
                       2 if label=="wrong-epoch" else 1)
        if label=="short-instruction": ix=ix[:-1]
        signed=label!="missing-signer"
        meta=[AccountMeta(src.pubkey(),signed,True),
              AccountMeta(src.pubkey() if label=="alias" else dst.pubkey(),False,label!="readonly")]
        tx=Transaction.new_signed_with_payer([Instruction(program,ix,meta)],payer.pubkey(),
             [payer,src] if signed else [payer],vm.latest_blockhash())
        result=vm.send_transaction(tx)
        accept=isinstance(result,TransactionMetadata)
        if accept!=(label=="ok") or (not accept and "Custom(1)" not in str(result.err())):
            raise RuntimeError(f"{label} unexpected result: {result}")
        if accept:
            ra=replace(a,balance=70,nonce=1).encode()
            rb=replace(b,balance=80).encode()
        after_a,after_b=vm.get_account(src.pubkey()),vm.get_account(dst.pubkey())
        if (after_a.data,after_b.data)!=(ra,rb) or (after_a.owner,after_b.owner)!=(oa,program) or (
                 after_a.lamports,after_b.lamports)!=(lamports,lamports):
            raise RuntimeError(f"{label}: state mismatch")
        units=result.compute_units_consumed() if accept else result.meta().compute_units_consumed()
        rows.append({"case":label,"accepted":accept,"cu":units})
    return {"cases":rows,"elf_bytes":len(elf),"elf_sha256":hashlib.sha256(elf).hexdigest(),
            "runtime":"LiteSVM/Solders 0.29.0","native_pq":False,"deployed":False,
            "executable_refinement_proved":False}


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("elf",type=Path)
    p.add_argument("--compare",type=Path,help="run a second ELF under identical fixtures")
    a=p.parse_args()
    primary=replay(a.elf.read_bytes())
    report=primary if a.compare is None else {"primary":primary,"comparison":replay(a.compare.read_bytes()),
        "comparison_scope":"fixture parity only; no universal equivalence claim"}
    print(json.dumps(report,indent=2))
