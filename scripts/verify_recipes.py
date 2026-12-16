"""第5・6段階の試験。新しい試験プロジェクトを1つだけ使い、開発DBには接続しない。"""

import argparse
import json
from pathlib import Path
import secrets
from urllib.parse import urlencode

from account import manage
from app_db import CATEGORIES, environments, expected_data, initialize, start_app, verify_initial
from local_env import ROOT, SetupError, require, run
from verify_auth import CLIENT, check_privileges, dev_db_state
from verify_db import restart_test_api


class TestClient:
    def __init__(self, env):
        require(env.name == "test", "試験環境が必要です。")
        self.env = env
        self.ca = Path(env.settings["TLS_CERT_FILE"]).read_text("ascii")
        self.cookie = ""

    def call(self, method, path, status=200, body=None):
        headers = {}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if method != "GET":
            headers.update({"Origin": self.env.settings["APP_ORIGIN"], "X-Requested-With": "MHWildsCraftBook"})
        if body is not None:
            headers["Content-Type"] = "application/json"
        packet = dict(ca=self.ca, method=method, path="/api/v1/" + path, headers=headers,
                      body="" if body is None else json.dumps(body))
        result = json.loads(self.env.compose("exec", "-T", "frontend", "node", "-e", CLIENT,
                                             label="試験用HTTPS", data=json.dumps(packet).encode()))
        allowed = status if isinstance(status, tuple) else (status,)
        require(result["status"] in allowed, f"{method} {path.split('?')[0]} が期待した {status} と異なります。")
        require(result["headers"].get("cache-control") == "no-store", "APIのキャッシュ設定が不正です。")
        if path == "session" and status == 201:
            self.cookie = result["headers"]["set-cookie"][0].split(";", 1)[0]
        if status == 204:
            require(not result["data"], "削除応答に本文があります。")
            return
        parsed = json.loads(result["data"])
        return (result["status"], parsed) if isinstance(status, tuple) else parsed

    def get(self, path):
        return self.call("GET", path)


def choice(item):
    return {key: item[key] for key in ("itemId", "itemVersion")}


def versions(detail):
    return dict(recipeVersion=detail["recipeVersion"], productVersion=detail["product"]["itemVersion"])


def deletion(detail):
    query = "&".join(f"{key}={value}" for key, value in versions(detail).items())
    return f"recipes/{detail['recipeId']}?{query}"


def check_catalog(test, client):
    get, call = client.get, client.call
    catalog = get("materials")
    materials = {m["name"]: m for m in catalog["items"]}
    require(catalog["totalCount"] == len(materials) == 17 and "回復薬グレート" not in materials,
            "素材の件数または完成品との区別が不正です。")
    require(get("materials?" + urlencode({"q": "回復"}))["items"] == [materials["回復薬"]],
            "素材の部分一致が不正です。")
    herb_id = materials["薬草"]["itemId"]
    potion = f"materials/{materials['回復薬']['itemId']}"
    honey = f"materials/{materials['ハチミツ']['itemId']}"

    def ids(**filters):
        return [row["recipeId"] for row in get("recipes?" + urlencode(filters))["items"]]

    require([len(ids(categoryId=i)) for i in range(1, 6)] == [4, 2, 2, 2, 2], "カテゴリの内訳が不正です。")
    require(ids(q=" 回復薬 ") == [1, 2] and ids(q="回復薬", materialId=herb_id, categoryId=1) == [1]
            and ids(q="回復薬") == [1, 2] and not ids(q="%"), "直接素材または部分一致の検索が不正です。")
    require(test.sql("SELECT COUNT(DISTINCT created_at) FROM recipes") == "1" and
            ids(sort="newest") == list(range(12, 0, -1)), "同時刻の新着順が不正です。")
    path = "recipes/1/favorite"
    before = get("recipes/1")
    version = before["recipeVersion"]
    result = call("PUT", path, 200, dict(recipeVersion=version, favorite=True))
    require(result == dict(recipeId=1, recipeVersion=version + 1, favorite=True)
            and get("recipes/1")["favorite"] and get("recipes?q=0")["favoriteCount"] == 1
            and ids(q="回復薬", materialId=herb_id, categoryId=1, favoritesOnly="true", sort="newest") == [1],
            "星またはマイリストと検索条件の組み合わせが不正です。")
    call("PATCH", "recipes/1", 409, dict(versions(before), memo="旧版"))
    require(call("PUT", path, 200, dict(recipeVersion=version + 1, favorite=True)) == result, "同値で版が変わりました。")
    call("PUT", path, 409, dict(recipeVersion=version, favorite=False))
    call("PUT", path, 200, dict(recipeVersion=version + 1, favorite=False))
    require(not ids(favoritesOnly="true") and ids(q="回復薬") == [1, 2] and not get("recipes/1")["favorite"],
            "星を外した後の一覧が不正です。")

    original = get(potion)
    version = original["itemVersion"]
    require(original["usedByCount"] == 1 and [r["recipeId"] for r in original["recipes"]] == [1]
            and original["recipes"][0]["ingredients"] == [dict(itemId=herb_id, name="薬草", quantity=1)],
            "作り方と使用先が一致しません。")
    require(call("DELETE", f"{potion}?itemVersion={version}", 409)["code"] == "MATERIAL_IN_USE",
            "使用中の素材の削除を拒否しませんでした。")
    require(call("PATCH", potion, 409, dict(itemVersion=version, name="ハチミツ"))["code"] == "NAME_CONFLICT",
            "同名の別素材への変更を拒否しませんでした。")
    renamed = call("PATCH", potion, 200, dict(itemVersion=version, name=" 回復薬・試験 "))
    require(renamed["itemVersion"] == version + 1 and get("recipes/1")["product"]["name"] == "回復薬・試験"
            and "回復薬・試験" in [i["name"] for i in get("recipes/2")["ingredients"]], "兼用名が共有されません。")
    call("PATCH", potion, 200, dict(itemVersion=version + 1, name="回復薬"))

    original = get(honey)
    saved = original["sources"]
    version = original["itemVersion"]
    require(len(saved) == 2 and materials["ハチミツ"]["firstSource"] == saved[0] and original["usedByCount"] == 2,
            "ハチミツの件数または先頭の入手先が不正です。")
    sources = honey + "/sources"
    call("POST", sources, 422, dict(itemVersion=version, note="　"))
    added = call("POST", sources, 201, dict(itemVersion=version, note="購入"))
    row = f"{sources}/{added['source']['sourceId']}"
    require(added["itemVersion"] == version + 1, "追加で親の版が変わりません。")
    call("DELETE", f"{potion}/sources/{added['source']['sourceId']}?itemVersion=1", 404)
    call("PATCH", honey, 409, dict(itemVersion=version, name="競合"))
    replaced = call("PUT", row, 200, dict(itemVersion=version + 1, areaNo=0))
    require(replaced["source"] == dict(sourceId=added["source"]["sourceId"], fieldName=None, areaNo=0, note=None)
            and replaced["itemVersion"] == version + 2, "入手先の置換またはエリア0が不正です。")
    require(call("PUT", row, 200, dict(itemVersion=version + 2, areaNo=0)) == replaced, "同値で版が変わりました。")
    call("DELETE", f"{row}?itemVersion={version + 2}", 204)
    require(get(honey) == dict(original, itemVersion=version + 3), "他の入手先が変化しました。")
    before = [get("recipes/2"), get("recipes/5")]
    updated = call("PUT", f"{sources}/{saved[0]['sourceId']}", 200, dict(itemVersion=version + 3, note="変更した入手先"))
    for recipe in before:
        part = next(i for i in recipe["ingredients"] if i["name"] == "ハチミツ")
        part.update(itemVersion=updated["itemVersion"], sources=[updated["source"], saved[1]])
        require(get(f"recipes/{recipe['recipeId']}") == recipe, "使用先の入手先・必要個数・版が不正です。")
    print("カテゴリ、AND検索、新着順、星、17素材、兼用名、入手先の個別更新と共有、版を確認しました。")


def check_api(test, credentials):
    client = TestClient(test)
    get, call = client.get, client.call
    for method, path in (("GET", "categories"), ("GET", "items"), ("GET", "recipes"), ("GET", "recipes/1"),
                         ("POST", "recipes"), ("PATCH", "recipes/1"), ("DELETE", "recipes/1"),
                         ("PUT", "recipes/1/favorite"), ("GET", "materials"), ("GET", "materials/1"),
                         ("PATCH", "materials/1"), ("DELETE", "materials/1"), ("POST", "materials/1/sources"),
                         ("PUT", "materials/1/sources/1"), ("DELETE", "materials/1/sources/1")):
        require(call(method, path, 401)["code"] == "SESSION_REQUIRED", "未認証の操作が拒否されません。")
    call("POST", "session", 201, credentials)
    require([c["name"] for c in get("categories")["items"]] == CATEGORIES, "固定カテゴリが一致しません。")
    initial = get("recipes")
    expected, _, _ = expected_data()
    require(initial["totalCount"] == 12 and initial["favoriteCount"] == 0 and
            [(r["recipeId"], r["name"], r["favorite"]) for r in initial["items"]] ==
            [(r[0], r[1], False) for r in expected], "一覧の順序・名前・星が不正です。")
    check_catalog(test, client)
    great = get("recipes/2")
    recipe = get("recipes/1")
    parts = {i["name"]: i for i in great["ingredients"]}
    require(great["product"]["name"] == "回復薬グレート" and
            {k: v["quantity"] for k, v in parts.items()} == {"回復薬": 1, "ハチミツ": 1} and
            len(parts["ハチミツ"]["sources"]) == 2, "002の配合または入手先が不正です。")
    herb = next(i for i in get("items")["items"] if i["name"] == "薬草")

    def alternate(quantity):
        return dict(product=choice(get("recipes/1")["product"]), outputQuantity=1,
                    ingredients=[dict(choice(herb), quantity=quantity)])

    for number, product in [(1, recipe), (2, great)]:
        duplicate = dict(product=choice(product["product"]), outputQuantity=5, memo="別のメモ",
                         ingredients=[dict(choice(i), quantity=i["quantity"]) for i in reversed(product["ingredients"])])
        result = call("POST", "recipes", 409, duplicate)
        require(result.get("duplicateRecipeId") == number, "既存配合の案内が不正です。")
    created = call("POST", "recipes", 201, alternate(2))
    require(created["recipeId"] == 13, "別配合が013になりません。")
    old = get("recipes/13")
    methods = get(f"materials/{old['product']['itemId']}")["recipes"]
    require([(r["recipeId"], r["ingredients"][0]["quantity"]) for r in methods] == [(1, 1), (13, 2)],
            "複数の作り方の番号と個数が不正です。")
    call("PUT", "recipes/13/favorite", 200, dict(recipeVersion=old["recipeVersion"], favorite=True))
    old = get("recipes/13")
    require(old["favorite"] and not get("recipes/1")["favorite"], "別配合の星が共有されました。")
    change = dict(versions(old), productChanges={"description": "共有の説明", "categoryId": 2},
                  outputQuantity=3, memo="個別メモ")
    require(call("PATCH", "recipes/13", 200, change)["recipeId"] == 13, "編集で番号が変わりました。")
    require(call("PATCH", "recipes/13", 409, change)["code"] == "VERSION_CONFLICT", "古い版での更新です。")
    call("DELETE", deletion(old), 409)
    one, edited = get("recipes/1"), get("recipes/13")
    require(one["product"] == edited["product"] and one["product"]["description"] == "共有の説明" and
            one["product"]["categoryId"] == 2 and edited["outputQuantity"] == 3 and edited["memo"] == "個別メモ" and
            one["memo"] == recipe["memo"] and one["outputQuantity"] == recipe["outputQuantity"],
            "共有項目または個別項目の範囲が不正です。")
    call("DELETE", deletion(edited), 204)
    call("GET", "recipes/13", 404)
    require(call("POST", "recipes", 201, alternate(2))["recipeId"] == 14, "削除した番号が再利用されました。")

    # The first ingredient has already been inserted when the second conflicts.
    invalid = dict(product={"name": "取消対象", "categoryId": 1}, outputQuantity=1,
                   ingredients=[{"name": "仮の素材", "quantity": 1}, {"name": "薬草", "quantity": 1}])
    require(call("POST", "recipes", 409, invalid)["code"] == "NAME_CONFLICT", "名前の競合を検出できません。")
    require(not {"取消対象", "仮の素材"}.intersection(i["name"] for i in get("items")["items"]),
            "途中失敗した完成品または素材が残りました。")
    change = dict(versions(get("recipes/14")), replaceProduct={"name": "試験完成品", "categoryId": 2},
                  ingredients=[{"name": "追加素材", "quantity": 2}])
    call("PATCH", "recipes/14", 200, change)
    moved = get("recipes/14")
    require(moved["product"]["name"] == "試験完成品" and moved["ingredients"][0]["name"] == "追加素材"
            and get("recipes/1")["product"]["recipeCount"] == 1, "付け替えまたは一括保存が不正です。")
    call("PATCH", "recipes/1", 200, dict(versions(get("recipes/1")), productChanges={"name": "回復薬・改"}))
    require("回復薬・改" in [i["name"] for i in get("recipes/2")["ingredients"]], "素材名の共有が不正です。")
    call("DELETE", deletion(get("recipes/1")), 204)
    require(get("recipes/2")["ingredients"] and test.sql("SELECT COUNT(*) FROM material_sources") == "18",
            "兼用素材または入手先が失われました。")
    call("DELETE", deletion(get("recipes/2")), 204)
    require(test.sql("SELECT COUNT(*) FROM material_sources") == "18", "ハチミツの入手先が失われました。")
    require(test.sql("SELECT id FROM recipes WHERE id IN (1,2,13,14)") == "14" and
            test.sql("SELECT name FROM items JOIN recipes ON product_id=items.id WHERE recipes.id=14") == "試験完成品",
            "独立したDB接続から保存結果を確認できません。")
    restart_test_api(test)
    require(get("recipes/14") == moved, "試験APIの再起動後に編集結果が異なります。")
    call("GET", "recipes/13", 404)
    check_unused_material(test, client, moved)
    print("初期一覧・明細、重複、013〜014、版、付け替え、同時保存・取消、削除後の保持を確認しました。")


def check_unused_material(test, client, recipe):
    get, call = client.get, client.call
    product = recipe["product"]
    path = f"materials/{product['itemId']}"
    call("GET", path, 404)
    created = call("POST", "recipes", 201, dict(product={"name": "使用先", "categoryId": 1}, outputQuantity=1,
                                              ingredients=[dict(choice(product), quantity=1)]))
    source = call("POST", path + "/sources", 201, dict(itemVersion=get(path)["itemVersion"], note="試験"))
    call("DELETE", deletion(get(f"recipes/{created['recipeId']}")), 204)
    material = get(path)
    require(material["usedByCount"] == 0 and material["sources"] == [source["source"]], "未使用の素材が残りません。")
    call("DELETE", f"{path}?itemVersion={material['itemVersion']}", 204)
    call("GET", path, 404)
    current = get("recipes/14")
    require(current["ingredients"] == recipe["ingredients"] and current["product"]["name"] == product["name"]
            and not current["product"]["isMaterial"] and current["product"]["recipeCount"] == 1
            and test.sql("SELECT COUNT(*) FROM material_sources") == "18", "素材登録の削除範囲が不正です。")


def browser_case(test, credentials, script, *, image="mhw-recipe-browser:local", **options):
    require(test.name == "test" and test.hostname == "nginx", "試験用のブラウザ確認です。")
    require(script in ("recipes_browser", "sharing", "performance"), "試験スクリプトが不正です。")
    packet = dict(credentials=credentials, origin=test.settings["APP_ORIGIN"],
                  ca=Path(test.settings["TLS_CERT_FILE"]).read_text("ascii"), **options)
    mounts = []
    for name in ("browser", script):
        source = ROOT / "scripts" / (name + ".cjs")
        mounts.extend(["--mount", f"type=bind,src={source},dst=/home/pwuser/cases/{name}.cjs,readonly"])
    output = run(["docker", "run", "--rm", "-i", "--pull=never", "--network", test.project + "_web",
                  "--shm-size=256m", *mounts, image, "node", "cases/" + script + ".cjs"],
                 "隔離ブラウザでのレシピ操作", data=json.dumps(packet).encode())
    result = json.loads(output)
    failure = "タイムアウト" if result.get("timeout") else "失敗"
    require(result.get("passed") is True, f"ブラウザ試験で{failure}。{script}.cjs {int(result.get('line', 0))} 行")
    version = result["version"]
    require(all(part.isdecimal() for part in version.split(".")), "ブラウザ版を確認できません。")
    return version, result.get("data")


def check_browser(test, credentials):
    version, _ = browser_case(test, credentials, "recipes_browser")
    print(f"Chromium {version} でレシピ、検索と星、素材と入手先の管理、詳細の往復、5幅、競合と401後の復帰を確認しました。")


def check_memory(test):
    config = json.loads(test.compose("config", "--format", "json", label="試験DBイメージの確認"))
    image = config["services"]["db"]["image"]
    output = run(["docker", "run", "--rm", "--pull=never", "--read-only", "--network=none",
                  "--entrypoint=cat", image, "/proc/meminfo"], "Dockerの空きメモリ確認")
    available = next((int(line.split()[1]) for line in output.splitlines() if line.startswith(b"MemAvailable:")), 0)
    print("Docker利用可能メモリ", available // 1024, "MiB", flush=True)
    require(available >= 2 * 1024 * 1024, "Dockerの空きメモリが2 GiB未満のため、試験を開始しません。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="HTTP試験の代わりに試験専用ブラウザを使う")
    args = parser.parse_args()
    dev, test = environments()
    require(test.name == "test" and not test.compose("ps", "-a", "-q", label="試験環境の確認").strip(),
            "新規の試験環境が必要です。")
    original = dev_db_state(dev)
    print("レシピ試験専用プロジェクト", test.project, flush=True)
    try:
        if args.browser:
            run(["docker", "image", "inspect", "--format", "{{.Id}}", "mhw-recipe-browser:local"],
                "試験専用Playwrightイメージの確認")
        check_memory(test)
        server = test.start()
        initialize(test)
        verify_initial(test)
        check_privileges(test)
        start_app(test)
        test.compose("build", "account", label="試験用管理イメージのビルド")
        test.compose("up", "-d", "--wait", "--no-recreate", "--no-deps", "nginx", label="試験用HTTPS起動")
        credentials = dict(loginId=secrets.token_hex(12), password=secrets.token_urlsafe(24))
        manage(test, "create", credentials["loginId"], credentials["password"])
        if args.browser:
            check_browser(test, credentials)
        else:
            check_api(test, credentials)
        require(test.identify() == server, "試験DBが入れ替わりました。")
    finally:
        require(dev_db_state(dev) == original, "開発DBの稼働状態に変化があります。")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration):
        raise SystemExit("試験設定または応答の形式を確認してください。") from None
