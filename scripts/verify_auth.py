"""Exercise stage 4 over HTTPS in a fresh, unexposed test project."""

import json
from pathlib import Path
import secrets

from account import manage
from app_db import environments, initialize, query, start_app, verify_initial
from local_env import SetupError, require, run


# Use Node already present on the isolated web network. No host port, browser,
# new dependency, disabled TLS checks or credentials in command arguments.
CLIENT = """
const https = require('node:https')
const { ca, method, path, headers, body } = JSON.parse(require('node:fs').readFileSync(0, 'utf8'))
const req = https.request({ hostname: 'nginx', ca, method, path, headers }, res => {
  let data = ''
  res.setEncoding('utf8')
  res.on('data', chunk => data += chunk)
  res.on('end', () => process.stdout.write(JSON.stringify({ status: res.statusCode, headers: res.headers, data })))
})
req.setTimeout(10000, () => req.destroy())
req.on('error', () => { process.exitCode = 1 })
req.end(body)
"""


def check_privileges(db):
    api = query(db, """JSON_ARRAY(TABLE_SCHEMA, TABLE_NAME, PRIVILEGE_TYPE) FROM information_schema.TABLE_PRIVILEGES
                       WHERE GRANTEE=CONCAT(QUOTE('mhw_test_api'),'@',QUOTE('%'))""")
    expected = [
        ["mhw_test", "categories", "SELECT"],
        ["mhw_test", "users", "SELECT"],
        *[["mhw_test", table, right] for table in ("items", "products", "recipes")
          for right in ("SELECT", "INSERT", "UPDATE", "DELETE")],
        *[["mhw_test", "recipe_ingredients", right] for right in ("SELECT", "INSERT", "DELETE")],
        ["mhw_test", "materials", "SELECT"], ["mhw_test", "materials", "INSERT"],
        ["mhw_test", "material_sources", "SELECT"],
        *[["mhw_test", "sessions", privilege] for privilege in ("SELECT", "INSERT", "DELETE")],
    ]
    require(sorted(api) == sorted(expected), "APIのテーブル権限が不正です。")
    roles = db.sql("""SELECT User FROM mysql.db WHERE User IN ('mhw_test_api','mhw_test_migrate')
                      AND Select_priv='Y' AND Insert_priv='Y' AND Create_priv='Y' AND References_priv='Y'
                      AND Delete_priv='Y' AND Grant_priv='N' AND Drop_priv='N'""")
    require(roles == "mhw_test_migrate" and db.sql("""SELECT COUNT(*) FROM mysql.db
            WHERE User='mhw_test_api'""") == "0", "DBごとの権限が不正です。")


def check_auth(env):
    require(env.name == "test", "試験専用の操作です。")
    env.identify()
    require(env.sql("SELECT COUNT(*) FROM users") == "0", "新規の試験DBが必要です。")
    env.compose("build", "account", label="管理用イメージのビルド")
    env.compose("up", "-d", "--wait", "--no-recreate", "--no-deps", "nginx", label="試験用HTTPS起動")
    cert = Path(env.settings["TLS_CERT_FILE"]).read_text("ascii")
    owner, password = secrets.token_hex(12), secrets.token_urlsafe(24)

    def request(method, status, cookie="", *, page=False):
        headers = {}
        if method != "GET":
            headers.update({"Origin": env.settings["APP_ORIGIN"], "X-Requested-With": "MHWildsCraftBook"})
        if cookie:
            headers["Cookie"] = cookie
        body = ""
        if method == "POST":
            headers["Content-Type"] = "application/json"
            body = json.dumps({"loginId": owner, "password": password})
        packet = dict(ca=cert, method=method, path="/" if page else "/api/v1/session", headers=headers, body=body)
        response = json.loads(env.compose("exec", "-T", "frontend", "node", "-e", CLIENT,
                                          label="HTTPS疎通確認", data=json.dumps(packet).encode()))
        data, fields = response["data"], response["headers"]
        require(response["status"] == status, f"{method} の応答が期待値 {status} と異なります。")
        if page:
            require("text/html" in fields["content-type"] and 'id="app"' in data, "画面の応答が不正です。")
            return
        require(fields.get("cache-control") == "no-store" and fields.get("x-request-id"),
                "APIの共通ヘッダーが不足しています。")
        require(owner not in data and password not in data and "__Host-session" not in data,
                "応答本文に認証情報があります。")
        if status == 204:
            require(not data and "Max-Age=0" in fields["set-cookie"][0], "ログアウト応答が不正です。")
            return
        result = json.loads(data)
        if status == 401:
            require(result.get("code") == "SESSION_REQUIRED", "ログイン状態の判定が不正です。")
            return
        require(set(result) == {"expiresAt"} and result["expiresAt"].endswith("Z"), "期限の形式が不正です。")
        if status == 201:
            value, *options = fields["set-cookie"][0].split("; ")
            require(value.startswith("__Host-session=") and
                    set(options) == {"Secure", "HttpOnly", "Path=/", "Max-Age=2592000", "SameSite=Strict"},
                    "Cookieの設定が不正です。")
            return value, result
        require("set-cookie" not in fields, "状態確認でCookieが更新されました。")
        return result

    request("GET", 200, page=True)
    request("GET", 401)
    manage(env, "create", owner, password)
    try:
        manage(env, "create", secrets.token_hex(12), secrets.token_urlsafe(24))
    except SetupError:
        pass
    else:
        raise SetupError("本人用アカウントが重複しました。")
    require(env.sql("SELECT COUNT(*), SUM(password_hash LIKE '$argon2id$%') FROM users") == "1\t1",
            "本人用アカウントの件数または保存形式が不正です。")
    first, expiry = request("POST", 201)
    require(request("GET", 200, first) == expiry, "期限が変更されました。")
    second, other = request("POST", 201)
    renewed, _ = request("POST", 201, first)
    require(env.sql("SELECT COUNT(*) FROM sessions WHERE expires_at = created_at + INTERVAL 30 DAY") == "2",
            "セッションの固定期限が不正です。")
    request("GET", 401, first)
    request("DELETE", 204, renewed)
    request("GET", 401, renewed)
    require(request("GET", 200, second) == other, "別端末の状態が変わりました。")
    last, _ = request("POST", 201)
    require(int(manage(env, "revoke-all", owner)) == 2 and env.sql("SELECT COUNT(*) FROM sessions") == "0",
            "全端末の失効件数が不正です。")
    request("GET", 401, last)
    request("GET", 401, second)
    require(env.sql("SELECT (SELECT COUNT(*) FROM users), (SELECT COUNT(*) FROM recipes)") == "1\t12",
            "本人用アカウントまたは図鑑が変わりました。")
    logs = env.compose("logs", "--no-color", "api", "nginx", label="ログ項目の確認")
    require(all(value.encode() not in logs for value in (owner, password, first, second, renewed, last)),
            "ログに認証情報があります。")
    print("HTTPSで画面とAPI、本人確認、固定期限、再ログイン、個別・一括失効、図鑑保持、ログ項目を確認しました。")


def dev_db_state(dev):
    # Container metadata only. Do not connect to the development database.
    container = dev.compose("ps", "-q", "db", label="開発DBの稼働確認").decode().strip()
    if not container:
        return None
    started = run(["docker", "inspect", "--format", "{{.State.StartedAt}}", container], "開発DBの起動時刻確認")
    return container, started


def main():
    dev, test = environments()
    require(test.name == "test" and not test.compose("ps", "-a", "-q", label="試験環境の確認").strip(),
            "新しい試験環境が必要です。")
    original = dev_db_state(dev)
    print("認証試験専用プロジェクト", test.project, flush=True)
    try:
        server = test.start()
        initialize(test)
        verify_initial(test)
        check_privileges(test)
        start_app(test)
        check_auth(test)
        require(test.identify() == server, "試験DBが入れ替わりました。")
    finally:
        if original:
            require(dev_db_state(dev) == original, "開発DBの停止または再起動を検出しました。Dockerの状態を確認してください。")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        raise SystemExit("試験設定またはAPI応答の形式を確認してください。") from None
