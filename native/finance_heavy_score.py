"""Score the matched op 3–8 lane after an official Rust replay."""
import csv, hashlib, json, statistics, sys
from pathlib import Path

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main(baseline, candidate, corpus, elf):
    if digest(baseline) != "a3f6d6fb04983ab88253ec1c2a7359cb64a1fc14ae21d6c890c40980aa96f832":
        raise SystemExit("baseline CSV is not pinned")
    def load(p):
        pairs = [((int(r['operation']),int(r['case'])),int(r['cu'])) for r in csv.DictReader(Path(p).read_text().splitlines()) if 3<=int(r['operation'])<=8]
        if len(pairs) != len(dict(pairs)):
            raise SystemExit("duplicate measured key")
        return dict(pairs)
    a,b=load(baseline),load(candidate)
    keys=[(int(r[1]),int(r[0])) for r in csv.reader(Path(corpus).read_text().splitlines())]
    if sorted(keys) != [(op,case) for op in range(3,9) for case in range(10000)] or a.keys()!=b.keys() or set(keys)!=a.keys():
        raise SystemExit("paired case keys mismatch")
    ops={}
    for op in range(3,9):
        xy=[(a[k],b[k]) for k in keys if k[0]==op]
        ops[op]=dict(rootbit_mean=statistics.mean(x for x,y in xy),crust_mean=statistics.mean(y for x,y in xy),
                     wins=sum(y<x for x,y in xy),ties=sum(y==x for x,y in xy),losses=sum(y>x for x,y in xy))
    print(json.dumps(dict(schema="crust/finance-heavy/v1",scope="six-op Crust ELF vs full 14-op Rootbit build; not a whole-program ranking",
        harness="unmodified Rootbit decisions --full rootbit; Rust 1.100.1; LiteSVM 0.18.1",
        rootbit_commit="e582f7d8cfd868076718add547b241a0d04b6fce",
        case_count=len(keys),elf_bytes=Path(elf).stat().st_size,elf_sha256=digest(elf),baseline_csv_sha256=digest(baseline),
        native_csv_sha256=digest(candidate),filtered_corpus_sha256=digest(corpus),operations=ops),indent=2))

if __name__ == "__main__":
    main(*sys.argv[1:])
