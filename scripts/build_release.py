"""Build and smoke-test a CLI archive on this machine; never publish."""
import argparse
import hashlib
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--target", required=True)
    p.add_argument("--out", type=Path, default=ROOT / "release-out")
    args = p.parse_args()
    arch = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64",
            "arm64": "arm64"}.get(platform.machine().lower())
    host = {"Darwin": "macos", "Windows": "windows", "Linux": "linux"}.get(platform.system())
    if args.target != f"{host}-{arch}" or not host or not arch:
        p.error(f"target label does not match this host ({host}-{arch})")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    executable = "crust.exe" if os.name == "nt" else "crust"
    with tempfile.TemporaryDirectory(prefix="crust-build-") as folder:
        job = Path(folder)
        subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", "--onefile",
                        "--name", "crust", "--paths", str(ROOT),
                        "--distpath", str(job / "dist"), "--workpath", str(job / "work"),
                        "--specpath", str(job), "--add-data", f"{ROOT / 'prover/corpus'}:prover/corpus",
                        str(ROOT / "crust")], cwd=ROOT, check=True)
        stage = job / "package"
        stage.mkdir()
        for name in ("LICENSE", "NOTICE"):
            shutil.copy2(ROOT / name, stage)
        shutil.copy2(job / "dist" / executable, stage)
        src = ROOT / "chains/examples/solana_transfer.crust"
        cli = str(stage / executable)
        subprocess.run([cli, "check", str(src)], cwd=job, check=True)
        subprocess.run([cli, "compile", str(src), "--chain", "solana",
                        "--out-dir", str(job / "compiled"), "--with-compact"], cwd=job, check=True)
        subprocess.run([cli, "compact", str(src), "--json"], cwd=job, check=True, stdout=subprocess.DEVNULL)
        for name in ("hello", "counter"):
            fixture = ROOT / f"native/examples/{name}.crust"
            if fixture.is_file():
                subprocess.run([cli, "compile", str(fixture), "--target", f"sbpf-{name}",
                                "--out", str(job / f"{name}.so")], cwd=job, check=True)
        malformed = job / "invalid.crust"
        malformed.write_text("spec bad { chain nonsense; }", encoding="utf-8")
        bad = subprocess.run([cli, "check", str(malformed)], cwd=job, capture_output=True)
        if bad.returncode != 2 or b"unknown chain" not in bad.stderr:
            raise RuntimeError("binary did not reject malformed source")
        archive = out / ("crust-" + args.target + (".zip" if os.name == "nt" else ".tar.gz"))
        if os.name == "nt":
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as dest:
                for path in sorted(stage.iterdir()):
                    dest.write(path, path.name)
        else:
            shutil.make_archive(str(archive)[:-7], "gztar", stage)
    with archive.open("rb") as src_file:
        digest = hashlib.file_digest(src_file, "sha256").hexdigest()
    archive.with_name(archive.name + ".sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="ascii")
    print(archive)


if __name__ == "__main__":
    main()
