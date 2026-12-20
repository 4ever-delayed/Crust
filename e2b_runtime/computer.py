"""E2B Crust Computer: virtual Linux desktop (XFCE + VNC streaming + compiler browser)."""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
import os
import shlex
import time


@dataclass
class CrustComputerSession:
    sandbox_id: str
    stream_url: str
    view_only_url: str
    resolution: tuple[int, int]
    created_at: float
    timeout_s: int
    workspace_dir: str = "/home/user/crust-workspace"
    _sandbox: object = field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "sandbox_id": self.sandbox_id,
            "stream_url": self.stream_url,
            "view_only_url": self.view_only_url,
            "resolution": list(self.resolution),
            "created_at": self.created_at,
            "timeout_s": self.timeout_s,
            "workspace_dir": self.workspace_dir,
        }


def launch_crust_computer(
    resolution: tuple[int, int] = (1280, 720),
    dpi: int = 96,
    timeout: int = 600,
    initial_url: str | None = None,
    bootstrap_crust: bool = True,
) -> CrustComputerSession:
    if not os.environ.get("E2B_API_KEY"):
        raise ValueError("E2B_API_KEY must be set to launch a Crust Computer.")

    from e2b_desktop import Sandbox

    sb = Sandbox.create(resolution=resolution, dpi=dpi, timeout=timeout)
    try:
        sb.stream.start(require_auth=True)
        auth_key = sb.stream.get_auth_key()
        stream_url = sb.stream.get_url(auto_connect=True, view_only=False, auth_key=auth_key, resize="scale")
        view_only_url = sb.stream.get_url(auto_connect=True, view_only=True, auth_key=auth_key, resize="scale")

        # Prepare workspace folder and bootstrap Crust repo for in-computer CLI/browser use
        setup_parts = ["mkdir -p /home/user/crust-workspace"]
        if bootstrap_crust:
            setup_parts.append(
                "(test -d /home/user/crust || git clone --depth 1 https://github.com/Solizardking/Crust.git /home/user/crust) >/tmp/crust-setup.log 2>&1 &"
            )
        sb.commands.run(" && ".join(setup_parts), timeout=20)

        if initial_url:
            try:
                sb.open(initial_url)
            except Exception:
                sb.commands.run(
                    f"DISPLAY=:0 nohup xdg-open {shlex.quote(initial_url)} >/dev/null 2>&1 &",
                    timeout=10,
                )

        return CrustComputerSession(
            sandbox_id=sb.sandbox_id,
            stream_url=stream_url,
            view_only_url=view_only_url,
            resolution=resolution,
            created_at=time.time(),
            timeout_s=timeout,
            _sandbox=sb,
        )
    except Exception:
        try:
            sb.kill()
        except Exception:
            pass
        raise


def exec_computer_command(session: CrustComputerSession, command: str, timeout: int = 60) -> dict:
    if not session._sandbox:
        raise RuntimeError("Crust Computer session is no longer active.")
    sb = session._sandbox
    res = sb.commands.run(command, timeout=timeout)
    return {
        "sandbox_id": session.sandbox_id,
        "exit_code": res.exit_code,
        "stdout": res.stdout,
        "stderr": res.stderr,
    }


def open_browser_url(session: CrustComputerSession, url: str) -> dict:
    if not session._sandbox:
        raise RuntimeError("Crust Computer session is no longer active.")
    if not (url.startswith("https://") or url.startswith("http://")):
        raise ValueError("URL must start with https:// or http://")
    sb = session._sandbox
    try:
        sb.open(url)
    except Exception:
        sb.commands.run(f"DISPLAY=:0 nohup xdg-open {shlex.quote(url)} >/dev/null 2>&1 &", timeout=10)
    return {"sandbox_id": session.sandbox_id, "opened_url": url}


def push_file_to_computer(session: CrustComputerSession, filename: str, content: str) -> dict:
    if not session._sandbox:
        raise RuntimeError("Crust Computer session is no longer active.")
    safe_name = os.path.basename(filename).strip()
    if not safe_name or "/" in safe_name or safe_name.startswith("."):
        raise ValueError("Invalid filename.")
    remote_path = f"{session.workspace_dir}/{safe_name}"
    session._sandbox.files.write(remote_path, content)
    return {"sandbox_id": session.sandbox_id, "remote_path": remote_path, "bytes": len(content.encode("utf-8"))}


def capture_computer_screenshot(session: CrustComputerSession) -> dict:
    if not session._sandbox:
        raise RuntimeError("Crust Computer session is no longer active.")
    raw = bytes(session._sandbox.screenshot())
    return {
        "sandbox_id": session.sandbox_id,
        "mime": "image/png",
        "size_bytes": len(raw),
        "image_base64": base64.b64encode(raw).decode("ascii"),
    }


def stop_crust_computer(session: CrustComputerSession) -> dict:
    if session._sandbox:
        try:
            session._sandbox.stream.stop()
        except Exception:
            pass
        try:
            session._sandbox.kill()
        except Exception:
            pass
        session._sandbox = None
    return {"sandbox_id": session.sandbox_id, "status": "stopped"}
