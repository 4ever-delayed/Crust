"""Solana cluster inspection, keypair generation, ELF inspection, and guarded program deployment.

Supports Solana EdgeNet (https://edgenet.solana.com/info.json), Devnet, and Mainnet-beta
(configured via SOLANA_TRACKER_RPC_URL / SOLANA_TRACKER_WSS_URL / SOLANA_TRACKER_ACCESS_KEY).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

EDGENET_RPC = "https://edgenet.solana.com"
EDGENET_WSS = "wss://edgenet.solana.com"
EDGENET_INFO_URL = "https://edgenet.solana.com/info.json"
EDGENET_GENESIS = "wnK3YuJPu95kQmNkCsSNZVphQBANPDxqXVrwBQndFWk"
EDGENET_SHRED_VERSION = 26579

DEVNET_RPC = "https://api.devnet.solana.com"
DEVNET_WSS = "wss://api.devnet.solana.com"
MAINNET_FALLBACK_RPC = "https://api.mainnet-beta.solana.com"
MAINNET_FALLBACK_WSS = "wss://api.mainnet-beta.solana.com"

CLUSTERS = ("edgenet", "devnet", "mainnet-beta")
B58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _b58encode(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    chars = []
    while n > 0:
        n, rem = divmod(n, 58)
        chars.append(B58_ALPHABET[rem])
    leading = 0
    for b in data:
        if b == 0:
            leading += 1
        else:
            break
    return ("1" * leading) + "".join(reversed(chars))


def _valid_rpc_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme == "https" and parsed.netloc:
        return url
    if parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost"):
        return url
    raise ValueError("RPC URL must use https:// (or http://localhost for local validators).")


def _solana_tracker_configured() -> bool:
    return bool(os.environ.get("SOLANA_TRACKER_RPC_URL", "").strip())


def _tatum_devnet_configured() -> bool:
    return bool(os.environ.get("TATUM_DEVNET", "").strip())


def _resolve_endpoint(cluster: str, rpc_url_override: str | None = None) -> tuple[str, str, dict[str, str], str]:
    if cluster not in CLUSTERS:
        raise ValueError(f"Unsupported Solana cluster '{cluster}'. Choose from: {', '.join(CLUSTERS)}")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    tracker_rpc = os.environ.get("SOLANA_TRACKER_RPC_URL", "").strip()
    tracker_wss = os.environ.get("SOLANA_TRACKER_WSS_URL", "").strip()
    tracker_key = os.environ.get("SOLANA_TRACKER_ACCESS_KEY", "").strip()
    tatum_devnet = os.environ.get("TATUM_DEVNET", "").strip()
    tatum_key = os.environ.get("TATUM_API_KEY", "").strip()

    if rpc_url_override:
        rpc_url = _valid_rpc_url(rpc_url_override.strip())
        wss_url = rpc_url.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        provider = "custom"
        if tracker_key and tracker_rpc and urlparse(rpc_url).netloc == urlparse(tracker_rpc).netloc:
            headers["x-api-key"] = tracker_key
            headers["Authorization"] = f"Bearer {tracker_key}"
            provider = "solana-tracker"
        elif tatum_key and tatum_devnet and urlparse(rpc_url).netloc == urlparse(tatum_devnet).netloc:
            headers["x-api-key"] = tatum_key
            provider = "tatum-devnet"
        return rpc_url, wss_url, headers, provider

    if cluster == "edgenet":
        return EDGENET_RPC, EDGENET_WSS, headers, "solana-edgenet"
    if cluster == "devnet":
        if tatum_devnet:
            rpc_url = _valid_rpc_url(tatum_devnet)
            wss_url = rpc_url.replace("https://", "wss://", 1)
            if tatum_key:
                headers["x-api-key"] = tatum_key
            return rpc_url, wss_url, headers, "tatum-devnet"
        return DEVNET_RPC, DEVNET_WSS, headers, "solana-devnet"

    # mainnet-beta prefers SOLANA_TRACKER_RPC_URL / SOLANA_TRACKER_WSS_URL / SOLANA_TRACKER_ACCESS_KEY
    if tracker_rpc:
        rpc_url = _valid_rpc_url(tracker_rpc)
        wss_url = tracker_wss or rpc_url.replace("https://", "wss://", 1)
        if tracker_key:
            headers["x-api-key"] = tracker_key
            headers["Authorization"] = f"Bearer {tracker_key}"
        return rpc_url, wss_url, headers, "solana-tracker"
    return MAINNET_FALLBACK_RPC, MAINNET_FALLBACK_WSS, headers, "solana-public-mainnet"


def cluster_config(cluster: str, rpc_url_override: str | None = None) -> dict:
    rpc_url, wss_url, _, provider = _resolve_endpoint(cluster, rpc_url_override)
    # Never expose raw query tokens or access keys in returned config
    parsed = urlparse(rpc_url)
    display_rpc = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    parsed_ws = urlparse(wss_url)
    display_wss = f"{parsed_ws.scheme}://{parsed_ws.netloc}{parsed_ws.path}"
    return {
        "cluster": cluster,
        "rpc_url": display_rpc,
        "wss_url": display_wss,
        "provider": provider,
        "solana_tracker_configured": _solana_tracker_configured(),
        "solana_tracker_key_set": bool(os.environ.get("SOLANA_TRACKER_ACCESS_KEY", "").strip()),
        "tatum_devnet_configured": _tatum_devnet_configured(),
        "tatum_key_set": bool(os.environ.get("TATUM_API_KEY", "").strip()),
        "allow_airdrop": cluster in ("edgenet", "devnet"),
        "max_airdrop_sol": 1000 if cluster == "edgenet" else (5 if cluster == "devnet" else 0),
        "requires_mainnet_confirmation": cluster == "mainnet-beta",
        "expected_genesis_hash": EDGENET_GENESIS if cluster == "edgenet" else None,
        "info_url": EDGENET_INFO_URL if cluster == "edgenet" else None,
    }


def rpc_call(cluster: str, method: str, params: list | None = None,
             rpc_url_override: str | None = None, timeout: int = 12) -> dict:
    rpc_url, _, headers, _ = _resolve_endpoint(cluster, rpc_url_override)
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode("utf-8")
    req = Request(rpc_url, data=payload, headers=headers, method="POST")
    try:
        with build_opener(_NoRedirect()).open(req, timeout=timeout) as resp:
            raw = resp.read(262144)
    except HTTPError as exc:
        detail = exc.read(1024).decode("utf-8", errors="replace")
        raise RuntimeError(f"Solana RPC HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Solana RPC unreachable: {exc.reason}") from exc
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError("Invalid JSON-RPC response")
    if "error" in data and data["error"] is not None:
        err = data["error"]
        msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
        raise RuntimeError(f"Solana RPC error ({method}): {msg}")
    return data.get("result")


def rpc_batch(cluster: str, calls: list[tuple[str, list | None]],
              rpc_url_override: str | None = None, timeout: int = 12) -> list:
    rpc_url, _, headers, _ = _resolve_endpoint(cluster, rpc_url_override)
    payload = json.dumps([
        {"jsonrpc": "2.0", "id": idx + 1, "method": method, "params": params or []}
        for idx, (method, params) in enumerate(calls)
    ]).encode("utf-8")
    req = Request(rpc_url, data=payload, headers=headers, method="POST")
    try:
        with build_opener(_NoRedirect()).open(req, timeout=timeout) as resp:
            raw = resp.read(262144)
    except HTTPError as exc:
        detail = exc.read(1024).decode("utf-8", errors="replace")
        raise RuntimeError(f"Solana RPC HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"Solana RPC unreachable: {exc.reason}") from exc
    items = json.loads(raw.decode("utf-8"))
    if not isinstance(items, list):
        raise RuntimeError("Invalid JSON-RPC batch response")
    by_id = {item.get("id"): item for item in items if isinstance(item, dict)}
    results = []
    for idx, (method, _) in enumerate(calls):
        item = by_id.get(idx + 1)
        if not item:
            raise RuntimeError(f"Missing JSON-RPC response for {method}")
        if "error" in item and item["error"] is not None:
            err = item["error"]
            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise RuntimeError(f"Solana RPC error ({method}): {msg}")
        results.append(item.get("result"))
    return results


def fetch_edgenet_info(timeout: int = 10) -> dict:
    req = Request(EDGENET_INFO_URL, headers={"Accept": "application/json", "User-Agent": "crust-toolchain/1.0"})
    with build_opener(_NoRedirect()).open(req, timeout=timeout) as resp:
        raw = resp.read(524288)
    info = json.loads(raw.decode("utf-8"))
    features = info.get("features") or []
    extra = info.get("extra_features") or []
    deactivated = info.get("deactivated_features") or {}
    join = info.get("join") or {}
    return {
        "source": EDGENET_INFO_URL,
        "genesis_hash": info.get("genesis_hash"),
        "genesis_matches_pin": info.get("genesis_hash") == EDGENET_GENESIS,
        "shred_version": info.get("shred_version"),
        "faucet": info.get("faucet") or {},
        "active_features_count": len(features),
        "extra_features": extra,
        "deactivated_features_count": deactivated.get("count", 0),
        "compatible_clients": join.get("compatible") or [],
        "stake_commands": join.get("stake_commands", ""),
    }


def cluster_info(cluster: str, rpc_url_override: str | None = None) -> dict:
    cfg = cluster_config(cluster, rpc_url_override)
    result = dict(cfg)
    try:
        if cfg["provider"] == "tatum-devnet":
            # Tatum free tier disallows JSON-RPC batch arrays (HTTP 402) and caps at 3 RPS.
            # Two single calls (getEpochInfo + getVersion) stay under 3 RPS and return slot + version.
            epoch = rpc_call(cluster, "getEpochInfo", [], rpc_url_override=rpc_url_override)
            version = rpc_call(cluster, "getVersion", [], rpc_url_override=rpc_url_override)
            slot = epoch.get("absoluteSlot") if isinstance(epoch, dict) else None
            genesis = None
        else:
            genesis, version, slot, epoch = rpc_batch(
                cluster,
                [
                    ("getGenesisHash", []),
                    ("getVersion", []),
                    ("getSlot", []),
                    ("getEpochInfo", []),
                ],
                rpc_url_override=rpc_url_override,
            )
        result.update({
            "online": True,
            "genesis_hash": genesis,
            "genesis_matches_pin": (genesis == EDGENET_GENESIS) if cluster == "edgenet" else True,
            "version": version,
            "slot": slot,
            "epoch_info": epoch,
        })
    except Exception as exc:
        result.update({"online": False, "rpc_error": str(exc)})
    if cluster == "edgenet":
        try:
            result["edgenet_info"] = fetch_edgenet_info()
        except Exception as exc:
            result["edgenet_info_error"] = str(exc)
    return result


def generate_keypair() -> dict:
    try:
        from solders.keypair import Keypair
        kp = Keypair()
        secret = bytes(kp)
        pubkey = str(kp.pubkey())
    except ImportError:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat
        priv = Ed25519PrivateKey.generate()
        priv_raw = priv.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        pub_raw = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        secret = priv_raw + pub_raw
        pubkey = _b58encode(pub_raw)
    return {
        "pubkey": pubkey,
        "secret_key_array": list(secret),
        "secret_key_b64": base64.b64encode(secret).decode("ascii"),
    }


def _validate_pubkey(pubkey: str) -> str:
    if not isinstance(pubkey, str) or not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", pubkey.strip()):
        raise ValueError("Invalid Solana base58 public key.")
    return pubkey.strip()


def get_balance(cluster: str, pubkey: str, rpc_url_override: str | None = None) -> dict:
    pubkey = _validate_pubkey(pubkey)
    cfg = cluster_config(cluster, rpc_url_override)
    if cfg["provider"] == "tatum-devnet":
        bal = rpc_call(cluster, "getBalance", [pubkey, {"commitment": "confirmed"}], rpc_url_override=rpc_url_override)
        acct = rpc_call(cluster, "getAccountInfo", [pubkey, {"encoding": "base64", "commitment": "confirmed"}], rpc_url_override=rpc_url_override)
    else:
        bal, acct = rpc_batch(
            cluster,
            [
                ("getBalance", [pubkey, {"commitment": "confirmed"}]),
                ("getAccountInfo", [pubkey, {"encoding": "base64", "commitment": "confirmed"}]),
            ],
            rpc_url_override=rpc_url_override,
        )
    lamports = bal.get("value", 0) if isinstance(bal, dict) else int(bal or 0)
    val = acct.get("value") if isinstance(acct, dict) else None
    return {
        "cluster": cluster,
        "pubkey": pubkey,
        "lamports": lamports,
        "sol": round(lamports / 1_000_000_000, 9),
        "exists": val is not None,
        "executable": bool(val.get("executable")) if isinstance(val, dict) else False,
        "owner": val.get("owner") if isinstance(val, dict) else None,
        "space": val.get("space") if isinstance(val, dict) else 0,
    }


def request_airdrop(cluster: str, pubkey: str, sol: float = 2.0, rpc_url_override: str | None = None) -> dict:
    pubkey = _validate_pubkey(pubkey)
    if cluster == "mainnet-beta":
        raise ValueError("Airdrop is disabled on mainnet-beta.")
    cfg = cluster_config(cluster, rpc_url_override)
    sol_f = float(sol)
    if not (0.01 <= sol_f <= cfg["max_airdrop_sol"]):
        raise ValueError(f"Airdrop amount must be between 0.01 and {cfg['max_airdrop_sol']} SOL on {cluster}.")
    lamports = int(round(sol_f * 1_000_000_000))
    used_provider = cfg["provider"]
    try:
        sig = rpc_call(cluster, "requestAirdrop", [pubkey, lamports], rpc_url_override=rpc_url_override, timeout=20)
    except Exception:
        if cluster == "devnet" and cfg["provider"] == "tatum-devnet" and not rpc_url_override:
            sig = rpc_call("devnet", "requestAirdrop", [pubkey, lamports], rpc_url_override=DEVNET_RPC, timeout=20)
            used_provider = "solana-devnet-faucet"
        else:
            raise
    return {
        "cluster": cluster,
        "provider": used_provider,
        "pubkey": pubkey,
        "requested_sol": sol_f,
        "requested_lamports": lamports,
        "signature": sig,
        "explorer_url": explorer_tx_url(cluster, str(sig)),
    }


def inspect_elf(elf_bytes: bytes) -> dict:
    if not isinstance(elf_bytes, (bytes, bytearray)) or len(elf_bytes) < 64:
        raise ValueError("Artifact is too small to be a valid ELF64 sBPF binary.")
    if elf_bytes[:4] != b"\x7fELF":
        raise ValueError("Artifact does not start with ELF magic bytes (\\x7fELF).")
    ei_class = elf_bytes[4]
    ei_data = elf_bytes[5]
    e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags, e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum = struct.unpack_from(
        "<HHIQQQIHHHHH", elf_bytes, 16
    )
    machine_label = {0xF7: "EM_BPF (0xF7)", 0x107: "EM_SBPF (0x107)"}.get(e_machine, f"0x{e_machine:x}")
    return {
        "valid_elf": True,
        "valid_sbpf": ei_class == 2 and ei_data == 1 and e_machine in (0xF7, 0x107),
        "size_bytes": len(elf_bytes),
        "sha256": hashlib.sha256(elf_bytes).hexdigest(),
        "elf_class": "ELF64" if ei_class == 2 else f"class-{ei_class}",
        "endianness": "little-endian" if ei_data == 1 else f"endian-{ei_data}",
        "machine": machine_label,
        "sbpf_flags": e_flags,
        "entry_point": hex(e_entry),
        "program_headers": e_phnum,
        "section_headers": e_shnum,
    }


def explorer_tx_url(cluster: str, signature: str) -> str:
    if cluster == "mainnet-beta":
        return f"https://explorer.solana.com/tx/{signature}"
    if cluster == "devnet":
        return f"https://explorer.solana.com/tx/{signature}?cluster=devnet"
    return f"https://explorer.solana.com/tx/{signature}?cluster=custom&customUrl=https%3A%2F%2Fedgenet.solana.com"


def explorer_address_url(cluster: str, address: str) -> str:
    if cluster == "mainnet-beta":
        return f"https://explorer.solana.com/address/{address}"
    if cluster == "devnet":
        return f"https://explorer.solana.com/address/{address}?cluster=devnet"
    return f"https://explorer.solana.com/address/{address}?cluster=custom&customUrl=https%3A%2F%2Fedgenet.solana.com"


def _parse_keypair_input(keypair_input) -> list[int]:
    if isinstance(keypair_input, list) and len(keypair_input) == 64 and all(isinstance(x, int) and 0 <= x <= 255 for x in keypair_input):
        return keypair_input
    if isinstance(keypair_input, (bytes, bytearray)) and len(keypair_input) == 64:
        return list(keypair_input)
    if isinstance(keypair_input, str):
        text = keypair_input.strip()
        if text.startswith("["):
            parsed = json.loads(text)
            return _parse_keypair_input(parsed)
        raw = base64.b64decode(text)
        return _parse_keypair_input(raw)
    raise ValueError("Keypair must be a 64-byte Solana JSON array or base64 secret key.")


def _find_solana_cli() -> str | None:
    found = shutil.which("solana")
    if found:
        return found
    for candidate in (
        Path.home() / ".local/share/solana/install/active_release/bin/solana",
        Path("/opt/solana/bin/solana"),
        Path("/usr/local/bin/solana"),
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def deploy_program(
    elf_bytes: bytes,
    cluster: str,
    keypair=None,
    program_keypair=None,
    confirm_mainnet: bool = False,
    rpc_url_override: str | None = None,
    use_e2b_fallback: bool = True,
) -> dict:
    """Deploy a compiled native sBPF ELF program to Solana EdgeNet, Devnet, or Mainnet-beta."""
    elf_info = inspect_elf(elf_bytes)
    if not elf_info["valid_sbpf"]:
        raise ValueError(f"ELF binary is not a valid Solana sBPF image ({elf_info['machine']}).")
    if cluster not in CLUSTERS:
        raise ValueError(f"Unsupported Solana cluster '{cluster}'.")
    if cluster == "mainnet-beta" and not confirm_mainnet:
        raise ValueError("Mainnet deployment requires explicit confirmation (confirm_mainnet=true).")

    rpc_url, _, headers, provider = _resolve_endpoint(cluster, rpc_url_override)
    cfg = cluster_config(cluster, rpc_url_override)

    # Effective RPC URL for solana CLI (supports ?api-key=... when Solana Tracker URL already includes it,
    # or header-based auth isn't needed for public/keyed URLs)
    effective_cli_url = rpc_url
    tracker_key = os.environ.get("SOLANA_TRACKER_ACCESS_KEY", "").strip()
    if provider == "solana-tracker" and tracker_key and "api-key=" not in effective_cli_url and "api_key=" not in effective_cli_url:
        sep = "&" if "?" in effective_cli_url else "?"
        effective_cli_url = f"{effective_cli_url}{sep}api-key={tracker_key}"

    solana_bin = _find_solana_cli()

    if solana_bin:
        with tempfile.TemporaryDirectory(prefix="crust-sol-deploy-") as tmp:
            tmp_dir = Path(tmp)
            so_path = tmp_dir / "program.so"
            so_path.write_bytes(elf_bytes)

            payer_path = tmp_dir / "payer.json"
            if keypair is not None:
                payer_arr = _parse_keypair_input(keypair)
                payer_path.write_text(json.dumps(payer_arr), encoding="utf-8")
            else:
                gen = generate_keypair()
                payer_path.write_text(json.dumps(gen["secret_key_array"]), encoding="utf-8")
            os.chmod(payer_path, 0o600)

            cmd = [
                solana_bin, "program", "deploy",
                str(so_path),
                "--url", effective_cli_url,
                "--keypair", str(payer_path),
                "--output", "json",
            ]
            if program_keypair is not None:
                prog_path = tmp_dir / "program-keypair.json"
                prog_path.write_text(json.dumps(_parse_keypair_input(program_keypair)), encoding="utf-8")
                os.chmod(prog_path, 0o600)
                cmd += ["--program-id", str(prog_path)]

            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            # Sanitize any access key out of output
            stdout = proc.stdout.replace(tracker_key, "***") if tracker_key else proc.stdout
            stderr = proc.stderr.replace(tracker_key, "***") if tracker_key else proc.stderr
            if proc.returncode != 0:
                raise RuntimeError(f"solana program deploy failed (exit {proc.returncode}): {(stderr or stdout)[-1500:]}")
            parsed_out = {}
            try:
                parsed_out = json.loads(stdout)
            except json.JSONDecodeError:
                m = re.search(r"Program Id:\s*([1-9A-HJ-NP-Za-km-z]{32,44})", stdout)
                if m:
                    parsed_out["programId"] = m.group(1)
            program_id = parsed_out.get("programId") or parsed_out.get("program_id")
            sig = parsed_out.get("signature")
            return {
                "status": "deployed",
                "executor": "local-solana-cli",
                "cluster": cluster,
                "provider": provider,
                "rpc_url": cfg["rpc_url"],
                "program_id": program_id,
                "signature": sig,
                "elf": elf_info,
                "explorer_program_url": explorer_address_url(cluster, program_id) if program_id else None,
                "explorer_tx_url": explorer_tx_url(cluster, sig) if sig else None,
                "raw_output": parsed_out or stdout.strip(),
            }

    # Try E2B sandbox deployment if E2B_API_KEY is configured and allowed
    if use_e2b_fallback and os.environ.get("E2B_API_KEY"):
        from e2b_runtime.controller import deploy_solana_in_e2b
        return deploy_solana_in_e2b(
            elf_bytes=elf_bytes,
            cluster=cluster,
            rpc_url=effective_cli_url,
            display_rpc_url=cfg["rpc_url"],
            provider=provider,
            keypair_array=_parse_keypair_input(keypair) if keypair is not None else generate_keypair()["secret_key_array"],
            program_keypair_array=_parse_keypair_input(program_keypair) if program_keypair is not None else None,
            elf_info=elf_info,
        )

    # Otherwise return an honest, ready-to-execute CLI deploy bundle (never fake a deployment!)
    cli_rpc = cfg["rpc_url"]
    return {
        "status": "cli_ready",
        "executor": "none-local-solana-cli-missing",
        "cluster": cluster,
        "provider": provider,
        "rpc_url": cli_rpc,
        "elf": elf_info,
        "commands": [
            f"solana config set --url {cli_rpc}",
            *(["solana airdrop 10"] if cluster in ("edgenet", "devnet") else []),
            f"solana program deploy program.so --url {cli_rpc}",
        ],
        "note": "Solana CLI is not installed on this host and E2B sandbox deploy was not invoked. Run the commands above or connect an E2B template with Solana CLI.",
    }
