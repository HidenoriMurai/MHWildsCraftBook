# 初版の機能索引と総合テスト設計書

変更する機能が分かっているときは[機能索引](#1-機能索引)から詳細設計と品質仕様を開く。初版全体の判定には[完成条件と総合テスト](#3-完成条件と総合テスト)を使う。ここに記したアプリのテストは実装後に行う。現時点の判定はすべて**検証保留**。

## 1. 機能索引

[機能要件](../requirements.md#2-機能要件)のIDごとに、左の機能名から処理と受け入れ条件、右の品質仕様から具体的な入力と期待結果を確認できる。例えば登録時の個数なら、F-02-AC01 から F-02-UT01〜07 をたどる。

**画面番号**　1 [ログイン](../ui-ux.md#41-ログイン) ・ 2 [レシピ一覧](../ui-ux.md#42-レシピ一覧) ・ 3 [レシピ詳細](../ui-ux.md#43-レシピ詳細) ・ 4 [レシピ登録・編集](../ui-ux.md#44-レシピ登録編集) ・ 5 [素材一覧](../ui-ux.md#45-素材一覧) ・ 6 [素材詳細・編集](../ui-ux.md#46-素材詳細編集) ・ 7 [削除確認ダイアログ](../ui-ux.md#47-削除確認ダイアログ)

API番号は[操作一覧](../api.md#1-操作一覧)でその機能に割り当てた番号。遷移後や他機能に委ねた操作は各詳細設計に記す。[主なテーブル](../database.md#3-テーブル定義)は関連データを示す。各操作の共通認証は省く。

| 機能ID | 機能詳細 | 品質仕様 | 画面 | API番号 | 主なテーブル |
| --- | --- | --- | --- | --- | --- |
| F-01 | [レシピ一覧](../feature/f-01-recipe-list.md) | [品質仕様](features/f-01-recipe-list.md) | 2 | 06 | `recipes`、`products`、`items`、`categories` |
| F-02 | [レシピ登録](../feature/f-02-recipe-create.md) | [品質仕様](features/f-02-recipe-create.md) | 4 | 04、05、07 | `items`、`products`、`categories`、`materials`、`recipes`、`recipe_ingredients` |
| F-03 | [レシピ詳細](../feature/f-03-recipe-detail.md) | [品質仕様](features/f-03-recipe-detail.md) | 3 | 08 | `recipes`、`products`、`items`、`materials`、`recipe_ingredients`、`material_sources` |
| F-04 | [レシピ編集](../feature/f-04-recipe-edit.md) | [品質仕様](features/f-04-recipe-edit.md) | 3、4 | 04、05、08、09 | `recipes`、`items`、`products`、`materials`、`recipe_ingredients` |
| F-05 | [レシピ削除](../feature/f-05-recipe-delete.md) | [品質仕様](features/f-05-recipe-delete.md) | 3、7 | 08、10 | `recipes`、`recipe_ingredients`、`items`、`products`、`materials` |
| F-06 | [完成品名検索](../feature/f-06-product-search.md) | [品質仕様](features/f-06-product-search.md) | 2 | 06 | `recipes`、`products`、`items` |
| F-07 | [素材名検索](../feature/f-07-ingredient-search.md) | [品質仕様](features/f-07-ingredient-search.md) | 2 | 06、12 | `materials`、`items`、`recipe_ingredients`、`recipes` |
| F-08 | [カテゴリ絞り込み](../feature/f-08-category-filter.md) | [品質仕様](features/f-08-category-filter.md) | 2 | 04、06 | `categories`、`products`、`recipes` |
| F-09 | [並べ替え](../feature/f-09-recipe-sort.md) | [品質仕様](features/f-09-recipe-sort.md) | 2 | 06 | `recipes` |
| F-10 | [お気に入り登録](../feature/f-10-favorite-add.md) | [品質仕様](features/f-10-favorite-add.md) | 2、3 | 11 | `recipes` |
| F-11 | [お気に入り解除](../feature/f-11-favorite-remove.md) | [品質仕様](features/f-11-favorite-remove.md) | 2、3 | 11 | `recipes` |
| F-12 | [マイリスト表示](../feature/f-12-favorites.md) | [品質仕様](features/f-12-favorites.md) | 2 | 06、11 | `recipes`、`products`、`items`、`recipe_ingredients` |
| F-13 | [素材一覧](../feature/f-13-material-list.md) | [品質仕様](features/f-13-material-list.md) | 5 | 12 | `materials`、`items`、`material_sources`、`recipes` |
| F-14 | [素材登録](../feature/f-14-material-create.md) | [品質仕様](features/f-14-material-create.md) | 4 | 05、07、09 | `items`、`materials`、`recipes`、`products`、`recipe_ingredients` |
| F-15 | [素材編集](../feature/f-15-material-edit.md) | [品質仕様](features/f-15-material-edit.md) | 6 | 13、14、17 | `items`、`materials`、`material_sources` |
| F-16 | [素材削除](../feature/f-16-material-delete.md) | [品質仕様](features/f-16-material-delete.md) | 6 | 13、15 | `materials`、`items`、`material_sources`、`recipe_ingredients`、`products` |
| F-17 | [入手先管理](../feature/f-17-material-sources.md) | [品質仕様](features/f-17-material-sources.md) | 6 | 13、16、17、18 | `materials`、`items`、`material_sources` |
| F-18 | [調合レシピの参照](../feature/f-18-recipe-navigation.md) | [品質仕様](features/f-18-recipe-navigation.md) | 3、6 | 08、13 | `materials`、`items`、`recipes`、`recipe_ingredients` |
| F-19 | [ログイン](../feature/f-19-login.md) | [品質仕様](features/f-19-login.md) | 1 | 01、02 | `users`、`sessions` |
| F-20 | [ログアウト](../feature/f-20-logout.md) | [品質仕様](features/f-20-logout.md) | 1、2、3、4、5、6 | 03 | `sessions` |
| F-21 | [端末間のデータ共有](../feature/f-21-data-sharing.md) | [品質仕様](features/f-21-data-sharing.md) | 2、3、4、5、6、7 | 02、06、08、09、10、11、12、13、14、15、16、17、18 | `sessions`、`items`、`products`、`recipes`、`materials`、`recipe_ingredients`、`material_sources` |

## 2. テスト環境と自動化

| 区分 | 実装時の確認方法 | 準備と観測点 |
| --- | --- | --- |
| UT 単体 | VueはVitestとVue Test Utils、ServiceはGoのtesting | 1判定ずつ入力と期待値を固定する。時計、通信応答、保存処理は必要な境界でテスト用に置き換え、要求の回数と順序も調べる |
| IT 結合 | HTTPはGoのhttptest、DBは隔離したローカルMySQL | 経路、HTTPステータス、応答、保存行、各版を照合する。制約・同時更新では実DBを使い、確定後の状態は別接続で読む |
| E2E | PlaywrightからVue・Go・試験DBを通して操作 | 独立したブラウザで端末を分ける。タブ間の確認だけ同じブラウザを共有する。障害試験では対象の要求や応答だけを制御する |
| MT 手動 | PC、スマホ実機、キーボード、読み上げ | 端末、幅、行った操作、観測結果を記録する。実機の片手操作は幅の切り替えだけでは判定しない |
| ST 総合 | 下表の手段で横断確認 | 対応する機能別ケースの結果を利用し、機能をまたいだときの状態とデータも確認する |

### データと実行順

1. [初期データの投入](../database.md#7-初期データの投入)に従い、試験用の空DBにスキーマと初期データを一度だけ適用する。本人用試験アカウントは別に用意する。実データや認証値を記録しない。
2. 編集前に ST-03、04、08、09 の初期表示を調べる。番号・名称・分類・星は[初期12件](../requirements.md#31-初期データ)に合わせる。実際の素材数、効果、入手先は初期データ確定時に照合する。設計例のアイテムIDは固定せず応答から取得する。
3. 各ケースは独立したデータで開始する。配合の比較には001を薬草1個、002を回復薬とハチミツ各1個、005をハチミツの別の使用先とした試験データを使う。013は初期12件の直後に薬草2個で作る別配合。番号を特定する例は先行採番がない状態に限る。
4. UT、IT、E2E の順に同じ条件を検証し、変更を伴うシナリオは試験データを分離する。競合は双方が読み終わってから片方の保存を確定する。応答消失は確定前の失敗と分け、要求数と再取得結果も見る。
5. 実機と公開環境の確認は環境が整った段階で行う。公開操作は[リリース確認表](../operations/release-checklist.md)に従い別途判断する。公開環境に試験データを投入しない。

## 3. 完成条件と総合テスト

[要件の完成条件](../requirements.md#52-完成条件)の C-01〜C-19 に対応する。各行は独立したシナリオ。関連ケースは手順の一部を詳しく調べるための参照先で、実機や運用設定の観測も含めて期待結果を判定する。

| 総合ID | 完成条件 | 前提 | 操作 | 期待結果 | 関連ケース | 確認方法 |
| --- | --- | --- | --- | --- | --- | --- |
| ST-01 | C-01 | PCとスマホの2ブラウザで本人確認 | ブラウザを閉じて再度開き、片方だけログアウトする。再ログイン後に隔離環境で全端末失効を確認 | 期限は最長30日で固定。一方の終了だけでは他方は有効。全端末失効後は両方で401、図鑑は残る | [F-19-IT01](features/f-19-login.md#6-機能結合シナリオ)、[F-19-IT04](features/f-19-login.md#6-機能結合シナリオ)、[F-20-IT01](features/f-20-logout.md#6-機能結合シナリオ) | 時計制御・2端末・DB |
| ST-02 | C-02 | 未ログイン、編集中、ログアウト後を個別に準備 | 参照・変更の可否を調べ、編集中に期限を迎えたら同じタブで再認証。別試行で再読み込みと明示ログアウト | 無効時は表示・変更できない。再認証した同じタブだけ入力を復元し、自動保存しない | [F-19-IT02](features/f-19-login.md#6-機能結合シナリオ)、[F-19-E2E01](features/f-19-login.md#6-機能結合シナリオ)、[F-19-E2E02](features/f-19-login.md#6-機能結合シナリオ)、[F-20-E2E01](features/f-20-logout.md#6-機能結合シナリオ) | HTTP・Playwright |
| ST-03 | C-03 | 空の試験DBに初回投入 | 一覧と全12件の詳細を開き、承認済みの投入データと照合 | 001〜012の番号と名前が一致し全件星なし。完成個数、効果、必要素材と個数、各入手先が揃う | [F-01-IT01](features/f-01-recipe-list.md#6-機能結合シナリオ)、[F-03-IT01](features/f-03-recipe-detail.md#6-機能結合シナリオ) | DB・Playwright |
| ST-04 | C-04 | 編集前の初期12件 | 5カテゴリを順に選択 | 回復4、補助2、罠2、調合素材2、その他2。合計12 | [F-08-IT01](features/f-08-category-filter.md#6-機能結合シナリオ) | HTTP・DB |
| ST-05 | C-05 | 初回投入の版を適用済み | 001のメモを編集し002を削除、試験用のアプリとブラウザを再起動して再取得。別試行では全件削除後に確認 | 変更が残り、削除分は復活しない。初期データの適用済み版と件数を照合できる | [F-04-IT06](features/f-04-recipe-edit.md#6-機能結合シナリオ)、[F-05-IT02](features/f-05-recipe-delete.md#6-機能結合シナリオ) | ローカルDB・起動確認 |
| ST-06 | C-06 | 初期12件の投入後、追加登録なし | 回復薬に薬草2個で登録し一覧から開く。完成個数を編集し削除、同配合を登録 | 013の詳細に薬草2個、編集後も013。確定後に消え、次は014 | [F-02-IT01](features/f-02-recipe-create.md#6-機能結合シナリオ)、[F-04-E2E01](features/f-04-recipe-edit.md#6-機能結合シナリオ)、[F-05-E2E01](features/f-05-recipe-delete.md#6-機能結合シナリオ) | Playwright・DB |
| ST-07 | C-07 | 回復薬に001と013がある | 一度キャンセルし、013、最後に001の削除を確定 | キャンセルで両方残る。1件目の確定で001だけが残り、最後の確定で001の作り方と完成品情報が消える。兼用素材と薬草、各入手先を維持 | [F-05-UT01](features/f-05-recipe-delete.md#5-ローカル自動テスト)、[F-05-IT01](features/f-05-recipe-delete.md#6-機能結合シナリオ)、[F-05-IT04](features/f-05-recipe-delete.md#6-機能結合シナリオ) | Playwright・DB |
| ST-08 | C-08 | 初期12件 | 完成品名「回復薬」に素材「薬草」を追加し、素材指定を解除 | 001と002、001のみ、元の2件の順。間接使用を含めない | [F-06-IT01](features/f-06-product-search.md#6-機能結合シナリオ)、[F-07-E2E01](features/f-07-ingredient-search.md#6-機能結合シナリオ) | Playwright |
| ST-09 | C-09 | 初期12件。別試行で同時刻の行を準備 | 初回の順を確認し、名前とカテゴリを維持して新着順に切り替える | 初回は番号昇順、新着順は登録日時降順、同時刻は番号降順。条件は残る | [F-08-E2E01](features/f-08-category-filter.md#6-機能結合シナリオ)、[F-09-IT01](features/f-09-recipe-sort.md#6-機能結合シナリオ)、[F-09-E2E01](features/f-09-recipe-sort.md#6-機能結合シナリオ) | Playwright・DB |
| ST-10 | C-10 | 星なしの一覧 | 一覧から001、詳細から002に星を付け、1回でマイリストを開き検索・分類・並べ替え後に解除 | 星付きだけが表示され、解除した行は通常一覧に残る。最後の解除と条件による0件の案内が異なる | [F-10-E2E01](features/f-10-favorite-add.md#6-機能結合シナリオ)、[F-11-E2E01](features/f-11-favorite-remove.md#6-機能結合シナリオ)、[F-12-E2E01](features/f-12-favorites.md#6-機能結合シナリオ) | Playwright |
| ST-11 | C-11 | 未登録名と完成品だけの項目を用意 | 名前だけの素材を入力し、取り消し・途中失敗・成功を独立して実行。成功後に検索し改名 | 取り消しと失敗は残存0件。成功後だけ検索・編集できる。完成品だけのものは出ない | [F-13-IT01](features/f-13-material-list.md#6-機能結合シナリオ)、[F-14-IT01](features/f-14-material-create.md#6-機能結合シナリオ)、[F-14-E2E01](features/f-14-material-create.md#6-機能結合シナリオ)、[F-15-IT01](features/f-15-material-edit.md#6-機能結合シナリオ) | Playwright・DB |
| ST-12 | C-12 | 入手先2件のハチミツ | メモだけの入手先を追加し、その1件を編集して削除 | メモだけでも保存でき、元の2件のIDと内容は同じ。親の版だけが各変更で進む | [F-17-IT01](features/f-17-material-sources.md#6-機能結合シナリオ)、[F-17-MT01](features/f-17-material-sources.md#8-手動確認) | HTTP・DB・実機 |
| ST-13 | C-13 | 回復薬は素材兼用、ハチミツは002・005で使用 | 回復薬を素材側と完成品側から順に改名。ハチミツの入手先を1件編集して使用先を開き直す | 改名は001と002に、入手先は002と005に反映。素材の必要個数は維持 | [F-04-E2E01](features/f-04-recipe-edit.md#6-機能結合シナリオ)、[F-15-IT01](features/f-15-material-edit.md#6-機能結合シナリオ)、[F-17-E2E01](features/f-17-material-sources.md#6-機能結合シナリオ) | Playwright・DB |
| ST-14 | C-14 | 001は薬草1個、002は回復薬を使用 | 002から回復薬、001、薬草をたどる。薬草1個の重複拒否を確認後、薬草2個で登録し、013を選んでカテゴリ・効果・完成個数・メモ・星を変更 | 入手先まで進み戻れる。重複は001を示して拒否。2件から選べ、カテゴリ・効果は共通、完成個数・配合・メモ・星は個別 | [F-18-E2E01](features/f-18-recipe-navigation.md#6-機能結合シナリオ)、[F-18-IT01](features/f-18-recipe-navigation.md#6-機能結合シナリオ)、[F-02-E2E01](features/f-02-recipe-create.md#6-機能結合シナリオ)、[F-04-IT01](features/f-04-recipe-edit.md#6-機能結合シナリオ)、[F-10-IT01](features/f-10-favorite-add.md#6-機能結合シナリオ)、[F-11-IT01](features/f-11-favorite-remove.md#6-機能結合シナリオ) | Playwright・DB |
| ST-15 | C-15 | 002だけが回復薬を使用 | 使用中の削除を試し、002の削除後に素材を検索して登録解除 | 使用中は拒否。未使用でも一覧に残り、解除すると入手先も消える。001は開ける | [F-16-IT01](features/f-16-material-delete.md#6-機能結合シナリオ)、[F-16-IT03](features/f-16-material-delete.md#6-機能結合シナリオ)、[F-16-E2E01](features/f-16-material-delete.md#6-機能結合シナリオ) | HTTP・DB・Playwright |
| ST-16 | C-16 | 登録の入力を1項目ずつ変更 | 必須漏れ、空白名、0・負数・小数、書き込み失敗、応答消失、成功直後の読込失敗を別々に試す | 不備は保存不可。失敗理由と入力が残る。成否不明なら状況確認、成功済みなら詳細だけ再取得し登録は重複しない | [F-02-UT01](features/f-02-recipe-create.md#5-ローカル自動テスト)、[F-02-UT02](features/f-02-recipe-create.md#5-ローカル自動テスト)、[F-02-UT03](features/f-02-recipe-create.md#5-ローカル自動テスト)、[F-02-UT05](features/f-02-recipe-create.md#5-ローカル自動テスト)、[F-02-UT08](features/f-02-recipe-create.md#5-ローカル自動テスト)、[F-02-UT12](features/f-02-recipe-create.md#5-ローカル自動テスト)、[F-21-UT03](features/f-21-data-sharing.md#5-ローカル自動テスト)、[F-21-IT03](features/f-21-data-sharing.md#6-機能結合シナリオ) | Vue・HTTP・DB |
| ST-17 | C-17 | PCとスマホで同じ図鑑を開く | PCで登録し、スマホで再取得して星を付け、PCで再取得する。次に同じ版から片方が先に保存し他方が編集・削除を試す | 両方向で共有。先の変更が残り、後の操作は409。入力と最新値を比較できる | [F-21-IT02](features/f-21-data-sharing.md#6-機能結合シナリオ)、[F-21-E2E01](features/f-21-data-sharing.md#6-機能結合シナリオ)、[F-21-E2E02](features/f-21-data-sharing.md#6-機能結合シナリオ) | 2端末・DB |
| ST-18 | C-18 | 長い名前と編集中の入力あり | 390、1023、1024、1025、1280pxで表示。片手で検索・星を操作し、PCで確認画面をEscで閉じる | 1024pxから2列。選択と入力を保ち、重なりがない。タップ領域は44×44px以上、フォーカスは元に戻る | [F-01-MT01](features/f-01-recipe-list.md#8-手動確認)、[F-06-MT01](features/f-06-product-search.md#8-手動確認)、[F-10-MT01](features/f-10-favorite-add.md#8-手動確認)、[F-05-MT01](features/f-05-recipe-delete.md#8-手動確認) | 実機・キーボード |
| ST-19 | C-19 | 公開作業が別途承認され、公開用設定の確認が可能 | 外出先のスマホでHTTPSから一覧を確認。RDSの公開設定、接続元の制限、パスワード保存処理とログの確認記録を照合 | HTTPSで利用可能。DBは非公開。パスワードの平文保存がなく、ログに認証情報や入力本文を残さない | [F-19-IT05](features/f-19-login.md#6-機能結合シナリオ)、[F-19-MT02](features/f-19-login.md#8-手動確認) | 公開環境・設定レビュー |

## 4. 判定と回帰確認

- **確認済み**　該当する全手順で期待した結果を確認し、ケースID、対象コミット、環境、実行方法、観測結果をIssueまたはPRに記録した。
- **不合格**　期待と異なる結果がある。再現条件と影響範囲を記し、修正後は同じ入力と期待値で再実行する。
- **検証保留**　未実装、環境未整備、実機未確認などで根拠が不足している。理由と再確認の時期を記す。未確認のケースが残る完成条件は確認済みにしない。

変更時は索引から同じ画面・API・データを使う機能と各品質仕様の回帰観点を調べる。設計書の機械的な検査は[PRの自動検証](project.md#9-pr-の自動検証とローカルでの確認)に従う。設計の意味と期待値の妥当性はレビューし、実際の動作は上記のテストで判定する。
