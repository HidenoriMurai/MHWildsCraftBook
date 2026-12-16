"""PT-01..10. Keep fixture management and environment information outside Chromium."""

import math
import platform
from statistics import median

from app_db import query
from local_env import require, run
from verify_recipes import browser_case


def seed(test):
    require(test.name == "test", "性能測定専用の試験DBが必要です。")
    test.identify()
    # The temporary mapping exists only on this connection. MySQL allocates every ID.
    test.sql("""
        CREATE TEMPORARY TABLE series (n INT PRIMARY KEY, material VARCHAR(100), product VARCHAR(100))
          DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;
        INSERT INTO series
        WITH RECURSIVE numbers(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM numbers WHERE n<488)
        SELECT n, CONCAT('試験素材', LPAD(1 + MOD(n-1,483),3,'0')),
               CONCAT('試験完成品', LPAD(n,3,'0')) FROM numbers;
        START TRANSACTION;
        INSERT INTO items(name) SELECT material FROM series WHERE n<=483 ORDER BY n;
        INSERT INTO materials(item_id) SELECT id FROM items JOIN series ON name=material WHERE n<=483;
        INSERT INTO material_sources(material_id,note)
          SELECT id,'性能試験' FROM items JOIN series ON name=material WHERE n<=483 ORDER BY n;
        INSERT INTO items(name) SELECT product FROM series ORDER BY n;
        INSERT INTO products(item_id,category_id)
          SELECT id,5 FROM items JOIN series ON name=product;
        INSERT INTO recipes(product_id,output_quantity,created_at)
          SELECT id,1,UTC_TIMESTAMP(6) FROM items JOIN series ON name=product ORDER BY n;
        INSERT INTO recipe_ingredients(recipe_id,material_id,quantity)
          SELECT r.id,m.id,1 FROM series s JOIN items p ON p.name=s.product
          JOIN recipes r ON r.product_id=p.id JOIN items m ON m.name=s.material;
        COMMIT;
    """)
    require(test.sql("""SELECT (SELECT COUNT(*) FROM recipes), (SELECT MAX(id) FROM recipes),
                        (SELECT COUNT(*) FROM materials), (SELECT COUNT(*) FROM material_sources),
                        (SELECT COUNT(*) FROM recipe_ingredients)""") == "500\t500\t500\t501\t510",
            "性能試験データの件数が一致しません。")
    return query(test, """JSON_ARRAY(i.id,MIN(s.id)) FROM items i
                          JOIN material_sources s ON s.material_id=i.id
                          WHERE i.name='ハチミツ' GROUP BY i.id""")[0]


def restore_fixture(test, honey, source):
    # Restore only this run's four write targets. Never reset the allocation sequence.
    require(test.name == "test" and type(honey) is int and type(source) is int, "試験データの指定が不正です。")
    result = test.sql(f"""
        START TRANSACTION;
        SET @potion=(SELECT product_id FROM recipes WHERE id=1);
        DELETE FROM recipes WHERE id>500 AND product_id=@potion;
        UPDATE recipes SET output_quantity=1, version=1 WHERE id=1;
        UPDATE items SET version=1 WHERE id=@potion;
        UPDATE items SET name='ハチミツ',version=1 WHERE id={honey};
        UPDATE material_sources SET note='ハチミツを採取' WHERE material_id={honey} AND id={source};
        COMMIT;
        SELECT COUNT(*), SUM(is_favorite), SUM(output_quantity=1 AND version=1),
          (SELECT COUNT(*) FROM materials), (SELECT COUNT(*) FROM items WHERE version<>1),
          (SELECT COUNT(*) FROM material_sources WHERE material_id={honey} AND note='ハチミツを採取')
          FROM recipes;
    """)
    require(result == "500\t0\t500\t500\t0\t2", "次の測定の開始状態を復元できません。")


def summarize(number, samples):
    require(len(samples) == 20, "測定回数が不足しています。")
    valid = [v for v in samples if type(v) in (float, int) and math.isfinite(v) and v > 0]
    errors, timeouts = samples.count("error"), samples.count("timeout")
    require(len(valid) + errors + timeouts == 20, "計測値が不正です。")
    limit = 1000 if number <= 5 else 2000
    hits = sum(v <= limit for v in valid)
    values = f"中央値 {median(valid):.2f} ms 最大 {max(valid):.2f} ms" if valid else "有効な時間なし"
    print(f"PT-{number:02} {hits}/20 ({hits * 5}%) {values} エラー {errors} 時間切れ {timeouts}", samples, flush=True)
    return hits >= 19


def measure(test, credentials):
    machine = run(["sysctl", "-n", "hw.model"], "Mac機種の確認").decode().strip()
    resources = run(["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}"], "Docker割当の確認")
    print("Mac", machine, platform.mac_ver()[0], "Docker CPU・メモリ(bytes)", resources.decode().strip())
    honey, source = seed(test)
    samples = {n: [] for n in range(1, 11)}
    browser_version = None
    # One warm-up round, then twenty identical rounds. Each group ends in a
    # write and runs in its own fresh browser with the normal HTTP cache.
    for trial in range(21):
        for first, last in ((1, 7), (8, 8), (9, 9), (10, 10)):
            version, results = browser_case(test, credentials, "performance", image=test.project + "-performance",
                                            first=first, last=last, honey=honey, source=source)
            if not browser_version:
                print("Chromium", version, "1280×800", flush=True)
                browser_version = version
            require(browser_version == version and len(results) == last - first + 1, "計測環境または結果が不正です。")
            for n, value in enumerate(results, first):
                if trial:
                    samples[n].append(value)
                else:
                    require(type(value) in (int, float) and value > 0, f"PT-{n:02} の予行に失敗しました。")
            restore_fixture(test, honey, source)
        print("予行完了" if not trial else f"計測 {trial}/20", flush=True)
    passed = [summarize(n, values) for n, values in samples.items()]
    require(all(passed), "目標を達成した回数が19回未満の操作があります。")
