"""Local-only runner for the Crust GitHub composite action."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def main():
    mode = os.environ.get("CRUST_ACTION_MODE", "check")
    if mode not in {"check", "compile", "gate"}:
        raise ValueError("mode must be check, compile, or gate")
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    for name in ("CRUST_PROVER_URL", "CRUST_PROVER_API_KEY", "CRUST_ARISTOTLE_LIVE",
                 "PYTHONPATH", "PYTHONHOME"):
        env.pop(name, None)
    command = [sys.executable, "-E", "-s", str(root / "crust"), mode]
    spec = env.get("CRUST_ACTION_SPEC", "")
    chain = env.get("CRUST_ACTION_CHAIN", "")
    package = ""
    if mode == "gate":
        if spec or chain:
            raise ValueError("gate only runs the bundled corpus; omit spec and chain")
        lean = env.get("CRUST_LEAN", "lean")
        output = subprocess.check_output([lean, "--version"], cwd=root, env=env, text=True,
                                         encoding="utf-8", timeout=15)
        if not re.search(r"\bversion 4\.36\.0(?:,|\s|$)", output):
            raise ValueError("gate requires Lean 4.36.0 on PATH or at CRUST_LEAN")
        fidelity = "model-level"
    else:
        workspace = Path(env["GITHUB_WORKSPACE"]).resolve()
        if not spec or Path(spec).is_absolute():
            raise ValueError("spec must be workspace-relative")
        source = (workspace / spec).resolve()
        if not source.is_relative_to(workspace) or source.suffix != ".crust" or not source.is_file():
            raise ValueError("spec must be an existing .crust file inside the workspace")
        command.append(str(source))
        fidelity = "source-check-only"
        if mode == "compile":
            if chain not in {"solana", "bitcoin", "ethereum", "zcash", "cardano"}:
                raise ValueError("compile mode requires a supported chain")
            package = tempfile.mkdtemp(prefix="crust-action-", dir=env["RUNNER_TEMP"])
            command += ["--chain", chain, "--out-dir", package, "--with-compact"]
            fidelity = "model-package-not-proved"
        elif chain:
            raise ValueError("chain is only valid in compile mode")
    rc = subprocess.run(command, cwd=root, env=env, timeout=600).returncode
    if rc:
        return rc
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"fidelity={fidelity}\npackage-dir={package}\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"Crust action: {exc}", file=sys.stderr)
        raise SystemExit(2)
