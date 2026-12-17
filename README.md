# MHWildsCraftBook

『モンスターハンターワイルズ』の調合レシピを管理する個人用のWeb図鑑です。PCで作り方を登録し、プレイ中はPCやスマートフォンで必要な素材と入手先を調べられます。

完成品名・素材・カテゴリで絞り込み、星を付けた作り方をマイリストにまとめられます。初期データはレシピ12件と素材17種類です。

[起動手順](docs/development-environment.md#4-初回の準備と日々の作業) ・ [操作モック](docs/ui-ux.md#操作モックを試す) ・ [資料一覧](#ドキュメント一覧)

## 操作デモ

### 完成品名と素材で絞り込む

![「回復薬」で検索し、素材に「ハチミツ」を選んで「回復薬グレート」に絞り込む](docs/assets/recipe-demo/search.gif)

### 作り方をたどって入手先を調べる

![「回復薬グレート」から「回復薬」の作り方を開き、薬草の採取場所を確認する](docs/assets/recipe-demo/ingredients.gif)

### 星を付けてマイリストに登録する

![「回復薬グレート」に星を付け、マイリストに切り替えて登録を確認する](docs/assets/recipe-demo/favorites.gif)

### レシピと新しい素材をまとめて登録する

![「秘薬」と新素材「マンドラゴラ」を登録し、新着順の先頭に「No. 013 秘薬」が表示されることを確認する](docs/assets/recipe-demo/new-recipe.gif)

## ドキュメント一覧

| 分野 | ドキュメント |
| --- | --- |
| 起動 | [初回準備と起動](docs/development-environment.md#4-初回の準備と日々の作業) · [更新](docs/development-environment.md#本人用アカウントとアプリの更新) · [困ったとき](docs/development-environment.md#6-困ったとき) |
| 操作 | [操作モック](docs/ui-ux.md#操作モックを試す) · [画面設計](docs/ui-ux.md) · [初期データ](docs/initial-data.md) |
| 仕様 | [要件定義](docs/requirements.md) · [開発計画](docs/development-plan.md) · [21機能の索引](docs/quality/test-design.md#1-機能索引) |
| 構成 | [採用技術](docs/tech-stack.md) · [全体設計](docs/architecture.md) · [開発環境](docs/development-environment.md) |
| 実装 | [API](docs/api.md) · [DB設計](docs/database.md) · [セキュリティ](docs/common-security.md) |
| 検証 | [試験と性能測定](docs/development-environment.md#5-自動テストとci) · [総合試験](docs/quality/test-design.md#3-完成条件と総合テスト) · [品質とCI](docs/quality/project.md) |
| 実演 | [AWS構成と費用](docs/infrastructure.md) · [実演手順](docs/operations/aws-demo.md) · [確認表](docs/operations/release-checklist.md) |
| 運用 | [監視](docs/operations/monitoring.md) · [復旧](docs/operations/recovery.md) · [リリース履歴](docs/workLog/release-history.md) |
