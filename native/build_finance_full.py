"""Emit the integrated, fixed-profile native finance benchmark."""
import argparse
import hashlib
import json
from pathlib import Path

from compiler.sbpf_finance_full import compile_full

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    src=Path(__file__).resolve().parent/"examples"
    elf=compile_full(*( (src/name).read_text() for name in
                        ("finance_wide.crust","finance_swap.crust","finance.crust")))
    with a.out.open("xb") as f:
        f.write(elf)
    print(json.dumps(dict(elf_bytes=len(elf),elf_sha256=hashlib.sha256(elf).hexdigest(),
                          operations=list(range(1,15)))))

if __name__=="__main__":
    main()
