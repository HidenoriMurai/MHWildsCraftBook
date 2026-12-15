"""Run the real application and migrations only in new, isolated test projects."""

from app_db import TABLES, command, environments, initialize, query, start_app, tables, verify_initial, version
from local_env import ROOT, SetupError, require, run


def check_schema(db):
    expected = []
    # Compare actual types, nullability, defaults and auto-increment against the design.
    for line in (ROOT / "docs/database.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            table = line.split()[1]
        if not line.startswith("| `") or " | 不可 | " not in line and " | 可 | " not in line:
            continue
        name, kind, nullable, default, _ = [x.strip().strip("`") for x in line.strip("|").split("|")]
        expected.append([table, name, kind.lower(), "YES" if nullable == "可" else "NO",
                         default if default in ("0", "1") else None,
                         "auto_increment" if default == "自動採番" else ""])
    actual = query(db, """JSON_ARRAY(TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, EXTRA)
                          FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=DATABASE()
                          AND TABLE_NAME <> 'schema_migrations'""")
    require(len(expected) == 31 and sorted(actual) == sorted(expected), "カラム定義に差があります。")
    require(db.sql("""SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()
                      AND ENGINE='InnoDB' AND TABLE_COLLATION='utf8mb4_0900_bin'
                      AND TABLE_NAME <> 'schema_migrations'""") == "9", "エンジンまたは照合順序が不正です。")
    fks = query(db, """JSON_ARRAY(k.TABLE_NAME, k.COLUMN_NAME, k.REFERENCED_TABLE_NAME,
                       k.REFERENCED_COLUMN_NAME, r.DELETE_RULE, r.UPDATE_RULE)
                       FROM information_schema.KEY_COLUMN_USAGE k JOIN information_schema.REFERENTIAL_CONSTRAINTS r
                         ON k.CONSTRAINT_SCHEMA=r.CONSTRAINT_SCHEMA AND k.TABLE_NAME=r.TABLE_NAME
                        AND k.CONSTRAINT_NAME=r.CONSTRAINT_NAME WHERE k.TABLE_SCHEMA=DATABASE()""")
    expected_fk = [
        ("sessions", "user_id", "users", "id", "RESTRICT"),
        ("products", "item_id", "items", "id", "RESTRICT"),
        ("products", "category_id", "categories", "id", "RESTRICT"),
        ("recipes", "product_id", "products", "item_id", "RESTRICT"),
        ("materials", "item_id", "items", "id", "RESTRICT"),
        ("recipe_ingredients", "recipe_id", "recipes", "id", "CASCADE"),
        ("recipe_ingredients", "material_id", "materials", "item_id", "RESTRICT"),
        ("material_sources", "material_id", "materials", "item_id", "CASCADE"),
    ]
    require(sorted(fks) == sorted([*fk, "RESTRICT"] for fk in expected_fk), "外部キーが一致しません。")
    indexes = query(db, """JSON_ARRAY(TABLE_NAME, IF(INDEX_NAME='PRIMARY','PK',IF(NON_UNIQUE,'IX','UQ')),
                            GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX))
                            FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE()
                            AND TABLE_NAME <> 'schema_migrations'
                            GROUP BY TABLE_NAME, INDEX_NAME, NON_UNIQUE""")
    keys = {
        "users": "PK:id UQ:login_id", "sessions": "PK:id_hash IX:user_id IX:expires_at",
        "items": "PK:id UQ:name", "categories": "PK:id UQ:name",
        "products": "PK:item_id IX:category_id", "materials": "PK:item_id",
        "recipes": "PK:id IX:product_id IX:created_at,id",
        "recipe_ingredients": "PK:recipe_id,material_id IX:material_id,recipe_id",
        "material_sources": "PK:id IX:material_id",
    }
    require(sorted(indexes) == sorted([t, *s.split(":")] for t in keys for s in keys[t].split()),
            "主キー・索引・一意制約が一致しません。")
    require(db.sql("""SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
                      WHERE TABLE_SCHEMA=DATABASE() AND CONSTRAINT_TYPE='CHECK' AND ENFORCED='YES'""") == "3",
            "CHECK制約が不足しています。")
    print("9表・31列、8外部キー、全索引とCHECK制約を確認しました。")


def check_privileges(db):
    api = query(db, """JSON_ARRAY(TABLE_SCHEMA, TABLE_NAME, PRIVILEGE_TYPE) FROM information_schema.TABLE_PRIVILEGES
                       WHERE GRANTEE=CONCAT(QUOTE('mhw_test_api'),'@',QUOTE('%'))""")
    require(api == [["mhw_test", "categories", "SELECT"]], "APIの参照権限が不正です。")
    roles = db.sql("""SELECT User FROM mysql.db WHERE User IN ('mhw_test_api','mhw_test_migrate')
                      AND Select_priv='Y' AND Insert_priv='Y' AND Create_priv='Y' AND References_priv='Y'
                      AND Delete_priv='Y' AND Grant_priv='N' AND Drop_priv='N'""")
    require(roles == "mhw_test_migrate" and db.sql("""SELECT COUNT(*) FROM mysql.db
            WHERE User='mhw_test_api'""") == "0", "DBごとの権限が不正です。")


def must_fail(action, label):
    try:
        action()
    except SetupError:
        return
    raise SetupError(label + "が拒否されませんでした。")


def api_started(db):
    container = db.compose("ps", "-q", "api", label="API状態の取得").decode().strip()
    return run(["docker", "inspect", "--format", "{{.State.StartedAt}}", container], "API起動日時の確認")


def check_changes(db):
    require(db.name == "test", "試験専用の操作です。")
    for statement in [
        "INSERT INTO items(name) VALUES ('回復薬')",
        "UPDATE recipes SET output_quantity=0 WHERE id=1",
        "UPDATE recipes SET is_favorite=2 WHERE id=1",
        "UPDATE recipe_ingredients SET quantity=0 WHERE recipe_id=1",
        "INSERT INTO recipe_ingredients SELECT * FROM recipe_ingredients WHERE recipe_id=1",
        "DELETE FROM materials WHERE item_id IN (SELECT material_id FROM recipe_ingredients WHERE recipe_id=1)",
    ]:
        must_fail(lambda: db.sql(statement), "制約違反")
    verify_initial(db)
    require(db.sql("""SET SESSION information_schema_stats_expiry=0;
                      SELECT AUTO_INCREMENT FROM information_schema.TABLES
                      WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='recipes'""") == "13", "次の採番が不正です。")
    uuid = db.identify()
    before = api_started(db)
    db.sql("UPDATE recipes SET memo='保持確認', version=version+1 WHERE id=1; DELETE FROM recipes WHERE id=2;")
    db.compose("restart", "--no-deps", "api", label="試験APIだけの再起動")
    db.compose("up", "-d", "--no-deps", "--no-recreate", "--wait", "--wait-timeout", "90", "api",
               label="試験APIの再起動確認")
    require(api_started(db) != before and uuid == db.identify(), "試験APIの再起動またはDBの保持に失敗しました。")
    command(db)
    require(version(db) == "2\t0" and db.sql("SELECT COUNT(*) FROM recipes") == "11"
            and db.sql("SELECT memo,version FROM recipes WHERE id=1") == "保持確認\t2"
            and db.sql("SELECT COUNT(*) FROM recipe_ingredients WHERE recipe_id=2") == "0"
            and db.sql("SELECT COUNT(*) FROM material_sources") == "18", "再起動後の変更保持が不正です。")
    db.sql("DELETE FROM recipes")
    command(db)
    require(db.sql("SELECT COUNT(*) FROM recipes") == db.sql("SELECT COUNT(*) FROM recipe_ingredients") == "0",
            "全件削除後に再投入されました。")
    db.sql("DELETE FROM materials WHERE item_id=(SELECT id FROM items WHERE name='回復薬')")
    require(db.sql("SELECT COUNT(*) FROM material_sources") == "17"
            and db.sql("SELECT COUNT(*) FROM products") == "12", "入手先の連鎖削除が不正です。")
    print("制約拒否、連鎖削除、API再起動、再適用時の編集と全件削除の保持を確認しました。")


def check_rollback(db):
    require(db.name == "test" and version(db) == "1\t0", "未投入の試験DBが必要です。")
    db.sql("""CREATE TRIGGER fail_seed BEFORE INSERT ON recipe_ingredients
              FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='seed test'""")
    for _ in range(2):
        must_fail(lambda: command(db), "初期投入または中断した版の再試行")
        require(version(db) == "2\t1", "移行中断が記録されていません。")
        counts = db.sql("SELECT " + ", ".join(f"(SELECT COUNT(*) FROM {t})" for t in TABLES))
        require(counts.split("\t") == ["0"] * len(TABLES), "初期データが一部残りました。")
    print("明細投入時の失敗で全9表が空のまま、版2は中断状態で再適用できないことを確認しました。")


def main():
    dev, normal = environments()
    _, failure = environments()
    # GitHub Actions has no running development project.
    live = dev.compose("ps", "-q", "db", label="開発DB状態の確認").strip()
    original = (dev.identify(), tables(dev)) if live else None
    servers = {}
    for test in (normal, failure):
        require(test.name == "test" and not test.compose("ps", "-a", "-q", label="新規試験環境の確認").strip(),
                "新しい試験環境が必要です。")
        print("試験専用プロジェクト", test.project, flush=True)
        uuid = test.start()
        require(uuid not in servers.values() and (not original or uuid != original[0]), "DBが共有されています。")
        servers[test] = uuid
        initialize(test, schema_only=test == failure)
        if test == normal:
            check_schema(test)
            verify_initial(test)
            check_privileges(test)
            command(test)
            verify_initial(test)
            start_app(test)
            check_changes(test)
        else:
            check_rollback(test)
        if original:
            require((dev.identify(), tables(dev)) == original, "開発DBに変化があります。")
    for test, uuid in servers.items():
        require(test.identify() == uuid, "試験中にDBが入れ替わりました。")
    print("正常系・異常系の両DBの稼働とサーバー識別子の一致を確認しました。試験環境は自動削除しません。")


if __name__ == "__main__":
    try:
        main()
    except SetupError as error:
        raise SystemExit(str(error)) from None
