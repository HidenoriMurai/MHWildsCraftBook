"""Build the three Linux/ARM64 programs and Vue assets from one immutable commit."""

import hashlib
from pathlib import Path
import subprocess

from local_env import ROOT, SetupError, require, run


def build(target: Path, arch: str, source=None):
    for component in ("backend", "frontend"):
        args = ["docker", "buildx", "build", "-f", f"{component}/Dockerfile", "--target", "release",
                "--output", f"type=local,dest={target}"]
        if component == "backend":
            args.extend(["--build-arg", f"RELEASE_ARCH={arch}"])
        subprocess.run([*args, "-" if source is not None else "."], cwd=ROOT, input=source, check=True)
    for program in ("api", "migrate", "account"):
        binary = target / "bin" / program
        with binary.open("rb") as file:
            header = file.read(20)
        require(header.startswith(b"\x7fELF\x02\x01") and
                int.from_bytes(header[18:20], "little") == {"arm64": 183, "amd64": 62}[arch]
                and binary.stat().st_mode & 0o111, "実行形式を確認してください。")
    require((target / "public/index.html").is_file(), "Vueの配信ファイルがありません。")


def main():
    revision = run(["git", "rev-parse", "--verify", "HEAD^{commit}"], "対象コミットの取得").decode().strip()
    destination = ROOT / "out" / revision
    require(not destination.exists(), "出力先に既存の成果物があります。空のチェックアウトを使ってください。")
    source = run(["git", "archive", revision, "--", "backend", "frontend", "mock/assets", ".dockerignore"],
                 "ビルド入力の固定")
    destination.mkdir(parents=True, exist_ok=False)
    build(destination, "arm64", source)
    runtime = destination / "runtime"
    runtime.mkdir()
    for name in ("https.conf", "challenge.conf", "mhw-api.service", "fetch_api.py", "roles.sql", "migrate.sql"):
        (runtime / name).write_bytes(run(["git", "show", f"{revision}:infra/release/{name}"], "配置ファイルの取得"))
    (destination / "COMMIT").write_text(revision + "\n")
    lines = []
    for path in sorted(destination.rglob("*")):
        require(not path.is_symlink(), "リンクを含む成果物は配布できません。")
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.relative_to(destination).as_posix()}\n")
    manifest = "".join(lines).encode()
    (destination / "SHA256SUMS").write_bytes(manifest)
    print("Linux/ARM64", revision, "SHA256SUMS sha256", hashlib.sha256(manifest).hexdigest())


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        raise SystemExit(str(error)) from None
