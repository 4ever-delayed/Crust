"""Server-side E2B controller for Crust Studio, Compiler Sandboxes, Solana deploys, and Crust Computer."""
from __future__ import annotations

import base64
from contextlib import ExitStack
import hashlib
import json
import os
import re
import secrets
import threading

from .computer import (
    CrustComputerSession,
    capture_computer_screenshot,
    exec_computer_command,
    launch_crust_computer,
    open_browser_url,
    push_file_to_computer,
    stop_crust_computer,
)
from .runtime import OPS, OUTPUTS, REV

DEFAULT_TEMPLATE = "crust-studio"
_LOCK = threading.Lock()
_SESSIONS: dict[str, CrustComputerSession] = {}


def e2b_status() -> dict:
    with _LOCK:
        active = [s.to_dict() for s in _SESSIONS.values()]
    return {
        "e2b_configured": bool(os.environ.get("E2B_API_KEY", "").strip()),
        "default_template": os.environ.get("CRUST_E2B_TEMPLATE", DEFAULT_TEMPLATE),
        "pinned_revision": REV,
        "active_computers": len(active),
        "computers": active,
    }


def _template_name(override: str | None = None) -> str:
    tpl = (override or os.environ.get("CRUST_E2B_TEMPLATE") or DEFAULT_TEMPLATE).strip()
    if not re.fullmatch(r"[A-Za-z0-9/_:.-]{2,128}", tpl):
        raise ValueError("Invalid E2B template identifier.")
    return tpl


def run_e2b_job(
    operation: str,
    template: str | None = None,
    source: str | None = None,
    target: str | None = None,
) -> dict:
    if operation not in OPS:
        raise ValueError(f"Unsupported E2B operation '{operation}'. Choose from: {', '.join(OPS)}")
    if not os.environ.get("E2B_API_KEY", "").strip():
        raise ValueError("E2B_API_KEY is not configured on this server.")
    tpl = _template_name(template)

    from e2b import Sandbox

    remote = "/tmp/crust-job-" + secrets.token_hex(8)
    with ExitStack() as cleanup:
        sb = Sandbox.create(template=tpl, timeout=180, secure=True, allow_internet_access=False)
        cleanup.callback(sb.kill)
        cmd = f"/opt/crust-venv/bin/python /opt/crust-runtime.py {operation} --out {remote} --lean /opt/lean/bin/lean"
        if operation == "compile-source":
            if not source or not target:
                raise ValueError("compile-source requires both source and target.")
            remote_src = f"/tmp/input-{secrets.token_hex(6)}.crust"
            sb.files.write(remote_src, source)
            cmd += f" --source {remote_src} --target {target}"

        result = sb.commands.run(cmd, timeout=120)
        if result.exit_code != 0:
            raise RuntimeError(f"E2B job '{operation}' failed: {(result.stderr or result.stdout)[-1500:]}")
        receipt = json.loads(result.stdout)
        hashes = receipt.get("artifacts", {})
        if receipt.get("schema") != "crust/e2b-runtime/v1" or receipt.get("operation") != operation:
            raise RuntimeError("Remote E2B receipt mismatch.")
        if operation != "compile-source" and set(hashes) != set(OUTPUTS[operation]):
            raise RuntimeError("Remote E2B artifact set mismatch.")

        artifacts_out = {}
        for name, expected_sha in hashes.items():
            raw = bytes(sb.files.read(f"{remote}/{name}", format="bytes"))
            if len(raw) > 2**20 or hashlib.sha256(raw).hexdigest() != expected_sha:
                raise RuntimeError(f"Artifact failed integrity check: {name}")
            entry = {"size_bytes": len(raw), "sha256": expected_sha}
            if name.endswith(".so"):
                entry["base64"] = base64.b64encode(raw).decode("ascii")
            else:
                entry["text"] = raw.decode("utf-8", errors="replace")
            artifacts_out[name] = entry

        return {
            "status": "completed",
            "sandbox_id": sb.sandbox_id,
            "template": tpl,
            "receipt": receipt,
            "artifacts": artifacts_out,
        }


def deploy_solana_in_e2b(
    elf_bytes: bytes,
    cluster: str,
    rpc_url: str,
    display_rpc_url: str,
    provider: str,
    keypair_array: list[int],
    program_keypair_array: list[int] | None,
    elf_info: dict,
    template: str | None = None,
) -> dict:
    if not os.environ.get("E2B_API_KEY", "").strip():
        raise ValueError("E2B_API_KEY is not configured for sandboxed Solana deployment.")
    from e2b import Sandbox
    from crustcli.solana_ops import explorer_address_url, explorer_tx_url

    tpl = _template_name(template)
    with ExitStack() as cleanup:
        sb = Sandbox.create(template=tpl, timeout=240, secure=True, allow_internet_access=True)
        cleanup.callback(sb.kill)
        work = "/tmp/sol-deploy-" + secrets.token_hex(6)
        sb.commands.run(f"mkdir -p {work}", timeout=15)
        sb.files.write(f"{work}/program.so", elf_bytes)
        sb.files.write(f"{work}/payer.json", json.dumps(keypair_array))
        cmd = (
            f"set -eu; chmod 600 {work}/payer.json; "
            f"solana program deploy {work}/program.so --url \"$SOLANA_RPC_URL\" --keypair {work}/payer.json --output json"
        )
        if program_keypair_array is not None:
            sb.files.write(f"{work}/prog.json", json.dumps(program_keypair_array))
            cmd = (
                f"set -eu; chmod 600 {work}/payer.json {work}/prog.json; "
                f"solana program deploy {work}/program.so --url \"$SOLANA_RPC_URL\" "
                f"--keypair {work}/payer.json --program-id {work}/prog.json --output json"
            )
        res = sb.commands.run(cmd, envs={"SOLANA_RPC_URL": rpc_url}, timeout=180)
        if res.exit_code != 0:
            raise RuntimeError(f"E2B Solana deploy failed: {(res.stderr or res.stdout)[-1500:]}")
        parsed = {}
        try:
            parsed = json.loads(res.stdout)
        except json.JSONDecodeError:
            m = re.search(r"Program Id:\s*([1-9A-HJ-NP-Za-km-z]{32,44})", res.stdout)
            if m:
                parsed["programId"] = m.group(1)
        program_id = parsed.get("programId") or parsed.get("program_id")
        sig = parsed.get("signature")
        return {
            "status": "deployed",
            "executor": "e2b-solana-sandbox",
            "sandbox_id": sb.sandbox_id,
            "cluster": cluster,
            "provider": provider,
            "rpc_url": display_rpc_url,
            "program_id": program_id,
            "signature": sig,
            "elf": elf_info,
            "explorer_program_url": explorer_address_url(cluster, program_id) if program_id else None,
            "explorer_tx_url": explorer_tx_url(cluster, sig) if sig else None,
            "raw_output": parsed or res.stdout.strip(),
        }


def start_computer(resolution: tuple[int, int] = (1280, 720), timeout: int = 600,
                   initial_url: str | None = None) -> dict:
    session = launch_crust_computer(resolution=resolution, timeout=timeout, initial_url=initial_url)
    with _LOCK:
        # Cap concurrent live desktop sessions to prevent runaway E2B usage
        if len(_SESSIONS) >= 5:
            oldest_id = sorted(_SESSIONS.values(), key=lambda s: s.created_at)[0].sandbox_id
            old = _SESSIONS.pop(oldest_id, None)
            if old:
                stop_crust_computer(old)
        _SESSIONS[session.sandbox_id] = session
    return session.to_dict()


def _get_session(sandbox_id: str) -> CrustComputerSession:
    with _LOCK:
        sess = _SESSIONS.get(sandbox_id)
    if not sess:
        raise ValueError(f"No active Crust Computer session '{sandbox_id}'.")
    return sess


def exec_in_computer(sandbox_id: str, command: str) -> dict:
    return exec_computer_command(_get_session(sandbox_id), command)


def open_in_computer_browser(sandbox_id: str, url: str) -> dict:
    return open_browser_url(_get_session(sandbox_id), url)


def push_source_to_computer(sandbox_id: str, filename: str, content: str) -> dict:
    return push_file_to_computer(_get_session(sandbox_id), filename, content)


def screenshot_computer(sandbox_id: str) -> dict:
    return capture_computer_screenshot(_get_session(sandbox_id))


def stop_computer(sandbox_id: str) -> dict:
    with _LOCK:
        sess = _SESSIONS.pop(sandbox_id, None)
    if not sess:
        return {"sandbox_id": sandbox_id, "status": "not_found"}
    return stop_crust_computer(sess)
