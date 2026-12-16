"""第7段階の実DB・画面試験。--performance は Mac のローカル測定専用。"""

import argparse
from contextlib import contextmanager
import re
import secrets
import sys

from account import manage
from app_db import environments, initialize, start_app, verify_initial
from local_env import SetupError, require, run
from verify_auth import check_privileges, dev_db_state
from verify_recipes import check_api, check_browser, check_memory


def local_images(project):
    # Compose tags the four locally built services with the project name.
    tags = run(["docker", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}"],
               "試験用イメージの照合").decode().splitlines()
    expected = {f"{project}-{service}:latest" for service in ("api", "migrate", "frontend", "account", "performance")}
    return sorted(expected.intersection(tags))


def network_exists(project):
    names = run(["docker", "network", "ls", "--format", "{{.Name}}"], "試験用ネットワークの照合")
    return bool({project + "_web", project + "_database"}.intersection(names.decode().splitlines()))


@contextmanager
def isolated(label, *, performance=False):
    dev, test = environments()
    project = test.project
    require(test.name == "test" and re.fullmatch(r"mhw-test-[0-9a-f]{12}", project)
            and not test.compose("ps", "-aq", label="試験環境の確認").strip()
            and not network_exists(project) and not local_images(project), "新規の試験環境が必要です。")
    original = dev_db_state(dev)
    check_memory(test)
    print(label, project, flush=True)
    try:
        if performance:
            run(["docker", "build", "--target", "performance", "-t", project + "-performance", "e2e"],
                "性能試験用イメージのビルド")
        server = test.start()
        initialize(test)
        verify_initial(test)
        check_privileges(test)
        start_app(test)
        test.compose("build", "account", label="試験用管理イメージのビルド")
        test.compose("up", "-d", "--wait", "--no-recreate", "--no-deps", "nginx", label="試験用HTTPS起動")
        credentials = dict(loginId=secrets.token_hex(12), password=secrets.token_urlsafe(24))
        manage(test, "create", credentials["loginId"], credentials["password"])
        yield test, credentials
        require(test.identify() == server, "試験DBが入れ替わりました。")
    finally:
        try:
            # Only this run's unique, initially empty project. Never prune shared resources.
            test.compose("--profile", "tools", "down", label="試験環境の片付け")
            tags = local_images(project)
            if tags:
                run(["docker", "image", "rm", *tags], "今回の試験専用イメージの片付け")
            require(not test.compose("ps", "-aq", label="片付け後の確認").strip()
                    and not network_exists(project) and not local_images(project), "試験環境が残っています。")
            print(project, "の片付け完了", flush=True)
        finally:
            require(dev_db_state(dev) == original, "開発DBの稼働状態に変化があります。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--performance", action="store_true", help="独立した500件の試験環境でPT-01〜10を測定")
    args = parser.parse_args()
    if args.performance:
        require(sys.platform == "darwin", "性能測定はMacで実行してください。")
        from stage7_performance import measure
        with isolated("性能測定", performance=True) as pair:
            measure(*pair)
        return

    from stage7_sharing import check_concurrency, check_sharing
    run(["docker", "image", "inspect", "--format", "{{.Id}}", "mhw-recipe-browser:local"],
        "試験用Playwrightイメージの確認")
    for label, check in (("既存HTTP・DB", check_api), ("既存ブラウザ", check_browser),
                         ("同時保存・失効", check_concurrency), ("端末間の共有・復帰", check_sharing)):
        with isolated(label) as pair:
            check(*pair)
    print("第7段階のローカル結合試験に合格。実機・公開環境は別途確認します。")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration):
        raise SystemExit("試験設定または応答の形式を確認してください。") from None
