# 初版の機能索引と総合テスト設計書

変更する機能が分かっているときは[機能索引](#1-機能索引)から詳細設計と品質仕様を開く。初版全体の判定には[完成条件と総合テスト](#3-完成条件と総合テスト)を使う。各段階の検査方法は[品質チェック方針](project.md#9-pr-の自動検証とローカルでの確認)を参照。確認結果は対応するIssue・PRに記録し、未実行の項目は**検証保留**とする。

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
2. 編集前に ST-03、04、08、09 の初期表示を調べる。番号・名称・分類・星、配合、効果、入手先を[初期データ定義書](../initial-data.md)と照合する。設計例のアイテムIDは固定せず応答から取得する。
3. 各ケースは独立したデータで開始する。初期の001は薬草1個、002は回復薬とハチミツ各1個。002と005は同じハチミツと入手先2件を参照する。013は初期12件に続けて試験用に追加する、薬草2個の別配合。番号を特定する例は先行採番がない状態に限る。
4. UT、IT、E2E の順に同じ条件を検証し、変更を伴うシナリオは試験データを分離する。競合は双方が読み終わってから片方の保存を確定する。応答消失は確定前の失敗と分け、要求数と再取得結果も見る。
5. 実機と公開環境の確認は環境が整った段階で行う。公開操作は[リリース確認表](../operations/release-checklist.md)に従い別途判断する。公開環境に試験データを投入しない。

### 対応環境の確認

[対応環境と想定規模](../requirements.md#対応環境と想定規模)に沿い、MacではChrome・Safariを別々に確認する。ST-06の登録・編集とST-08の検索に加え、ST-18の幅切り替えとキーボード操作を試す。iPhoneのSafariでは検索と星の操作、入力中のエラー表示、保存を実機で確認する。両端末でST-01の再表示・個別ログアウトとST-17の双方向の共有を確認する。時計の制御や管理側の一括失効、意図的な競合は隔離した試験環境で検証する。確認日、OSとブラウザのバージョン、画面幅、結果を残す。試験ブラウザだけで確認した時点では、実機分は検証保留とする。

### 主要操作の性能測定

[要件の時間目標](../requirements.md#主要操作の性能目標)を操作別に判定する。初回の測定結果が得られるまでは検証保留とする。機能テストと別に、[Macの試験用Compose](../development-environment.md#5-自動テストとci)だけで測定する。

1. **環境を固定する。** 試験用のPlaywrightでChromiumを幅1280px・高さ800pxで起動し、1人が1操作ずつ行う。Nginxから画面とAPI、試験用MySQLまで実際につなぐ。通常のブラウザキャッシュ設定で、通信の代替や速度制限は行わない。
2. **データを用意する。** [初期12件と素材17種類](../initial-data.md)に、試験素材001〜483と試験完成品001〜488の作り方を足す。追加の各素材にはメモだけの入手先を1件付ける。追加の完成品はカテゴリ「その他」、完成個数1、星なしとし、試験完成品001には試験素材001を1個、以降も同じ末尾番号の素材を1個ずつ使う。試験完成品484〜488には順に試験素材001〜005を使う。開始時の合計はレシピ500件、素材500種類。通常の初期投入や実演環境には試験用の行を含めない。
3. **同じ条件で繰り返す。** 各行を1回予行してから20回ずつ測る。準備操作と予行は計測外。毎回、開始時の画面・検索条件・データをそろえ、書き込みは試行ごとに独立したデータを使う。ログインの試行は毎回ログアウト済みから始める。
4. **画面で測る。** ブラウザ内の同じ時計で、下表の操作イベントから結果が描画されるまでの経過時間をミリ秒で記録する。通信、必要な再取得、描画を含める。古い表示や読込中の画面を終了点にしない。ログインと保存では、応答の成功も照合する。

| 測定ID | 操作・機能 | 開始 | 終了 |
| --- | --- | --- | --- |
| PT-01 | 一覧・F-01 | 条件なしのマイリストから「すべて」を押す | 500件の一覧と先頭の001が表示される |
| PT-02 | 一覧・F-13 | レシピ一覧で素材一覧へのボタンを押す | 素材500件の一覧が表示される |
| PT-03 | 検索・F-06 | 全件表示で完成品名「回復薬」の変換を確定する | 001・002の2件が表示される |
| PT-04 | 検索・F-07 | 「回復薬」の検索結果で素材候補の「薬草」を選ぶ | 001だけが表示される |
| PT-05 | 検索・F-13 | 素材一覧で「ハチミツ」の変換を確定する | 「ほか」の表示が付いたハチミツだけが残る |
| PT-06 | ログイン・F-19 | 試験用の入力を済ませ「ログイン」を押す | 本人確認後、500件の一覧と先頭の001が表示される |
| PT-07 | 保存・F-02 | 回復薬に薬草2個を指定して「別の作り方を追加」を押す | 発行された番号の詳細に薬草2個が表示される |
| PT-08 | 保存・F-04 | 001の完成個数を2にして「変更を保存」を押す | 再取得した001の詳細に完成個数2が表示される |
| PT-09 | 保存・F-15 | ハチミツの名前を「試験用ハチミツ」に変えて保存を押す | 同じ素材IDの詳細に変更後の名前が表示される |
| PT-10 | 保存・F-17 | ハチミツの先頭の入手先のメモを「試験用」に変えて保存を押す | 対象の行だけに新しいメモが反映される |

**判定**　測定IDごとに、正しい表示が目標時間以内なら1回と数える。境界値を含め、19回以上なら達成、18回以下なら未達。エラーやタイムアウトを除外せず、機能の不具合は時間の判定とは別に記録する。環境不備などで20回分の根拠がなければ検証保留とする。

**記録**　対象コミット、Macの機種とOS、DockerのCPU・メモリ割当、ブラウザの版、実行方法、測定ID、20回の結果、達成回数、成功時の中央値・最大値と失敗の内訳をIssueまたはPRに残す。初回を比較元とし、次回から同条件の中央値の差も示す。未達時は画面・API・DBのどこで時間がかかったかを調べ、同条件で再測定する。実演中の[遅延監視](../operations/monitoring.md#2-異常の目安と初動)は別に記録する。

## 3. 完成条件と総合テスト

[要件の完成条件](../requirements.md#52-完成条件)の C-01〜C-19 に対応する。[開発計画書](../development-plan.md#2-総合テストの実施時期)から実施時期を確認できる。各行は独立したシナリオ。関連ケースは手順の一部を詳しく調べるための参照先で、実機や運用設定の観測も含めて期待結果を判定する。

| 総合ID | 完成条件 | 前提 | 操作 | 期待結果 | 関連ケース | 確認方法 |
| --- | --- | --- | --- | --- | --- | --- |
| ST-01 | C-01 | PCとスマホの2ブラウザで本人確認 | ブラウザを閉じて再度開き、片方だけログアウトする。再ログイン後に隔離環境で全端末失効を確認 | 期限は最長30日で固定。一方の終了だけでは他方は有効。全端末失効後は両方で401、図鑑は残る | [F-19-IT01](features/f-19-login.md#6-機能結合シナリオ)、[F-19-IT04](features/f-19-login.md#6-機能結合シナリオ)、[F-20-IT01](features/f-20-logout.md#6-機能結合シナリオ) | 時計制御・2端末・DB |
| ST-02 | C-02 | 未ログイン、編集中、ログアウト後を個別に準備 | 参照・変更の可否を調べ、編集中に期限を迎えたら同じタブで再認証。別試行で再読み込みと明示ログアウト | 無効時は表示・変更できない。再認証した同じタブだけ入力を復元し、自動保存しない | [F-19-IT02](features/f-19-login.md#6-機能結合シナリオ)、[F-19-E2E01](features/f-19-login.md#6-機能結合シナリオ)、[F-19-E2E02](features/f-19-login.md#6-機能結合シナリオ)、[F-20-E2E01](features/f-20-logout.md#6-機能結合シナリオ) | HTTP・Playwright |
| ST-03 | C-03 | 空の試験DBに初回投入 | 一覧と全12件の詳細を開き、[作り方・入手先と投入件数](../initial-data.md)を照合 | 001〜012の番号と名前が一致し全件星なし。完成個数と効果が一致し、素材17種類・明細22件・入手先18件の内容が揃う | [F-01-IT01](features/f-01-recipe-list.md#6-機能結合シナリオ)、[F-03-IT01](features/f-03-recipe-detail.md#6-機能結合シナリオ) | DB・Playwright |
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
