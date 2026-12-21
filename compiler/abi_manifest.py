"""Load a Crust Anchor ABI manifest or an Anchor IDL into one shape.

`crust idl-import` writes ``crust/anchor-abi/v1``. Export, client
generation, and bench all read that manifest. An Anchor IDL is accepted
and converted through the importer so a round-trip can start from either
file.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .anchor_idl import (
    ANCHOR_CUSTOM_ERROR_OFFSET,
    DISCRIMINATOR_LEN,
    AnchorIdlError,
    account_discriminator,
    instruction_discriminator,
    parse_idl,
)

SCHEMA = "crust/anchor-abi/v1"


def load_json(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise AnchorIdlError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AnchorIdlError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise AnchorIdlError(f"{path} must contain a JSON object")
    return data


def looks_like_idl(data: dict) -> bool:
    return "instructions" in data and data.get("schema") != SCHEMA and (
        "metadata" in data or "name" in data or "accounts" in data
    )


def load_manifest(path: Path) -> dict:
    data = load_json(path)
    if data.get("schema") == SCHEMA:
        return validate_manifest(data)
    if looks_like_idl(data):
        return parse_idl(data).to_manifest()
    raise AnchorIdlError(
        f"{path} is neither a {SCHEMA} manifest nor an Anchor IDL")


def _disc_bytes(entry: Any, what: str) -> bytes:
    if isinstance(entry, dict):
        if "bytes" in entry and isinstance(entry["bytes"], list):
            raw = bytes(entry["bytes"])
        elif "hex" in entry:
            raw = bytes.fromhex(entry["hex"])
        else:
            raise AnchorIdlError(f"{what} is missing discriminator bytes")
    elif isinstance(entry, list):
        raw = bytes(entry)
    elif isinstance(entry, str):
        raw = bytes.fromhex(entry)
    else:
        raise AnchorIdlError(f"{what} discriminator is malformed")
    if len(raw) != DISCRIMINATOR_LEN:
        raise AnchorIdlError(f"{what} discriminator must be {DISCRIMINATOR_LEN} bytes")
    return raw


def validate_manifest(manifest: dict) -> dict:
    if manifest.get("schema") != SCHEMA:
        raise AnchorIdlError(f"ABI schema must be {SCHEMA}")
    name = manifest.get("program")
    if not isinstance(name, str) or not name:
        raise AnchorIdlError("ABI manifest is missing a program name")
    instructions = manifest.get("instructions")
    if not isinstance(instructions, list) or not instructions:
        raise AnchorIdlError("ABI manifest must declare a non-empty instructions array")
    for ix in instructions:
        if not isinstance(ix, dict) or "name" not in ix:
            raise AnchorIdlError("each ABI instruction needs a name")
        rust = ix.get("rustName") or ix["name"]
        expected = instruction_discriminator(rust)
        got = _disc_bytes(ix.get("discriminator"), f"instruction {ix['name']}")
        if got != expected:
            raise AnchorIdlError(
                f"instruction {ix['name']} discriminator {got.hex()} "
                f"does not match sha256(global:{rust})[:8]")
        if not isinstance(ix.get("accounts"), list):
            raise AnchorIdlError(f"instruction {ix['name']} is missing accounts")
        if not isinstance(ix.get("args"), list):
            raise AnchorIdlError(f"instruction {ix['name']} is missing args")
    for account in manifest.get("accounts") or []:
        if not isinstance(account, dict) or "name" not in account:
            raise AnchorIdlError("each ABI account needs a name")
        expected = account_discriminator(account["name"])
        got = _disc_bytes(account.get("discriminator"), f"account {account['name']}")
        if got != expected:
            raise AnchorIdlError(
                f"account {account['name']} discriminator {got.hex()} "
                f"does not match sha256(account:{account['name']})[:8]")
    for index, err in enumerate(manifest.get("errors") or []):
        if not isinstance(err, dict) or "name" not in err:
            raise AnchorIdlError("each ABI error needs a name")
        code = err.get("code", ANCHOR_CUSTOM_ERROR_OFFSET + index)
        if not isinstance(code, int) or code < 0:
            raise AnchorIdlError(f"error {err['name']} has invalid code {code!r}")
    return manifest


def disc_list(entry: Any) -> list[int]:
    return list(_disc_bytes(entry, "discriminator"))
