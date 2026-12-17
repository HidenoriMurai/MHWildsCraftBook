"""Check each Terraform root in a fresh workspace. Never load real state, variables, credentials or backends."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1] / "infra/terraform"
IMAGE = "hashicorp/terraform:1.17.3@sha256:6d6999dfef9c3b8c2e2b34bd13cd8c5f856b17565933d505c62add4893891a0f"


def package(folder):
    output = folder / "build/release.zip"
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "w") as archive:
        item = zipfile.ZipInfo("release_ip.py", (2026, 1, 1, 0, 0, 0))
        item.external_attr = 0o100644 << 16
        archive.writestr(item, (folder / item.filename).read_bytes())


def terraform(folder, *args):
    network = [] if args[0] == "init" else ["--network", "none"]
    subprocess.run(["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
                    *network, "-e", "CHECKPOINT_DISABLE=1",
                    "-e", "AWS_EC2_METADATA_DISABLED=true", "-v", f"{folder}:/work", "-w", "/work",
                    IMAGE, *args], check=True)


def check(root):
    with tempfile.TemporaryDirectory(prefix="mhw-tf-") as workspace:
        folder = Path(workspace)
        for name in ("*.tf", "*.tftest.hcl", ".terraform.lock.hcl", "release_ip.py"):
            for path in root.glob(name):
                if path.name != "override.tf" and not path.name.endswith("_override.tf"):
                    shutil.copyfile(path, folder / path.name)
        if root.name == "demo":
            fixture = Path("tests/fixed_ip/main.tf")
            (folder / fixture.parent).mkdir(parents=True)
            shutil.copyfile(root / fixture, folder / fixture)
            package(folder)
        print(root.name, flush=True)
        terraform(folder, "fmt", "-check", "-recursive", "-diff")
        terraform(folder, "init", "-backend=false", "-lockfile=readonly", "-input=false", "-no-color")
        terraform(folder, "validate", "-no-color")
        terraform(folder, "test", "-no-color")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-only", action="store_true", help="only build the local Lambda zip")
    if parser.parse_args().package_only:
        package(ROOT / "demo")
    else:
        for stack in ("shared", "demo", "recovery"):
            check(ROOT / stack)
