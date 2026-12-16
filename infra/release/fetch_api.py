"""ExecStartPre. No static AWS credentials or secret values in the unit."""
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    instance = os.environ.get("DB_INSTANCE_ID", "")
    if os.environ.get("APP_ENV") != "production" or not re.fullmatch("mhw-[a-z0-9]{6,20}", instance):
        return False
    result = subprocess.run(
        ["/usr/local/bin/aws", "secretsmanager", "get-secret-value", "--region", "ap-northeast-1",
         "--secret-id", f"{instance}/api", "--query", "SecretString", "--output", "text", "--no-cli-pager"],
        capture_output=True, timeout=30, check=False)
    value = result.stdout.removesuffix(b"\n")
    if result.returncode or not re.fullmatch(b"[0-9a-f]{64}", value):
        return False
    path = Path("/run/mhw-api/api_password")
    with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "wb") as target:
        target.write(value)
    return True


if __name__ == "__main__":
    try:
        if main():
            sys.exit(0)
    except (OSError, subprocess.SubprocessError):
        pass
    sys.exit("API 用の認証情報を準備できません。")
