"""Crust Studio extended services: codegen, multi-chain & sBPF compilation, E2B, Solana Playground, GitHub."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import tempfile

from compiler.errors import CompileError
from crustcli.codegen import generate_code, list_templates
from crustcli.github_ops import push_to_github, scaffold_repo_files
from crustcli.solana_ops import (
    CLUSTERS,
    _find_solana_cli,
    cluster_config,
    cluster_info,
    deploy_program,
    generate_keypair,
    get_balance,
    inspect_elf,
    request_airdrop,
)
from e2b_runtime.controller import (
    e2b_status,
    exec_in_computer,
    open_in_computer_browser,
    push_source_to_computer,
    run_e2b_job,
    screenshot_computer,
    start_computer,
    stop_computer,
)

ROOT = Path(__file__).resolve().parents[1]
MAX_SOURCE = 16384

SBPF_EMITTERS = (
    "sbpf-token",
    "sbpf-token-supply",
    "sbpf-lifecycle",
    "sbpf-hello",
    "sbpf-counter",
    "sbpf-finance",
    "sbpf-payment",
    "sbpf-ctc1-vault",
    "sbpf-pda-cpi",
    "sbpf-canary",
    "sbpf-anton",
)
CHAIN_TARGETS = ("chain:solana", "chain:bitcoin", "chain:ethereum", "chain:zcash")


def _clean_source(source) -> str:
    if type(source) is not str or not 1 <= len(source) <= MAX_SOURCE:
        raise ValueError(f"Source must contain 1–{MAX_SOURCE} characters.")
    return source


def studio_health() -> dict:
    e2b = e2b_status()
    return {
        "status": "ok",
        "service": "crust-studio",
        "e2b": e2b,
        "solana_cli_local": bool(_find_solana_cli()),
        "clusters": {c: cluster_config(c) for c in CLUSTERS},
        "templates_count": len(list_templates()),
    }


def _emit_sbpf(source: str, target: str) -> bytes:
    if target == "sbpf-token":
        from compiler.sbpf_token import compile_token
        return compile_token(source)
    if target == "sbpf-token-supply":
        from compiler.sbpf_supply import compile_supply
        return compile_supply(source)
    if target == "sbpf-lifecycle":
        from compiler.sbpf_lifecycle import compile_lifecycle
        supply = (ROOT / "stdlib" / "token_supply.crust").read_text(encoding="utf-8")
        return compile_lifecycle(source, supply)
    if target == "sbpf-hello":
        from compiler.sbpf_hello import compile_hello
        return compile_hello(source)
    if target == "sbpf-counter":
        from compiler.sbpf_counter import compile_counter
        return compile_counter(source)
    if target == "sbpf-finance":
        from compiler.sbpf_finance import compile_finance
        return compile_finance(source)
    if target == "sbpf-payment":
        from compiler.sbpf_payment import compile_payment
        return compile_payment(source)
    if target == "sbpf-ctc1-vault":
        from compiler.sbpf_vault import compile_vault
        return compile_vault(source)
    if target == "sbpf-pda-cpi":
        from compiler.sbpf_pda_cpi import compile_pda_cpi
        return compile_pda_cpi(source)
    if target == "sbpf-canary":
        from compiler.sbpf_canary import compile_sbpf
        return compile_sbpf(source)
    if target == "sbpf-anton":
        from compiler.sbpf_anton import compile_anton
        return compile_anton(source)
    raise ValueError(f"Unsupported sBPF target '{target}'.")


def compile_any(source: str, target: str) -> dict:
    source = _clean_source(source)
    if type(target) is not str:
        raise ValueError("Target must be a string.")
    target = target.strip()

    if target in SBPF_EMITTERS:
        elf = _emit_sbpf(source, target)
        elf_info = inspect_elf(elf)
        return {
            "status": "compiled_sbpf",
            "target": target,
            "chain": "solana",
            "filename": f"{target.replace('-', '_')}.so",
            "size_bytes": len(elf),
            "sha256": elf_info["sha256"],
            "elf": elf_info,
            "binary_b64": base64.b64encode(elf).decode("ascii"),
            "warning": "Local fixture shape only — review before funding." if target in ("sbpf-payment", "sbpf-ctc1-vault") else None,
        }

    if target in ("ir-json", "python"):
        from compiler.codegen_py import generate_python
        from compiler.ir import dumps, lower_module
        from compiler.parser import parse_source
        from compiler.typecheck import check_module
        mod = parse_source(source)
        prot = check_module(mod)
        if target == "ir-json":
            text = dumps(lower_module(mod, prot))
            fname = "program.ir.json"
        else:
            text = generate_python(mod, prot)
            fname = "program.py"
        return {
            "status": "compiled_target",
            "target": target,
            "filename": fname,
            "size_bytes": len(text.encode("utf-8")),
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "output_text": text,
        }

    if target in CHAIN_TARGETS:
        chain = target.split(":", 1)[1]
        import compiler.__main__ as compiler_cli
        with tempfile.TemporaryDirectory(prefix="crust-studio-chain-") as tmp:
            tmp_dir = Path(tmp)
            src_file = tmp_dir / "spec.crust"
            out_dir = tmp_dir / "out"
            src_file.write_text(source, encoding="utf-8")
            code = compiler_cli.main(["compile", str(src_file), "--chain", chain, "--out-dir", str(out_dir), "--with-compact"])
            if code != 0:
                raise CompileError(f"Chain compilation failed for {chain}.")
            files = {}
            for path in sorted(out_dir.iterdir()):
                if path.is_file():
                    files[path.name] = path.read_text(encoding="utf-8", errors="replace")
        return {
            "status": "compiled_chain_package",
            "target": target,
            "chain": chain,
            "files": files,
            "file_count": len(files),
        }

    if target == "omni":
        from compiler.omnichain import compile_omni
        with tempfile.TemporaryDirectory(prefix="crust-studio-omni-") as tmp:
            out_dir = Path(tmp) / "omni"
            report = compile_omni(source, out_dir)
            files = {}
            for path in sorted(out_dir.rglob("*")):
                if path.is_file():
                    files[path.relative_to(out_dir).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
        return {
            "status": "compiled_omni",
            "target": "omni",
            "chain": "omni",
            "report": report,
            "files": files,
        }

    raise ValueError(f"Unsupported compilation target '{target}'.")


def dispatch_extended(path: str, body: dict) -> dict | None:
    if not isinstance(body, dict):
        raise ValueError("JSON object body expected.")

    if path == "/api/generate":
        tpl = body.get("template_id")
        if not isinstance(tpl, str):
            raise ValueError("template_id is required.")
        params = body.get("params") or {}
        if not isinstance(params, dict):
            raise ValueError("params must be an object.")
        return generate_code(tpl, params)

    if path == "/api/compile-native":
        return compile_any(body.get("source"), body.get("target"))

    if path == "/api/e2b/run":
        op = body.get("operation", "compile")
        template = body.get("template")
        source = body.get("source")
        target = body.get("target")
        return run_e2b_job(operation=op, template=template, source=source, target=target)

    if path == "/api/e2b/computer/start":
        res = body.get("resolution") or [1280, 720]
        if not (isinstance(res, list) and len(res) == 2 and all(isinstance(v, int) and 640 <= v <= 1920 for v in res)):
            raise ValueError("resolution must be [width, height] between 640 and 1920.")
        timeout = int(body.get("timeout", 600))
        if not 60 <= timeout <= 1800:
            raise ValueError("timeout must be between 60 and 1800 seconds.")
        url = body.get("initial_url")
        if url is not None and (not isinstance(url, str) or not (url.startswith("https://") or url.startswith("http://"))):
            raise ValueError("initial_url must start with https:// or http://")
        return start_computer(resolution=(res[0], res[1]), timeout=timeout, initial_url=url)

    if path == "/api/e2b/computer/exec":
        sid = body.get("sandbox_id")
        cmd = body.get("command")
        if not isinstance(sid, str) or not isinstance(cmd, str) or not 1 <= len(cmd) <= 2048:
            raise ValueError("sandbox_id and command (1–2048 chars) are required.")
        return exec_in_computer(sid, cmd)

    if path == "/api/e2b/computer/open":
        sid = body.get("sandbox_id")
        url = body.get("url")
        if not isinstance(sid, str) or not isinstance(url, str):
            raise ValueError("sandbox_id and url are required.")
        return open_in_computer_browser(sid, url)

    if path == "/api/e2b/computer/push":
        sid = body.get("sandbox_id")
        filename = body.get("filename", "program.crust")
        content = _clean_source(body.get("source"))
        if not isinstance(sid, str) or not isinstance(filename, str):
            raise ValueError("sandbox_id, filename, and source are required.")
        return push_source_to_computer(sid, filename, content)

    if path == "/api/e2b/computer/screenshot":
        sid = body.get("sandbox_id")
        if not isinstance(sid, str):
            raise ValueError("sandbox_id is required.")
        return screenshot_computer(sid)

    if path == "/api/e2b/computer/stop":
        sid = body.get("sandbox_id")
        if not isinstance(sid, str):
            raise ValueError("sandbox_id is required.")
        return stop_computer(sid)

    if path == "/api/solana/info":
        cluster = body.get("cluster", "edgenet")
        rpc_url = body.get("rpc_url")
        return cluster_info(cluster, rpc_url)

    if path == "/api/solana/keygen":
        return generate_keypair()

    if path == "/api/solana/balance":
        cluster = body.get("cluster", "edgenet")
        pubkey = body.get("pubkey")
        rpc_url = body.get("rpc_url")
        return get_balance(cluster, pubkey, rpc_url)

    if path == "/api/solana/airdrop":
        cluster = body.get("cluster", "edgenet")
        pubkey = body.get("pubkey")
        sol = float(body.get("sol", 2.0))
        rpc_url = body.get("rpc_url")
        return request_airdrop(cluster, pubkey, sol, rpc_url)

    if path == "/api/solana/deploy":
        cluster = body.get("cluster", "edgenet")
        confirm_mainnet = bool(body.get("confirm_mainnet", False))
        keypair = body.get("keypair")
        program_keypair = body.get("program_keypair")
        rpc_url = body.get("rpc_url")
        if body.get("binary_b64"):
            elf_bytes = base64.b64decode(body["binary_b64"])
        elif body.get("source") and body.get("target"):
            compiled = compile_any(body["source"], body["target"])
            if compiled.get("status") != "compiled_sbpf":
                raise ValueError("Solana deployment requires an sBPF native target.")
            elf_bytes = base64.b64decode(compiled["binary_b64"])
        else:
            raise ValueError("Provide either binary_b64 or (source + sBPF target).")
        return deploy_program(
            elf_bytes=elf_bytes,
            cluster=cluster,
            keypair=keypair,
            program_keypair=program_keypair,
            confirm_mainnet=confirm_mainnet,
            rpc_url_override=rpc_url,
        )

    if path == "/api/github/scaffold":
        name = body.get("name", "crust-program")
        source = _clean_source(body.get("source"))
        target = body.get("target", "sbpf-token")
        chain = body.get("chain", "solana")
        cluster = body.get("cluster", "edgenet")
        files = scaffold_repo_files(name=name, source=source, target=target, chain=chain, cluster=cluster)
        return {"status": "scaffolded", "name": name, "files": files, "file_count": len(files)}

    if path == "/api/github/push":
        repo = body.get("repo")
        name = body.get("name", "crust-program")
        source = _clean_source(body.get("source"))
        target = body.get("target", "sbpf-token")
        chain = body.get("chain", "solana")
        cluster = body.get("cluster", "edgenet")
        token = body.get("github_token")
        branch = body.get("branch", "main")
        private = bool(body.get("private", False))
        trigger_workflow = body.get("trigger_workflow") or None
        files = scaffold_repo_files(name=name, source=source, target=target, chain=chain, cluster=cluster)
        return push_to_github(
            files=files,
            repo=repo,
            token=token,
            branch=branch,
            private=private,
            trigger_workflow=trigger_workflow,
        )

    if path == "/api/trigger/dispatch":
        task_id = body.get("task_id")
        payload = body.get("payload") or {}
        idempotency_key = body.get("idempotency_key")
        return trigger_dispatch(task_id=task_id, payload=payload, idempotency_key=idempotency_key)

    if path == "/api/trigger/status":
        run_id = body.get("run_id")
        return trigger_get_run(run_id=run_id)

    return None
