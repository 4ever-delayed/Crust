"""Pair full-binary measurements after the pinned harness checks all outputs."""
import csv
import json
from pathlib import Path
import statistics
import sys
from .finance_heavy_score import digest

BASE="a3f6d6fb04983ab88253ec1c2a7359cb64a1fc14ae21d6c890c40980aa96f832"
ROOTBIT="e582f7d8cfd868076718add547b241a0d04b6fce"

def main(baseline, candidate, corpus, elf):
    if digest(baseline)!=BASE:
        raise SystemExit("wrong Rootbit baseline CSV digest")
    expected={(op,i) for op in range(1,15) for i in range(10000)}
    keys=[(int(r[1]),int(r[0])) for r in csv.reader(Path(corpus).read_text().splitlines())]
    if len(keys)!=len(expected) or set(keys)!=expected:
        raise SystemExit("missing or duplicated corpus keys")
    def load(p, size):
        rows={}
        with open(p) as f:
            for row in csv.DictReader(f):
                k=(int(row["operation"]),int(row["case"]))
                cu=int(row["cu"])
                if k in rows or int(row["bytes"])!=size or cu<=0:
                    raise SystemExit("invalid measurement row")
                rows[k]=cu
        if rows.keys()!=expected:
            raise SystemExit("measurement keys do not match full corpus")
        return rows
    size=Path(elf).stat().st_size
    a,b=load(baseline,10248),load(candidate,size)
    out={}
    for op in range(1,15):
        x,y=zip(*[(a[op,i],b[op,i]) for i in range(10000)])
        out[op]=dict(rootbit_mean=statistics.mean(x),crust_mean=statistics.mean(y),
                     wins=sum(v<u for u,v in zip(x,y)),ties=sum(v==u for u,v in zip(x,y)),
                     losses=sum(v>u for u,v in zip(x,y)))
    print(json.dumps(dict(schema="crust/finance-full/v1",rootbit_commit=ROOTBIT,
        harness="unmodified decisions --full rootbit; Rust 1.100.1; LiteSVM 0.18.1",
        case_count=len(expected), rootbit_bytes=10248, crust_bytes=size, crust_sha256=digest(elf),
        corpus_sha256=digest(corpus),rootbit_csv_sha256=digest(baseline),
        crust_csv_sha256=digest(candidate),rootbit_sum_cu=sum(a.values()),crust_sum_cu=sum(b.values()),
        operations=out),indent=2))

if __name__=="__main__":
    main(*sys.argv[1:])
