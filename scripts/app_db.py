"""明示的に指定したローカルDBの移行、初期値照合、アプリ起動。"""

import argparse
import json
from pathlib import Path
import secrets

from local_env import Environment, ROOT, SetupError, check, require

TABLES = {"users", "sessions", "categories", "items", "materials", "products",
          "recipes", "recipe_ingredients", "material_sources"}
CATEGORIES = ["回復", "補助", "罠", "調合素材", "その他"]


def environments():
    dev = Environment("development", "mhw-dev")
    test = Environment("test", "mhw-test-" + secrets.token_hex(6))
    check(dev, test)
    return dev, test


def tables(env):
    return set(env.sql("SELECT table_name FROM information_schema.tables "
                       "WHERE table_schema = DATABASE()").splitlines())


def version(env):
    return env.sql("SELECT version, dirty FROM schema_migrations")


def command(env, action="up"):
    env.compose("run", "--rm", "--no-deps", "-T", "migrate", action,
                label="マイグレーション（中断時は管理版と実データを確認）")


def initialize(env, *, schema_only=False):
    """Only a new database with no conflicting accounts can be provisioned."""
    require(not schema_only or env.name == "test", "試験専用の操作です。")
    env.compose("build", "migrate", label="移行用イメージのビルド")
    env.identify()
    name = env.settings["DB_NAME"]
    api, migrate = name + "_api", name + "_migrate"
    roles = env.sql(f"SELECT COUNT(*) FROM mysql.user WHERE User IN ('{api}', '{migrate}')")
    require(not tables(env) and roles == "0", "既存のテーブルまたはDBユーザーがあります。変更しません。")

    # Input goes only to the local socket via stdin. Both files contain 64 validated hex digits.
    def password(field):
        value = Path(env.settings[field]).read_text(encoding="ascii")
        require(len(value) == 64 and all(c in "0123456789abcdef" for c in value), "DB認証ファイルが不正です。")
        return value

    # Escape the database-level grant wildcard in the schema name.
    schema = name.replace("_", "\\_")
    env.sql(f"CREATE USER '{api}'@'%' IDENTIFIED BY '{password('API_PASSWORD_FILE')}', "
            f"'{migrate}'@'%' IDENTIFIED BY '{password('MIGRATE_PASSWORD_FILE')}'; "
            f"GRANT SELECT, INSERT, DELETE, CREATE, REFERENCES ON `{schema}`.* TO '{migrate}'@'%';")
    command(env, "test-schema" if schema_only else "up")
    expected = "1" if schema_only else "2"
    require(tables(env) == TABLES | {"schema_migrations"} and version(env) == expected + "\t0",
            "テーブルまたは適用版が不正です。")
    env.sql(f"GRANT SELECT ON `{name}`.`categories` TO '{api}'@'%';")
    if not schema_only:
        enable_auth(env)
        enable_recipes(env)


def api_role(env):
    """Grant access only to the existing API role, never on normal startup."""
    env.identify()
    require(tables(env) == TABLES | {"schema_migrations"} and version(env) == "2\t0",
            "DBの適用版とテーブルを確認してください。")
    name = env.settings["DB_NAME"]
    api = name + "_api"
    require(env.sql(f"SELECT COUNT(*) FROM mysql.user WHERE User='{api}' AND Host='%'") == "1",
            "対象環境のAPI用DBユーザーを確認してください。")
    return name, api


def enable_recipes(env):
    name, api = api_role(env)
    # No schema-wide grants. Ingredients are replaced, never updated in place.
    grants = {
        "items": "SELECT, INSERT, UPDATE, DELETE",
        "products": "SELECT, INSERT, UPDATE, DELETE",
        "recipes": "SELECT, INSERT, UPDATE, DELETE",
        "recipe_ingredients": "SELECT, INSERT, DELETE",
        "materials": "SELECT, INSERT, DELETE",
        "material_sources": "SELECT, INSERT, UPDATE, DELETE",
    }
    env.sql(" ".join(f"GRANT {rights} ON `{name}`.`{table}` TO '{api}'@'%';"
                     for table, rights in grants.items()))
    print("APIのレシピ・素材・入手先用権限を設定しました。")


def enable_auth(env):
    name, api = api_role(env)
    env.sql(f"GRANT SELECT ON `{name}`.`users` TO '{api}'@'%'; "
            f"GRANT SELECT, INSERT, DELETE ON `{name}`.`sessions` TO '{api}'@'%';")
    print("APIの本人確認・セッション管理用の権限を設定しました。")


def expected_data():
    """Read the independent acceptance tables, never SQL or mock fixtures."""
    sections = (ROOT / "docs/initial-data.md").read_text(encoding="utf-8").split("\n## ")

    def rows(section):
        return [[x.strip() for x in line.strip("|").split("|")]
                for line in sections[section].splitlines() if line.startswith("| ")][2:]

    recipes, details, sources = [], [], []
    for number, name, category, ingredients, quantity, description in rows(1):
        recipes.append([int(number), name, category, int(quantity), description, 0, None, 1])
        for ingredient in ingredients.split("、"):
            item, count = ingredient.split("×")
            details.append([int(number), item, int(count)])
    for name, field, area, note, _ in rows(2):
        sources.append([name, None if field == "—" else field, None if area == "—" else int(area), note])
    require((len(recipes), len(details), len(sources)) == (12, 22, 18), "初期データ定義書を確認してください。")
    return recipes, sorted(details), sources


def query(env, expression):
    # A single JSON array per row preserves NULL and numeric types across mysql --batch.
    return [json.loads(line) for line in env.sql("SELECT " + expression).splitlines()]


def verify_initial(env):
    env.identify()
    require(tables(env) == TABLES | {"schema_migrations"} and version(env) == "2\t0",
            "初期投入の適用版が不正です。")
    counts = {"categories": 5, "items": 25, "products": 12, "materials": 17, "recipes": 12,
              "recipe_ingredients": 22, "material_sources": 18, "users": 0, "sessions": 0}
    totals = env.sql("SELECT " + ", ".join(f"(SELECT COUNT(*) FROM {t})" for t in counts))
    require([int(n) for n in totals.split("\t")] == list(counts.values()), "初回投入の件数が不正です。")
    require(env.sql("SELECT COUNT(*) FROM items WHERE version <> 1") == "0", "アイテム版が不正です。")
    require(query(env, "JSON_ARRAY(id, name) FROM categories ORDER BY id") ==
            [[i, name] for i, name in enumerate(CATEGORIES, 1)], "カテゴリが一致しません。")
    recipes, ingredients, sources = expected_data()
    actual = query(env, """JSON_ARRAY(r.id, i.name, c.name, r.output_quantity, p.description,
                          r.is_favorite, r.memo, r.version)
                          FROM recipes r JOIN products p ON p.item_id = r.product_id
                          JOIN items i ON i.id = p.item_id JOIN categories c ON c.id = p.category_id
                          ORDER BY r.id""")
    require(actual == recipes, "レシピ・完成品・効果が一致しません。")
    details = query(env, """JSON_ARRAY(d.recipe_id, i.name, d.quantity)
                           FROM recipe_ingredients d JOIN items i ON i.id = d.material_id""")
    require(sorted(details) == ingredients, "配合が一致しません。")
    rows = query(env, """JSON_ARRAY(i.name, s.field_name, s.area_no, s.note)
                        FROM material_sources s JOIN items i ON i.id = s.material_id ORDER BY s.id""")
    # Compare by name, preserving source order within each material only.
    require(sorted(rows, key=lambda r: r[0]) == sorted(sources, key=lambda r: r[0]), "入手先が一致しません。")
    print("版2と9テーブルを確認。5カテゴリ、25アイテム、完成品12、素材17、レシピ12、明細22、入手先18が一致。")


def start_app(env):
    env.identify()
    require(version(env) == "2\t0", "DBの適用版を確認してください。")
    env.compose("up", "-d", "--build", "--wait", "--wait-timeout", "120", "--no-recreate",
                "--no-deps", "frontend", "api", label="画面とAPIの起動")
    env.compose("run", "--rm", "-T", "--no-deps", "nginx", "nginx", "-t", label="Nginx設定検査")
    if env.name == "development":
        env.compose("up", "-d", "--no-recreate", "--no-deps", "--wait", "nginx", label="Nginx起動")
    print("画面とAPIの起動、Nginx設定を確認しました。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["migrate", "verify", "start", "enable-auth", "enable-recipes"])
    action = parser.parse_args().action
    try:
        dev, _ = environments()
        if action == "migrate":
            initialize(dev)
            verify_initial(dev)
        elif action == "verify":
            verify_initial(dev)
        elif action == "enable-auth":
            enable_auth(dev)
        elif action == "enable-recipes":
            enable_recipes(dev)
        else:
            start_app(dev)
    except SetupError as error:
        parser.error(str(error))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        parser.error("実行環境または定義ファイルを確認してください。")


if __name__ == "__main__":
    main()
