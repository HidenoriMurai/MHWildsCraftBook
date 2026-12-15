"""開発環境で本人用アカウントを作成するか、全端末をログアウトする。"""

import argparse
from getpass import GetPassWarning, getpass
import json
import sys
import warnings

from app_db import environments, version
from local_env import SetupError, require


def manage(env, action, login_id, password=""):
    require(action in ("create", "revoke-all") and 1 <= len(login_id) <= 64,
            "操作とログインIDを確認してください。")
    require(bool(password) == (action == "create"), "パスワードの有無を確認してください。")
    payload = json.dumps({"loginId": login_id, "password": password}).encode()
    require(len(payload) <= 1024 * 1024, "認証情報が送信可能なサイズを超えています。")
    return env.compose("run", "--rm", "--no-deps", "-T", "account", action, data=payload,
                       label="アカウント管理（対象環境、登録状態、入力内容を確認）")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "revoke-all"])
    action = parser.parse_args().action
    try:
        require(sys.stdin.isatty(), "対話端末から実行してください。")
        dev, _ = environments()
        dev.identify()
        require(version(dev) == "2\t0", "開発DBの適用版を確認してください。")
        dev.compose("build", "account", label="管理コマンドのビルド")
        # Refuse getpass fallback to echoed input.
        warnings.simplefilter("error", GetPassWarning)
        login_id = getpass("開発用のログインID（非表示）: ")
        if action == "create":
            password = getpass("パスワード（非表示）: ")
            require(password and password == getpass("パスワードの再入力: "), "入力を確認してください。")
            manage(dev, action, login_id, password)
            print("開発用の本人アカウントを作成しました。")
        else:
            require(input("開発用の全端末をログアウトします。続行するには revoke-all を入力: ") == action,
                    "中止しました。")
            count = int(manage(dev, action, login_id))
            require(dev.sql("SELECT COUNT(*) FROM sessions") == "0", "失効後の状態を確認してください。")
            print(f"開発用セッションを{count}件失効させました。残り0件です。")
    except SetupError as error:
        parser.error(str(error))
    except (GetPassWarning, EOFError, OSError, ValueError):
        parser.error("入力端末と開発環境を確認してください。")


if __name__ == "__main__":
    main()
