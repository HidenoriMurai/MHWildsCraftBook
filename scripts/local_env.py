"""ローカルの開発・試験環境の準備、移行、起動と検査を行います。"""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import secrets
import subprocess


ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path.home() / ".config" / "mhwildscraftbook"
APP_FIELDS = {"APP_ORIGIN", "API_PASSWORD_FILE", "MIGRATE_PASSWORD_FILE"}


class SetupError(Exception):
    """Messages are safe to display. Never include command output or setting values."""


def require(ok, message):
    if not ok:
        raise SetupError(message)


def run(args, label, *, data=b"", env=None):
    # Docker and OpenSSL diagnostics can contain local paths and configuration values.
    result = subprocess.run(args, cwd=ROOT, env=env, input=data, capture_output=True)
    require(result.returncode == 0, f"{label}に失敗しました。")
    return result.stdout


def create(path, content):
    # Exclusive creation also prevents overwriting an existing symlink.
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(content)


@dataclass(frozen=True)
class Environment:
    name: str
    project: str

    @property
    def hostname(self):
        return "localhost" if self.name == "development" else "nginx"

    @property
    def directory(self):
        folder = PRIVATE / self.name
        require(not folder.is_symlink() and not folder.resolve().is_relative_to(ROOT),
                "環境別の保存先が不正です。")
        return folder

    @property
    def env_file(self):
        return ROOT / f".env.{self.name}"

    @property
    def settings(self):
        return {
            "APP_ENV": self.name,
            "DB_HOST": "db",
            "DB_PORT": "3306",
            "DB_NAME": "mhw_dev" if self.name == "development" else "mhw_test",
            "MYSQL_ROOT_SECRET_FILE": str(self.directory / "mysql_root"),
            "TLS_CERT_FILE": str(self.directory / "server.crt"),
            "TLS_KEY_FILE": str(self.directory / "server.key"),
            "APP_ORIGIN": "https://" + self.hostname + (":8443" if self.name == "development" else ""),
            "API_PASSWORD_FILE": str(self.directory / "api_password"),
            "MIGRATE_PASSWORD_FILE": str(self.directory / "migrate_password"),
        }

    def init(self):
        folder = self.directory
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        password, key, cert = (folder / name for name in ("mysql_root", "server.key", "server.crt"))
        if not self.env_file.exists() and not any(p.exists() for p in (password, key, cert)):
            # Only a fresh environment gets new secrets. Never rotate an existing DB's password.
            private_key = run(["openssl", "genpkey", "-algorithm", "EC", "-pkeyopt",
                               "ec_paramgen_curve:P-256"], "TLS秘密鍵の生成")
            certificate = run([
                "openssl", "req", "-new", "-x509", "-sha256", "-key", "/dev/stdin",
                "-days", "365", "-subj", f"/CN={self.hostname}",
                "-addext", f"subjectAltName=DNS:{self.hostname}",
                "-addext", "basicConstraints=critical,CA:FALSE",
                "-addext", "extendedKeyUsage=serverAuth",
            ], "TLS証明書の生成", data=private_key)
            create(password, secrets.token_hex(32).encode())
            create(key, private_key)
            create(cert, certificate)
        # The only upgrade is the exact stage-1 settings set. Preserve its bytes
        # and never rotate credentials already used by a database.
        existing = self.env_file.exists()
        if existing:
            require(not self.env_file.is_symlink() and self.env_file.is_file()
                    and self.env_file.stat().st_nlink == 1, "環境ファイルの保存状態が不正です。")
            text = self.env_file.read_text(encoding="utf-8")
            if not self.validate_settings(text, allow_legacy=True):
                return
        for name in ("api_password", "migrate_password"):
            if not (folder / name).exists():
                create(folder / name, secrets.token_hex(32).encode())
        self.verify_files()
        content = "".join(f"{key}={value}\n" for key, value in self.settings.items()
                          if not existing or key in APP_FIELDS)
        if existing:
            with self.env_file.open("a", encoding="utf-8") as f:
                f.write(("" if text.endswith("\n") else "\n") + content)
        else:
            create(self.env_file, content.encode())

    def verify_files(self):
        folder = self.directory
        for field, value in self.settings.items():
            if field.endswith("_FILE"):
                path = Path(value)
                require(not path.is_symlink() and path.is_file() and (path.stat().st_mode & 0o077) == 0,
                        f"{field} が未作成、または保存状態が不正です。")
        passwords = {(folder / name).read_bytes()
                     for name in ("mysql_root", "api_password", "migrate_password")}
        require(len(passwords) == 3 and all(re.fullmatch(rb"[0-9a-f]{64}", p) for p in passwords),
                "DB認証ファイルの重複または形式エラーです。")
        cert, key = folder / "server.crt", folder / "server.key"
        run(["openssl", "verify", "-CAfile", cert, "-no-CApath", "-no-CAstore",
             "-check_ss_sig", "-purpose", "sslserver", "-verify_hostname", self.hostname, cert],
            "TLS証明書の署名・有効期間・ホスト名検査")
        public = run(["openssl", "x509", "-in", cert, "-pubkey", "-noout"], "証明書の検査")
        require(public == run(["openssl", "pkey", "-in", key, "-passin", "pass:", "-pubout"],
                              "TLS秘密鍵の検査"), "TLS証明書と秘密鍵が一致しません。")
        return passwords, public

    def validate_settings(self, text, *, allow_legacy=False):
        expected = self.settings
        # Accept only the literal settings produced by init. Never source or eval an env file.
        seen = set()
        for line in text.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            field, sep, value = line.partition("=")
            require(sep and field in expected, f"{self.name} に未対応の設定があります。")
            require(field not in seen, f"{field} が重複しています。")
            require(value == expected[field], f"{field} が対象環境と一致しません。")
            seen.add(field)
        legacy = allow_legacy and seen == expected.keys() - APP_FIELDS
        for field, value in expected.items():
            require(field in seen or legacy, f"{field} が不足しています。init を確認してください。")
            require(os.environ.get(field, value) == value, f"{field} のシェル上書きが不正です。")
        return legacy

    def validate(self):
        require(self.env_file.is_file() and not self.env_file.is_symlink(),
                f"{self.name} の設定がありません。init を実行してください。")
        self.validate_settings(self.env_file.read_text(encoding="utf-8"))
        return self.verify_files()

    def compose(self, *args, label, data=b""):
        suffix = "dev" if self.name == "development" else "test"
        return run([
            "docker", "compose", "--env-file", self.env_file, "-p", self.project,
            "-f", "compose.yaml", "-f", f"compose.{suffix}.yaml", *args,
        ], f"{self.name} の{label}", data=data, env={**os.environ, **self.settings})

    def check_compose(self):
        config = json.loads(self.compose("--profile", "tools", "config", "--format", "json",
                                         label="Compose設定検査"))
        self.check_app(config)
        db = config["services"]["db"]
        network = config["networks"]["database"]
        require(re.fullmatch(r"mysql:9\.7\.4@sha256:[0-9a-f]{64}", db["image"]),
                "MySQLイメージの固定が必要です。")
        require(config["name"] == self.project and not db.get("ports")
                and set(db["networks"]) == {"database"} and network.get("internal")
                and network["name"] == self.project + "_database" and not network.get("external"),
                "ComposeプロジェクトまたはDBネットワークが不正です。")
        expected_env = {
            "MYSQL_DATABASE": self.settings["DB_NAME"],
            "MYSQL_ROOT_HOST": "localhost",
            "MYSQL_ROOT_PASSWORD_FILE": "/run/secrets/mysql_root",
        }
        require(db["environment"] == expected_env
                and config["secrets"]["mysql_root"]["file"] == self.settings["MYSQL_ROOT_SECRET_FILE"]
                and db["secrets"] == [{"source": "mysql_root", "target": "/run/secrets/mysql_root"}],
                "ComposeのDB名または認証ファイルが対象環境と一致しません。")
        mounts = db["volumes"]
        require(len(mounts) == 1 and mounts[0]["target"] == "/var/lib/mysql",
                "DBの保存先が不正です。")
        if self.name == "development":
            volume = config["volumes"]["mysql_data"]
            require(mounts[0]["type"] == "volume" and mounts[0]["source"] == "mysql_data"
                    and volume["name"] == self.project + "_mysql_data" and not volume.get("external"),
                    "開発用ボリュームが不正です。")
        else:
            require(mounts[0]["type"] == "tmpfs", "試験DBには一時保存領域が必要です。")

    def check_app(self, config):
        services = config["services"]
        # Check the network, account and mounted credential against one role per service.
        expected = {
            "api": ({"web", "database"}, "api"),
            "migrate": ({"database"}, "migrate"),
            "account": ({"database"}, "migrate"),
            "frontend": ({"web"}, None),
            "nginx": ({"web"}, None),
        }
        require(set(services) == set(expected) | {"db"} and
                config["networks"]["web"]["name"] == self.project + "_web"
                and not config["networks"]["web"].get("external"), "アプリ構成が不正です。")
        settings = self.settings
        for name, (networks, role) in expected.items():
            app = services[name]
            require(set(app["networks"]) == networks, f"{name} のネットワークが不正です。")
            ports = app.get("ports", [])
            if name == "nginx" and self.name == "development":
                require(len(ports) == 1 and ports[0]["host_ip"] == "127.0.0.1"
                        and str(ports[0]["published"]) == "8443" and ports[0]["target"] == 443,
                        "開発用の公開先が不正です。")
            else:
                require(not ports, f"{name} にポート公開があります。")
            secrets_by_name = {}
            values = {}
            if name == "nginx":
                secrets_by_name = {"server_cert": "TLS_CERT_FILE", "server_key": "TLS_KEY_FILE"}
            if role:
                secrets_by_name = {role + "_password": role.upper() + "_PASSWORD_FILE"}
                values = {k: settings[k] for k in ("APP_ENV", "DB_NAME", "DB_HOST", "DB_PORT")}
                values["DB_USER"] = settings["DB_NAME"] + "_" + role
                values["DB_PASSWORD_FILE"] = "/run/secrets/" + role + "_password"
                if name == "api":
                    values["APP_ORIGIN"] = settings["APP_ORIGIN"]
                    values.update(LOGIN_FAILURE_LIMIT="5", LOGIN_WINDOW_MINUTES="10", LOGIN_BLOCK_MINUTES="5")
                else:
                    require(app.get("profiles") == ["tools"] and app["build"]["target"] == name,
                            f"{name} は管理用プロファイルから個別に起動してください。")
            mounts = {s["source"]: s["target"] for s in app.get("secrets", [])}
            require(mounts == {s: "/run/secrets/" + s for s in secrets_by_name}
                    and all(config["secrets"][s]["file"] == settings[field]
                            for s, field in secrets_by_name.items()), f"{name} の認証ファイルが不正です。")
            require(app.get("environment", {}) == values, f"{name} の設定が不正です。")

    def verify_runtime(self):
        # --no-recreate preserves a running development DB. Verify its actual mounts as well.
        container = self.compose("ps", "-q", "db", label="起動状況の確認").decode().strip()
        require(re.fullmatch(r"[0-9a-f]{12,64}", container),
                f"{self.name} のDBが起動していません。開発用は up を実行してください。")
        fields = [
            '{{index .Config.Labels "com.docker.compose.project"}}',
            '{{index .Config.Labels "com.docker.compose.project.working_dir"}}',
            '{{.Config.Image}}',
            '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}}{{end}}',
            '{{range .NetworkSettings.Ports}}{{if .}}published{{end}}{{end}}',
            '{{range .Mounts}}{{if eq .Destination "/var/lib/mysql"}}{{.Type}}:{{.Name}}{{end}}{{end}}',
        ]
        actual = run(["docker", "inspect", "--format", "|".join(fields), container],
                     "DBの実行環境の確認").decode().strip().split("|")
        image = self.compose("config", "--images", "db", label="DBイメージの確認").decode().strip()
        mount = "volume:mhw-dev_mysql_data" if self.name == "development" else "tmpfs:"
        require(actual[:3] == [self.project, str(ROOT), image],
                f"{self.name} のDBの作業ディレクトリまたはイメージが設定と一致しません。")
        require(actual[3:] == [self.project + "_database", "", mount],
                f"{self.name} のDBのネットワーク、ポートまたは保存領域が不正です。")

    def sql(self, statement):
        return self.compose("exec", "-T", "db", "bash", "/opt/mhw/mysql_client.sh",
                            "--default-character-set=utf8mb4",
                            data=statement.encode(), label="DB接続・SQL確認").decode().strip()

    def identify(self):
        self.verify_runtime()
        row = self.sql("SELECT DATABASE(), @@version, @@character_set_database, "
                       "@@collation_database, @@time_zone, @@server_uuid;").split("\t")
        require(len(row) == 6 and row[0] == self.settings["DB_NAME"]
                and re.match(r"9\.7\.4\b", row[1]) and row[2:5] == ["utf8mb4", "utf8mb4_0900_bin", "+00:00"]
                and row[5], f"{self.name} のMySQL設定が不正です。")
        return row[5]

    def start(self):
        self.compose("up", "-d", "--no-recreate", "--wait", "--wait-timeout", "150", "db",
                     label="MySQL起動・正常性確認")
        return self.identify()


def check(dev, test):
    require(dev.project == "mhw-dev" and re.fullmatch(r"mhw-test-[0-9a-f]{12}", test.project),
            "Composeプロジェクトの指定が不正です。")
    for field in ("COMPOSE_PROJECT_NAME", "COMPOSE_FILE", "COMPOSE_ENV_FILES", "COMPOSE_REMOVE_ORPHANS",
                  "DOCKER_HOST", "MYSQL_ROOT_PASSWORD", "MYSQL_ROOT_PASSWORD_FILE",
                  "MYSQL_DATABASE", "DB_USER", "DB_PASSWORD_FILE", "DATABASE_URL", "COMPOSE_PROFILES"):
        require(field not in os.environ, f"{field} はシェルから指定できません。")
    dev_password, dev_public = dev.validate()
    test_password, test_public = test.validate()
    require(set(dev_password).isdisjoint(test_password) and dev_public != test_public,
            "環境間で認証情報が共有されています。")
    endpoint = run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                   "Docker接続先の確認")
    require(endpoint.startswith(b"unix://"), "ローカルのDockerを指定してください。")
    dev.check_compose()
    test.check_compose()


def smoke(dev, test):
    dev_id = dev.identify()
    print(f"試験専用プロジェクト {test.project}", flush=True)
    test_id = test.start()
    require(dev_id != test_id, "開発DBと試験DBが同じサーバーです。")
    # Only the isolated test server receives writes. Read back over a fresh connection.
    marker = "smoke_" + secrets.token_hex(8)
    test.sql(f"CREATE TABLE {marker} (n INT); INSERT INTO {marker} VALUES (1);")
    require(test.sql(f"SELECT n FROM {marker};") == "1", "試験DBの書き込み確認に失敗しました。")
    count = dev.sql("SELECT COUNT(*) FROM information_schema.tables "
                    f"WHERE table_name = '{marker}';")
    require(count == "0" and dev.identify() == dev_id, "DBの分離を確認できません。")
    print("試験DBへの書き込み・再取得と開発DBからの分離を確認しました。")
    print("開発用・試験用ともに稼働中です。試験環境は自動削除しません。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "check", "up", "smoke"],
                        help="init 初回準備、check 設定検査、up 開発DB起動、smoke 試験DB起動と分離検証")
    action = parser.parse_args().action
    dev = Environment("development", "mhw-dev")
    test = Environment("test", "mhw-test-" + secrets.token_hex(6))
    try:
        if action == "init":
            dev.init()
            test.init()
        check(dev, test)
        print("開発・試験の設定、証明書、Compose構成を確認しました。", flush=True)
        if action == "up":
            dev.start()
            print("開発用MySQL 9.7.4が起動し、SQLを実行できました。")
        elif action == "smoke":
            smoke(dev, test)
    except SetupError as error:
        parser.error(str(error))
    except (OSError, ValueError, KeyError, TypeError):
        parser.error("ファイル、Docker、OpenSSLの利用可否と設定形式を確認してください。")


if __name__ == "__main__":
    main()
