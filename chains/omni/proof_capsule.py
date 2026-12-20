"""Prepare exact standalone Lean proof sources as Ordinals content."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

from chains import get_chain
from compiler.codegen_lean import canonical_json
from compiler.omnichain import compile_omni
from compiler.spec import parse_spec_source
from prover.engine import obligation_artifact, run_lean, lean_version, parse_axioms
from .replay_proofs import ALLOWED_AXIOMS, FIXTURE


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(lean, out):
    lean = str(Path(lean).resolve())
    version = lean_version(lean)
    if version != "4.36.0":
        raise RuntimeError("pinned Lean 4.36.0 required")
    with TemporaryDirectory(prefix="crust-capsule-") as scratch:
        root = Path(scratch)/"compile"
        source = FIXTURE.read_text(encoding="utf-8")
        index = compile_omni(source, root)
        files = {}
        for target in index["targets"]:
            model = (root/target/"model.lean").read_text(encoding="utf-8")
            spec = parse_spec_source((root/target/"message.crust").read_text(encoding="utf-8"))
            for ob in spec.obligations:
                if not ob.proof:
                    raise RuntimeError("fixed fixture requires explicit proof scripts")
                artifact = obligation_artifact(model, get_chain(target), ob, ob.proof)
                rc, stdout, stderr = run_lean(lean, artifact)
                axioms = parse_axioms(stdout, ob.name)
                if rc or axioms is None or not set(axioms).issubset(ALLOWED_AXIOMS):
                    raise RuntimeError(f"{target}/{ob.name}: failed kernel check: {stderr or stdout}")
                name = f"{target}_{ob.name}.lean"
                files[name] = {"utf8": artifact, "sha256":sha(artifact.encode("utf-8")),
                               "axioms": axioms}
        value = {"schema":"crust/ordinal-proof-capsule/v1","checker":version,
                 "fidelity":"model-level","source":{"utf8":source,"sha256":index["source_sha256"]},
                 "manifest":index,"files":files}
        raw = canonical_json(value)
    with Path(out).open("xb") as f:
        f.write(raw)
    return {"files":len(files), "bytes":len(raw), "sha256":sha(raw)}


if __name__ == "__main__":
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    print(json.dumps(build(args.lean, args.out), sort_keys=True))
