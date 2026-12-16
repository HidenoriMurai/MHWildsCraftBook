"""F-21。異なるブラウザと接続を使い、確定後のデータを別接続から検証する。"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from account import manage
from app_db import expected_data
from local_env import require
from verify_db import restart_test_api
from verify_recipes import TestClient, browser_case, choice, deletion, versions


def protected_operations(client, recipe, honey):
    # Use valid operations even when access is denied. Capture IDs from the fixture.
    path = f"materials/{honey['itemId']}"
    source = path + f"/sources/{honey['sources'][0]['sourceId']}"
    v = honey["itemVersion"]
    line = dict(choice(recipe["ingredients"][0]), quantity=2)
    body = dict(product=choice(recipe["product"]), outputQuantity=1, ingredients=[line])
    operations = [
        ("GET", "session", None), ("DELETE", "session", None),
        ("GET", "categories", None), ("GET", "items", None), ("GET", "recipes", None),
        ("POST", "recipes", body), ("GET", "recipes/1", None),
        ("PATCH", "recipes/1", dict(versions(recipe), memo="変更")),
        ("DELETE", deletion(recipe), None),
        ("PUT", "recipes/1/favorite", dict(recipeVersion=recipe["recipeVersion"], favorite=True)),
        ("GET", "materials", None), ("GET", path, None),
        ("PATCH", path, dict(itemVersion=v, name="変更")),
        ("DELETE", f"{path}?itemVersion={v}", None),
        ("POST", path + "/sources", dict(itemVersion=v, note="追加")),
        ("PUT", source, dict(itemVersion=v, note="変更")),
        ("DELETE", f"{source}?itemVersion={v}", None),
    ]
    for method, target, payload in operations:
        error = client.call(method, target, 401, payload)
        require(error["code"] == "SESSION_REQUIRED" and set(error) <= {"code", "message"},
                "ST-02 本人確認が必要な操作の応答が不正です。")


def check_concurrency(test, credentials):
    require(test.name == "test", "隔離試験専用です。")
    pc, mobile = TestClient(test), TestClient(test)
    pc.call("POST", "session", 201, credentials)
    recipe = pc.get("recipes/1")
    honey = next(i for i in pc.get("recipes/2")["ingredients"] if i["name"] == "ハチミツ")
    protected_operations(mobile, recipe, honey)
    require(test.sql("SELECT COUNT(*) FROM sessions WHERE expires_at=created_at + INTERVAL 30 DAY") == "1",
            "ST-01 固定期限が一致しません。")
    # Age only this disposable database's single session. Do not change any host clock.
    test.sql("UPDATE sessions SET created_at=created_at - INTERVAL 31 DAY, expires_at=expires_at - INTERVAL 31 DAY")
    protected_operations(pc, recipe, honey)
    pc.call("POST", "session", 201, credentials)
    mobile.call("POST", "session", 201, credentials)
    require(pc.get("recipes/1") == recipe and mobile.get("recipes/1") == recipe
            and honey in mobile.get("recipes/2")["ingredients"], "ST-02 期限切れの操作で変更が残りました。")
    print("ST-02 未ログイン・期限切れの各17操作を確認。", flush=True)

    # Release both callers only after their reads have finished. Either may win.
    start = Barrier(2, timeout=30)
    body = dict(product=choice(recipe["product"]), outputQuantity=1,
                ingredients=[dict(choice(recipe["ingredients"][0]), quantity=2)])

    def register(client):
        start.wait()
        return client.call("POST", "recipes", (201, 409), body)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(register, (pc, mobile)), key=lambda pair: pair[0])
    require([code for code, _ in results] == [201, 409] and results[1][1]["code"] == "VERSION_CONFLICT",
            "F-21-IT01 同時登録の確定件数または競合の種類が不正です。")
    saved = results[0][1]
    current = mobile.get("recipes/1")
    require(saved["recipeId"] == 13 and saved["productVersion"] == current["product"]["itemVersion"]
            == recipe["product"]["itemVersion"] + 1 and current["ingredients"] == recipe["ingredients"],
            "F-21-IT01 作り方の採番または版の進み方が不正です。")
    body["product"] = choice(current["product"])
    duplicate = mobile.call("POST", "recipes", 409, body)
    require(duplicate["code"] == "DUPLICATE_RECIPE" and duplicate["duplicateRecipeId"] == 13
            and test.sql("SELECT COUNT(*) FROM recipes") == "13", "F-21-IT01 最新版の重複判定が不正です。")

    old = mobile.get("recipes/13")
    require(pc.get("recipes/13") == old, "F-21-IT02 編集開始時の内容が異なります。")
    pc.call("PATCH", "recipes/13", 200, dict(versions(old), memo="先に確定"))
    for method, target, data in [("PATCH", "recipes/13", dict(versions(old), memo="後の入力")),
                                 ("DELETE", deletion(old), None)]:
        require(mobile.call(method, target, 409, data)["code"] == "VERSION_CONFLICT",
                "F-21-IT02 旧版での更新・削除を拒否できません。")
    require(mobile.get("recipes/13") == dict(old, memo="先に確定", recipeVersion=old["recipeVersion"] + 1)
            and test.sql("""SELECT r.memo,r.version,i.name,d.quantity FROM recipes r
                            JOIN recipe_ingredients d ON d.recipe_id=r.id JOIN items i ON i.id=d.material_id
                            WHERE r.id=13""") == "先に確定\t2\t薬草\t2", "F-21-IT02 先行保存または明細が変わりました。")
    print("F-21-IT01/02 同時登録、旧版と重複の区別、編集・削除の競合に合格。", flush=True)

    # ST-07: remove the alternate, then the final recipe. Its material role survives.
    pc.call("DELETE", deletion(pc.get("recipes/13")), 204)
    require(mobile.get("recipes/1")["product"]["recipeCount"] == 1, "ST-07 最初の作り方が消えました。")
    pc.call("DELETE", deletion(pc.get("recipes/1")), 204)
    require(not mobile.get(f"materials/{recipe['product']['itemId']}")["recipes"]
            and test.sql("SELECT COUNT(*) FROM material_sources") == "18", "ST-07 素材の保持範囲が不正です。")
    manage(test, "revoke-all", credentials["loginId"])
    for client in (pc, mobile):
        client.call("GET", "session", 401)
    require(test.sql("SELECT COUNT(*) FROM sessions") == "0" and
            test.sql("SELECT COUNT(*) FROM recipes") == "11", "ST-01 全端末失効後の状態が不正です。")


def check_sharing(test, credentials):
    require(test.name == "test", "隔離試験専用です。")
    # Fail only the marked write, after the product and material have been inserted.
    test.sql("""CREATE TRIGGER reject_trial BEFORE INSERT ON recipe_ingredients FOR EACH ROW
                SET NEW.quantity = IF(NEW.quantity = 777, 0, NEW.quantity)""")
    version, _ = browser_case(test, credentials, "sharing", initial=expected_data(), phase="sharing")
    require(test.sql("SELECT COUNT(*) FROM items WHERE name IN ('取消試験品','取消試験素材','未確定の新規素材')") == "0",
            "ST-11 取消または確定前の失敗で新しい名前が残りました。")
    require(test.sql("""SELECT COUNT(*) FROM recipes r JOIN recipe_ingredients d ON d.recipe_id=r.id
                        JOIN items p ON p.id=r.product_id JOIN items i ON i.id=d.material_id
                        WHERE p.name='回復薬' AND i.name='薬草' AND d.quantity=3""") == "1",
            "F-21-IT03 応答消失後の登録が1件ではありません。")
    require(test.sql("SELECT COUNT(*) FROM material_sources WHERE note='試験用の入手先'") == "1",
            "F-17 応答消失後の入手先が1件ではありません。")
    print(f"Chromium {version} でST-01〜03・16〜18の端末・通信・入力・表示の試験に合格。", flush=True)
    restart_test_api(test)
    browser_case(test, credentials, "sharing", phase="restart")
    print("ST-05 試験APIとブラウザの再起動後にも変更と削除が維持されました。")
