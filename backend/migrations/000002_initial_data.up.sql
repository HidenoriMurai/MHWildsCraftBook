-- 初期データ定義書の初版。アイテムIDは名前で参照し、レシピ番号だけを指定する。
START TRANSACTION;

INSERT INTO categories (id, name) VALUES
    (1, '回復'),
    (2, '補助'),
    (3, '罠'),
    (4, '調合素材'),
    (5, 'その他');

INSERT INTO items (name) VALUES
    ('薬草'),
    ('回復薬'),
    ('ハチミツ'),
    ('げどく草'),
    ('解毒薬'),
    ('アオキノコ'),
    ('にが虫の苦汁'),
    ('増強剤'),
    ('怪力の種'),
    ('忍耐の種'),
    ('ケムリの実'),
    ('ドキドキノコ'),
    ('ツタの葉'),
    ('クモの巣'),
    ('トラップツール'),
    ('ネット'),
    ('雷光虫の蓄電素'),
    ('回復薬グレート'),
    ('漢方薬'),
    ('鬼人薬'),
    ('硬化薬'),
    ('モドリ玉'),
    ('けむり玉'),
    ('落とし穴'),
    ('シビレ罠');

INSERT INTO products (item_id, category_id, description) VALUES
    ((SELECT id FROM items WHERE name = '回復薬'), 1, '体力を少し回復する。'),
    ((SELECT id FROM items WHERE name = '回復薬グレート'), 1, '回復薬より多くの体力を回復する。'),
    ((SELECT id FROM items WHERE name = '解毒薬'), 1, '毒を治す。'),
    ((SELECT id FROM items WHERE name = '漢方薬'), 1, '毒を治し、体力も少し回復する。'),
    ((SELECT id FROM items WHERE name = '増強剤'), 4, '鬼人薬や硬化薬の調合に使う。'),
    ((SELECT id FROM items WHERE name = '鬼人薬'), 2, '一定時間、攻撃力を高める。'),
    ((SELECT id FROM items WHERE name = '硬化薬'), 2, '一定時間、防御力を高める。'),
    ((SELECT id FROM items WHERE name = 'モドリ玉'), 5, '戦闘中でも近くのキャンプに戻れる。'),
    ((SELECT id FROM items WHERE name = 'けむり玉'), 5, '煙を広げてモンスターの視界を遮る。'),
    ((SELECT id FROM items WHERE name = 'ネット'), 4, '落とし穴の調合に使う網。'),
    ((SELECT id FROM items WHERE name = '落とし穴'), 3, 'モンスターを穴に落として拘束する。捕獲にも使える。'),
    ((SELECT id FROM items WHERE name = 'シビレ罠'), 3, 'モンスターをしびれさせて拘束する。捕獲にも使える。');

INSERT INTO materials (item_id) VALUES
    ((SELECT id FROM items WHERE name = '薬草')),
    ((SELECT id FROM items WHERE name = '回復薬')),
    ((SELECT id FROM items WHERE name = 'ハチミツ')),
    ((SELECT id FROM items WHERE name = 'げどく草')),
    ((SELECT id FROM items WHERE name = '解毒薬')),
    ((SELECT id FROM items WHERE name = 'アオキノコ')),
    ((SELECT id FROM items WHERE name = 'にが虫の苦汁')),
    ((SELECT id FROM items WHERE name = '増強剤')),
    ((SELECT id FROM items WHERE name = '怪力の種')),
    ((SELECT id FROM items WHERE name = '忍耐の種')),
    ((SELECT id FROM items WHERE name = 'ケムリの実')),
    ((SELECT id FROM items WHERE name = 'ドキドキノコ')),
    ((SELECT id FROM items WHERE name = 'ツタの葉')),
    ((SELECT id FROM items WHERE name = 'クモの巣')),
    ((SELECT id FROM items WHERE name = 'トラップツール')),
    ((SELECT id FROM items WHERE name = 'ネット')),
    ((SELECT id FROM items WHERE name = '雷光虫の蓄電素'));

INSERT INTO recipes (id, product_id, output_quantity, created_at) VALUES
    (1, (SELECT id FROM items WHERE name = '回復薬'), 1, UTC_TIMESTAMP(6)),
    (2, (SELECT id FROM items WHERE name = '回復薬グレート'), 1, UTC_TIMESTAMP(6)),
    (3, (SELECT id FROM items WHERE name = '解毒薬'), 1, UTC_TIMESTAMP(6)),
    (4, (SELECT id FROM items WHERE name = '漢方薬'), 1, UTC_TIMESTAMP(6)),
    (5, (SELECT id FROM items WHERE name = '増強剤'), 1, UTC_TIMESTAMP(6)),
    (6, (SELECT id FROM items WHERE name = '鬼人薬'), 1, UTC_TIMESTAMP(6)),
    (7, (SELECT id FROM items WHERE name = '硬化薬'), 1, UTC_TIMESTAMP(6)),
    (8, (SELECT id FROM items WHERE name = 'モドリ玉'), 1, UTC_TIMESTAMP(6)),
    (9, (SELECT id FROM items WHERE name = 'けむり玉'), 1, UTC_TIMESTAMP(6)),
    (10, (SELECT id FROM items WHERE name = 'ネット'), 1, UTC_TIMESTAMP(6)),
    (11, (SELECT id FROM items WHERE name = '落とし穴'), 1, UTC_TIMESTAMP(6)),
    (12, (SELECT id FROM items WHERE name = 'シビレ罠'), 1, UTC_TIMESTAMP(6));

INSERT INTO recipe_ingredients (recipe_id, material_id, quantity) VALUES
    (1, (SELECT id FROM items WHERE name = '薬草'), 1),
    (2, (SELECT id FROM items WHERE name = '回復薬'), 1),
    (2, (SELECT id FROM items WHERE name = 'ハチミツ'), 1),
    (3, (SELECT id FROM items WHERE name = 'げどく草'), 1),
    (4, (SELECT id FROM items WHERE name = '解毒薬'), 1),
    (4, (SELECT id FROM items WHERE name = 'アオキノコ'), 1),
    (5, (SELECT id FROM items WHERE name = 'にが虫の苦汁'), 1),
    (5, (SELECT id FROM items WHERE name = 'ハチミツ'), 1),
    (6, (SELECT id FROM items WHERE name = '増強剤'), 1),
    (6, (SELECT id FROM items WHERE name = '怪力の種'), 1),
    (7, (SELECT id FROM items WHERE name = '増強剤'), 1),
    (7, (SELECT id FROM items WHERE name = '忍耐の種'), 1),
    (8, (SELECT id FROM items WHERE name = 'ケムリの実'), 1),
    (8, (SELECT id FROM items WHERE name = 'ドキドキノコ'), 1),
    (9, (SELECT id FROM items WHERE name = 'ケムリの実'), 1),
    (9, (SELECT id FROM items WHERE name = 'ツタの葉'), 1),
    (10, (SELECT id FROM items WHERE name = 'ツタの葉'), 1),
    (10, (SELECT id FROM items WHERE name = 'クモの巣'), 1),
    (11, (SELECT id FROM items WHERE name = 'トラップツール'), 1),
    (11, (SELECT id FROM items WHERE name = 'ネット'), 1),
    (12, (SELECT id FROM items WHERE name = 'トラップツール'), 1),
    (12, (SELECT id FROM items WHERE name = '雷光虫の蓄電素'), 1);

INSERT INTO material_sources (material_id, field_name, area_no, note) VALUES
    ((SELECT id FROM items WHERE name = '薬草'), '隔ての砂原', 5, '薬草を採取'),
    ((SELECT id FROM items WHERE name = '回復薬'), NULL, NULL, '調合で入手'),
    ((SELECT id FROM items WHERE name = 'ハチミツ'), '隔ての砂原', 8, 'ハチミツを採取'),
    ((SELECT id FROM items WHERE name = 'ハチミツ'), '緋の森', 6, 'ハチミツを採取'),
    ((SELECT id FROM items WHERE name = 'げどく草'), '緋の森', 6, 'げどく草を採取'),
    ((SELECT id FROM items WHERE name = '解毒薬'), NULL, NULL, '調合で入手'),
    ((SELECT id FROM items WHERE name = 'アオキノコ'), '緋の森', 3, 'アオキノコを採取'),
    ((SELECT id FROM items WHERE name = 'にが虫の苦汁'), '緋の森', 3, 'にが虫から採取'),
    ((SELECT id FROM items WHERE name = '増強剤'), NULL, NULL, '調合で入手'),
    ((SELECT id FROM items WHERE name = '怪力の種'), '隔ての砂原', 3, '怪力の種を採取'),
    ((SELECT id FROM items WHERE name = '忍耐の種'), '隔ての砂原', 3, '忍耐の種を採取'),
    ((SELECT id FROM items WHERE name = 'ケムリの実'), '緋の森', 8, 'ケムリの実を採取'),
    ((SELECT id FROM items WHERE name = 'ドキドキノコ'), '緋の森', 6, 'ドキドキノコを採取'),
    ((SELECT id FROM items WHERE name = 'ツタの葉'), '緋の森', 8, 'ツタの葉を採取'),
    ((SELECT id FROM items WHERE name = 'クモの巣'), '緋の森', 4, 'クモの巣を採取'),
    ((SELECT id FROM items WHERE name = 'トラップツール'), NULL, NULL, '物資補給所で購入'),
    ((SELECT id FROM items WHERE name = 'ネット'), NULL, NULL, '調合で入手'),
    ((SELECT id FROM items WHERE name = '雷光虫の蓄電素'), '隔ての砂原', 1, '雷光虫から採取');

COMMIT;
