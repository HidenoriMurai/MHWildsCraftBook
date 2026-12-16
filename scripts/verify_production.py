"""Exercise production settings with throwaway TLS endpoints, no host ports or cloud access."""

import json
from pathlib import Path
import platform
import re
import secrets
import subprocess
import tempfile
import time

from local_env import ROOT, SetupError, create, require, run
from package_demo import build
from verify_recipes import TestClient
from verify_auth import CLIENT

HOST = "mhw-abc123.local.ap-northeast-1.rds.amazonaws.com"
ALIAS = HOST.replace(".local.", ".other.")
IP = "192.0.2.15"
ORIGIN = "https://" + IP
RUNTIME = ROOT / "infra/release"


def certificate(directory, name, san):
    cert, key = directory / (name + ".crt"), directory / (name + ".key")
    # Only temporary keys under the private directory. MySQL drops root before reading its key.
    data = run(["openssl", "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
                "-subj", "/CN=" + name, "-addext", "subjectAltName=" + san,
                "-keyout", "/dev/stdout", "-out", str(cert)], "試験証明書の生成")
    key.write_bytes(data)


def config(directory):
    compose = (ROOT / "compose.yaml").read_text()
    nginx, mysql = [re.search(r"image: (" + name + r":\S+@sha256:[0-9a-f]{64})", compose)[1]
                    for name in ("nginx", "mysql")]
    node = (ROOT / "frontend/Dockerfile").read_text().split()[1]
    db = dict(APP_ENV="production", DB_HOST=HOST, DB_INSTANCE_ID="mhw-abc123", DB_NAME="mhw_demo",
              DB_PORT="3306", DB_CA_FILE="/etc/mhw/rds-ca.pem")
    services = {
        "db": {"image": mysql, "networks": {"default": {"aliases": [HOST, ALIAS]}},
               "environment": {"MYSQL_DATABASE": "mhw_demo", "MYSQL_ROOT_PASSWORD_FILE": "/run/db-root"},
               "tmpfs": ["/var/lib/mysql"],
               "command": ["--require-secure-transport=ON", "--character-set-server=utf8mb4",
                           "--collation-server=utf8mb4_0900_bin", "--default-time-zone=+00:00",
                           "--ssl-cert=/run/db.crt", "--ssl-key=/run/db.key", "--ssl-ca=/run/db.crt"],
               "volumes": [f"{directory / name}:/run/{name}:ro" for name in ("db.crt", "db.key", "db-root", "client.cnf")]},
        "frontend": {"image": node, "command": ["sleep", "infinity"]},
    }
    for role in ("api", "account", "migrate"):
        password = f"/run/mhw-{role}/{role}_password"
        # Buildx creates its local export root with mode 0700. Mount the actual
        # artifacts directly, so Linux workers need no access to that private parent.
        service = {"image": nginx, "volumes": [f"{directory}/app/bin/{role}:/opt/mhw/bin/{role}:ro",
                                               f"{directory}/db.crt:/etc/mhw/rds-ca.pem:ro",
                                               f"{directory}/{role}:{password}:ro"],
                   "environment": dict(db, DB_USER="mhw_demo_" + role, DB_PASSWORD_FILE=password)}
        if role == "api":
            service["environment"].update(APP_ORIGIN=ORIGIN, PUBLIC_IPV4=IP, LOGIN_FAILURE_LIMIT="5",
                                          LOGIN_WINDOW_MINUTES="10", LOGIN_BLOCK_MINUTES="5")
            service["volumes"].extend([f"{directory}/app/public:/opt/mhw/public:ro",
                                       f"{RUNTIME}/https.conf:/etc/nginx/conf.d/default.conf:ro",
                                       f"{directory}/web.crt:/etc/mhw/fullchain.pem:ro",
                                       f"{directory}/web.key:/etc/mhw/privkey.pem:ro"])
            services["nginx"] = service
        else:
            service.update(entrypoint=["/opt/mhw/bin/" + role], profiles=["tools"])
            services[role] = service
    return {"services": services, "networks": {"default": {"internal": True}}}


class Trial:
    name = "test"

    def __init__(self, directory):
        self.settings = {"TLS_CERT_FILE": str(directory / "web.crt"), "APP_ORIGIN": ORIGIN}
        path = directory / "compose.json"
        path.write_text(json.dumps(config(directory)))
        self.project = "mhw-smoke-" + secrets.token_hex(10)
        self.args = ["docker", "compose", "--env-file", "/dev/null", "-p", self.project, "-f", str(path)]

    def compose(self, *args, label, data=b""):
        if args[-1] == CLIENT:
            # Reach the private Docker endpoint, verify the IP SAN and send the same Host as the browser.
            require("hostname: 'nginx'," in CLIENT, "HTTPS試験用クライアントを確認してください。")
            args = (*args[:-1], CLIENT.replace("hostname: 'nginx',",
                    "hostname: 'nginx', servername: '', checkServerIdentity: (_, cert) => "
                    "require('node:tls').checkServerIdentity('" + IP + "', cert),"))
            packet = json.loads(data)
            packet["headers"]["Host"] = IP
            data = json.dumps(packet).encode()
        return run([*self.args, *args], label, data=data)

    def sql(self, sql):
        return self.compose("exec", "-T", "db", "mysql", "--defaults-extra-file=/run/client.cnf", "-BN", "mhw_demo",
                            label="試験DBの設定", data=sql.encode()).strip()

    def rejected(self, env, expected):
        result = subprocess.run([*self.args, "run", "-T", "--rm", "--no-deps", "-e", env, "migrate", "up"],
                                capture_output=True, timeout=45)
        require(result.returncode != 0 and expected.encode() in result.stderr, "誤設定での起動拒否を確認できません。")


def ready(probe):
    for _ in range(90):
        try:
            probe()
            return
        except SetupError:
            time.sleep(1)
    raise SetupError("起動確認がタイムアウトしました。")


def verify(trial, users):
    trial.compose("up", "-d", "db", "nginx", "frontend", label="隔離環境の起動")
    ready(lambda: trial.sql("SELECT 1"))
    trial.sql(users + (RUNTIME / "migrate.sql").read_text())
    trial.rejected("DB_NAME=mhw_test", "DB_NAME")
    trial.rejected("DB_CA_FILE=", "DB_CA_FILE")
    trial.rejected("DB_HOST=" + ALIAS, "DB接続エラー（証明書検証）")
    trial.compose("run", "-T", "--rm", "--no-deps", "migrate", "up", label="TLS移行")
    trial.sql((RUNTIME / "roles.sql").read_text())
    require(trial.sql("SELECT COUNT(*) FROM recipes") == b"12", "初期件数が不正です。")
    owner = dict(loginId=secrets.token_hex(12), password=secrets.token_urlsafe(24))
    trial.compose("run", "-T", "--rm", "--no-deps", "account", "create",
                  label="試験アカウント作成", data=json.dumps(owner).encode())
    trial.compose("exec", "-T", "nginx", "nginx", "-t", label="Nginx設定確認")
    trial.compose("exec", "-T", "--user", "nginx", "nginx", "sh", "-c", "test -r /opt/mhw/public/index.html",
                  label="NginxワーカーによるVue配信ファイルの読み取り")
    trial.compose("exec", "-T", "-d", "nginx", "/opt/mhw/bin/api", label="API起動")
    ready(lambda: trial.compose("exec", "-T", "nginx", "/opt/mhw/bin/api", "check", label="API確認"))
    first, second = TestClient(trial), TestClient(trial)
    page = dict(ca=first.ca, method="GET", path="/", headers={}, body="")
    result = json.loads(trial.compose("exec", "-T", "frontend", "node", "-e", CLIENT,
                                      data=json.dumps(page).encode(), label="Vue配信確認"))
    require(result["status"] == 200, f"Vueの初期画面がHTTP {int(result['status'])}を返しました。")
    require("text/html" in result["headers"].get("content-type", "") and 'id="app"' in result["data"],
            "Vueの初期画面の形式が不正です。")
    for client in (first, second):
        client.call("POST", "session", 201, owner)
    detail = first.get("recipes/1")
    first.call("PUT", "recipes/1/favorite", 200, dict(recipeVersion=detail["recipeVersion"], favorite=True))
    require(first.cookie != second.cookie and not detail["favorite"] and second.get("recipes/1")["favorite"],
            "別セッションから保存結果を取得できません。")
    print("production: TLS・誤設定拒否・移行・初期12件・HTTPS・ログイン・保存・共有に合格")


def main():
    with tempfile.TemporaryDirectory(prefix="mhw-stage8-") as folder:
        directory = Path(folder)
        build(directory / "app", {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine()])
        certificate(directory, "db", "DNS:" + HOST)
        certificate(directory, "web", "DNS:nginx,IP:" + IP)
        root = secrets.token_hex(32)
        # The mysql image reads this individual bind mount as its unprivileged UID on Linux.
        # Its host parent remains mode 0700 and the file is mounted only in the disposable DB.
        (directory / "db-root").write_bytes(root.encode())
        create(directory / "client.cnf", f"[client]\nuser=root\npassword={root}\n".encode())
        users = ""
        for role in ("api", "account", "migrate"):
            value = secrets.token_hex(32)
            create(directory / role, value.encode())
            users += f"CREATE USER 'mhw_demo_{role}'@'%' IDENTIFIED BY '{value}' REQUIRE SSL;\n"
        trial = Trial(directory)
        require(not trial.compose("--profile", "tools", "ps", "-aq", label="隔離先照合").strip(), "既存の環境です。")
        try:
            verify(trial, users)
        finally:
            trial.compose("--profile", "tools", "down", label="今回の隔離環境の片付け")
            require(not trial.compose("--profile", "tools", "ps", "-aq", label="片付け確認").strip(), "残存環境があります。")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        raise SystemExit(str(error)) from None
