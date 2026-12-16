# プロジェクト品質チェック方針

## 1. 目的

ソフトウェア、運用ルール、ドキュメント、インフラの変更を、実装前からプッシュ前まで段階的に確認する。各工程の実行順と完了報告は [AGENTS.md の「開発中の確認」](../../AGENTS.md#開発中の確認) に従う。

品質チェックは、汎用的なフロントエンド、バックエンド、ドキュメント、セキュリティ、依存関係確認と、プロジェクト固有の設計方針、機能別の受け入れ条件を分けて扱う。

### 導入コース

選択中のコースは **Standard** です。導入先では、この行のコース名だけを書き換えて選択を残す。未指定時は Standard。全コースで同じスキルを使え、コースを変えても既存の設定やプロジェクト固有の必須条件は維持する。

| 工程 | Light（試作） | Standard（通常の開発） | Production（本番運用） |
| --- | --- | --- | --- |
| 基本ルール・変更に応じた品質とセキュリティの確認・回帰と再レビュー | 必須 | 必須 | 必須 |
| Git・機密情報保護フック | 任意 | 推奨 | 推奨 |
| CI・リリース確認・監視・復旧計画 | 任意 | 推奨 | 必須 |
| 性能確認 | 任意 | 任意 | 必須 |

コースは導入する工程を選ぶ目安。下の実行モードは今回の変更をどこまで調べるかを決める。Light でも権限変更は広く調べ、Production でも誤字だけの修正で負荷試験を繰り返さない。Production の必須項目は[リリース時](../operations/release-checklist.md)に根拠を照合する。設定の自動変更や外部操作を許可するものではない。

## 2. チェック階層

| 階層 | 役割 |
| --- | --- |
| フロントエンド汎用チェック | ユーザー接点、画面、操作、クライアント側状態管理、共有UI、表示確認を扱う。 |
| バックエンド汎用チェック | サーバーサイド処理、データ永続化、データ移行、認証、認可、外部連携境界、シークレット境界を扱う。 |
| ドキュメント汎用チェック | Markdown、リンク、Mermaid、README、仕様docs、運用docsの整合性を扱う。 |
| セキュリティ汎用チェック | 認証、認可、secret、PII、ログ、入力境界、外部サービス境界、特権操作を扱う。 |
| 依存関係汎用チェック | 依存定義ファイル、lockfile、runtime、package manager、license、脆弱性、supply chainを扱う。 |
| プロジェクト固有チェック | 対象プロジェクトのアーキテクチャ、依存境界、外部環境、GitHub運用、リリース運用を扱う。 |
| 機能別チェック | 各機能の受け入れ条件、回帰観点、結合テスト観点を扱う。 |
| 機能結合チェック | ローカル環境で複数層をまたぐ主要フローを確認する。 |

## 3. Skill関係図

この図はMermaid対応のMarkdownビューアで描画される。raw表示ではコードブロックとして表示される。

```mermaid
flowchart TD
  P["実装前・機能結合時"] --> F["feature-quality-check"]
  Q["実装中の変更単位ごと"] --> B["frontend-quality-check"]
  Q --> C["backend-quality-check"]
  A["pre-push-quality-gate"] --> B
  A --> C
  A --> D["docs-quality-check"]
  A --> E["project-quality-check"]
  A --> F
  A --> K["security-quality-check"]
  A --> L["dependency-quality-check"]
  A -->|性能に影響| T["performance-quality-check"]
  S["CIの導入・更新"] --> U["ci-setup"]
  R["公開前後"] --> V["release-quality-check"]
  V -->|測定が必要| T
  F --> G["docs/quality/feature-template.md"]
  F --> H["docs/quality/features/<slug>.md"]
  E --> I["AGENTS.md"]
  E --> J["docs/quality/project.md"]
  E --> M["docs/architecture.md"]
  F --> N["docs/feature-template.md"]
  L --> K
```

各工程で変更に関係するスキルを選び、[`feature-quality-check`](../../.codex/skills/feature-quality-check/SKILL.md) で合意済みの受け入れ条件を確認する。機能ごとの確認先は[機能索引](test-design.md#1-機能索引)を参照する。

## 4. 実行モード

| モード | 用途 | 内容 |
| --- | --- | --- |
| `changed` | 実装中の変更単位ごと・通常のプッシュ前確認 | 変更に関係するチェックと、影響する利用側の確認を実行する。 |
| `all` | 大きめの変更、共有契約変更、リリース前 | 設定済み領域全体の静的チェック、単体テスト、ビルド、docs確認を実行する。 |
| `full` | 認証、権限、永続化、主要フロー、外部連携、依存基盤変更時 | `all` に加え、ローカル実行環境、結合テスト、E2E / スモーク確認を実行する。 |

通常は `changed` を標準にする。ただし、共通契約、認証、権限、永続化、CI、依存関係、実行時設定、アーキテクチャ方針を変更した場合は、差分が小さくても確認範囲を広げる。

| 変更例 | 選択と確認先 |
| --- | --- |
| 誤字、画面の余白だけ | `changed` で関連リンク、または該当画面の表示と操作 |
| 局所的な不具合修正 | `changed` で再現、修正後の結果、同じ原因が及ぶ箇所 |
| 複数の利用先を持つ共通処理、CI設定 | `all` で利用側、関連テストと設定の整合性 |
| 認証、決済、データ移行、主要フローや依存基盤の変更 | `full` でローカルの結合・回帰確認まで |

複数に該当すれば必要な範囲を合わせ、同じ確認は一度にまとめる。影響が不明なら利用先を調べて範囲を広げる。検証履歴の再利用は[プッシュ前の確認手順](../../.codex/skills/pre-push-quality-gate/SKILL.md)に従う。

## 5. 変更範囲ごとの確認

| 変更範囲 | 主な確認 |
| --- | --- |
| フロントエンド / ユーザー接点 | 構文、型、静的解析、単体/コンポーネントテスト、ビルド、主要画面の表示、アクセシビリティ、レスポンシブ、デバッグ出力。 |
| サーバーサイド / データ | 入出力契約、validation、永続化スキーマ、データ移行、認証認可、権限境界、外部連携失敗時、シークレット露出。 |
| 共有モジュール | public interface / API、型、schema、生成物、利用側への影響、互換性。 |
| セキュリティ | 認証、認可、secret、PII、入力検証、ログ、監査、webhook、外部サービス境界、特権credential。 |
| 依存関係 | 依存定義ファイル、lockfile、runtime、package manager、license、脆弱性、postinstall、registry、binary download。 |
| ドキュメント | Markdown、リンク、Mermaid、README、仕様間の整合性、実装との矛盾。 |
| `.github/` | PRテンプレート、Issue / PR運用、レビュー運用、シークレットや外部サービス前提の混入。 |
| 依存関係 / 設定 | lockfile、build設定、runtime version、実行時設定、CI、配布/反映前提、既存コマンドへの影響。 |

## 6. プロジェクト固有ルールの追加

対象プロジェクトへコピーした後、必要に応じて次を追記する。

- 実行単位、モジュール構成、配布/運用構成。
- 表示/操作、domain、repository、service、adapter、infrastructureなどの依存境界。
- 認証、認可、管理者権限、tenant、user-owned dataの扱い。
- 外部サービス、永続化、ファイル/オブジェクト保管、queue、job/functionの境界。
- secret、公開可能key、ログ、個人情報、監査情報の扱い。
- release、検証環境、本番環境、実機確認の運用。
- プロジェクト固有の品質ゲートコマンド。

## 7. 機能別品質仕様

[機能索引と総合テスト設計書](test-design.md)から、[要件](../requirements.md#2-機能要件)の機能IDごとに1組の詳細設計と品質仕様を開ける。追加・変更するときは次の順で照合する。

1. [機能定義テンプレート](../feature-template.md) と [品質仕様テンプレート](feature-template.md) を使う。ファイル名は両方とも `f-01-recipe-list.md` のようにIDと短い英語名をハイフンでつなぐ。番号付きの第2階層見出しと表の列はテンプレートにそろえる。説明の追加には小見出しを使える。
2. 詳細設計の第6節に `F-01-AC01` の形式で受け入れ条件を定める。品質仕様の第5節に単体（UT）、第6節に結合（IT）とE2E、第8節に手動（MT）を記入する。ケースIDは `F-01-UT01` のように機能ID・区分・2桁の番号で識別する。各行は同じ機能の条件IDを1つ参照する。
3. 索引の機能名・確認先・画面・API・テーブルを確認する。詳細設計と品質仕様では[操作一覧](../api.md#1-操作一覧)に沿って、[06 GET `/recipes`](../api.md#5-レシピの検索と詳細)のように番号・メソッド・パスをリンクにする。
4. [完成条件](../requirements.md#52-完成条件)のID（C-01など）を[総合テスト](test-design.md#3-完成条件と総合テスト)の行（ST-01など）から参照し、関連ケースを該当の品質仕様の節へリンクする。既存のIDは並べ替えても維持する。

期待結果は実装前に定める。条件とケースが意味の上で一致するか、境界値や失敗時の期待結果が足りているかはレビューで確認する。実装後の実行記録は[判定と回帰確認](test-design.md#4-判定と回帰確認)に従う。

## 8. 品質チェックSkill定義

品質チェックに使うCodex Skillの正本は `.codex/skills/` に置く。

| Skill | 役割 |
| --- | --- |
| [`frontend-quality-check`](../../.codex/skills/frontend-quality-check/SKILL.md) | ユーザー接点汎用の静的解析、型検査（該当する場合）、test、ビルド、UIスモーク確認、アクセシビリティ観点を扱う。 |
| [`backend-quality-check`](../../.codex/skills/backend-quality-check/SKILL.md) | サーバーサイド/データ汎用の永続化、データ移行、認証、権限、インターフェース、外部サービス、シークレット境界を扱う。 |
| [`docs-quality-check`](../../.codex/skills/docs-quality-check/SKILL.md) | Markdown、リンク、Mermaid、README、仕様docsの整合性を扱う。 |
| [`security-quality-check`](../../.codex/skills/security-quality-check/SKILL.md) | 認証、認可、secret、PII、ログ、入力境界、特権credential、外部サービス境界を扱う。 |
| [`dependency-quality-check`](../../.codex/skills/dependency-quality-check/SKILL.md) | 依存関係、lockfile、runtime、package manager、license、脆弱性、supply chainを扱う。 |
| [`pre-push-quality-gate`](../../.codex/skills/pre-push-quality-gate/SKILL.md) | 変更全体を基に確認漏れと後続変更の影響を調べ、プッシュ前の最終確認をまとめる。 |
| [`project-quality-check`](../../.codex/skills/project-quality-check/SKILL.md) | プロジェクト固有の設計方針、依存境界、運用ルールを扱う。 |
| [`feature-quality-check`](../../.codex/skills/feature-quality-check/SKILL.md) | 受け入れ条件に基づく期待値、共通の検証基準、機能単位の結合・回帰確認を扱う。 |
| [`ci-setup`](../../.codex/skills/ci-setup/SKILL.md) | CIの導入・更新を依頼されたとき、導入先の検証コマンドに合わせて設定を作る。 |
| [`performance-quality-check`](../../.codex/skills/performance-quality-check/SKILL.md) | 性能への影響が見込まれる変更やリリースで、同じ条件での測定と目標の照合を行う。 |
| [`release-quality-check`](../../.codex/skills/release-quality-check/SKILL.md) | 公開前後の必須確認と未確認事項を整理し、段階ごとに判定する。 |

実際にCodexから利用する環境では、必要に応じて `.codex/skills/*` を `~/.codex/skills/` に同期する。Skillを変更する場合は、ローカルコピーだけを編集せず、repo内の `.codex/skills/` を更新してレビュー対象にする。

## 9. PR の自動検証とローカルでの確認

品質チェックスキルからは、まずリポジトリに定義済みのスクリプト、タスクランナー、言語やプラットフォームの標準コマンドを優先する。

[GitHub Actions の CI](../../.github/workflows/ci.yml) は、PR の作成・再オープン・作業ブランチへの追加 push 時に文書・設定・フック、機能設計・テスト設計、画面、API、実DB、端末間共有・総合テスト、公開用ビルド・HTTPS・自動解放・Terraformの7ジョブを実行する。変更ファイルにかかわらず全項目を対象とし、エラーがあれば該当ジョブが失敗する。

| 検証 | 対象 |
| --- | --- |
| 設定と構文 | `.codex/hooks.json` の構文と両フックの登録、`.codex/skills/` と `.github/workflows/` の YAML、`.codex/hooks/` と `ci/` の Python。 |
| ローカル開発環境 | `bash -n scripts/mysql_client.sh` と `python3 -I -B -S ci/test_local_env.py -v`。ダミー設定で開発・試験のComposeファイルを展開し、誤設定の拒否、初期化時の既存設定保護、書き込み先の分離を検査する。実際の環境ファイル・認証情報は使わず、コンテナを起動しない。 |
| ドキュメント | Git 管理下の Markdown にあるインライン形式の相対リンクと、`#` で始まる見出しへのリンク。外部 URL にはアクセスしない。 |
| 機能定義・品質仕様 | 要件とファイル名・表題の一致、相互リンク、テンプレートの必須節、未記入、条件IDとケースIDの形式・重複・対応漏れ。 |
| 総合テスト | 機能索引・詳細設計・品質仕様とAPI操作の対応、画面番号・テーブルの網羅、完成条件の対応漏れ、関連ケースの存在とリンク先の節。 |
| API・画面資料 | API設計書のJSON例の構文とコードブロックの終端、UI/UX設計書とワイヤーフレームの参照、SVGのXML構文・内部参照。描画とレイアウトは目視確認する。 |
| フック | Codex の認証・HTTP 設定を伴う作業ブランチへの通常の push が通り、設定の不足・重複、ヘルパーの不一致、main 宛てや強制 push は拒否されること。変更の破棄や環境ファイル・作業メモのコミットを防ぐ判定。模擬入力を使い、実際の push や認証ヘルパーの実行、変更の破棄、環境ファイルの読み取りは行わない。 |

Git、Python 3.9 以上、Ruby（標準の YAML ライブラリを含む）、Bash、Docker Compose が使える環境で、リポジトリのルートから実行する。新しい文書やリンク先は Git に追加してから確認する。

```sh
bash -n scripts/mysql_client.sh
python3 -I -B -S -m unittest discover -s ci -v
```

設計の検査だけを再実行するときは、次のコマンドを使う。[設計書の検査](../../ci/test_design.py) は実際の設計書と、不一致・重複・欠落などの異常例の両方を確認する。失敗時は出力されたファイル名と行番号またはIDから該当箇所を調べる。

```sh
python3 -I -B -S -m unittest discover -s ci -p 'test_design.py' -v
```

### 公開用ビルドとインフラの検査

[公開用の手元とCIの確認](../operations/aws-demo.md)を第7ジョブで行う。公開アプリは試験用CAと隔離DBで、環境定義はモックProviderで、IP返却と通知はメモリー上の代替処理で確認する。CIにAWS資格情報や実Stateへのアクセスを渡さない。実機・公開証明書・実サービスの通知・実Stateでの変更確認は[リリース確認表](../operations/release-checklist.md)に分ける。

### 画面・API・実DBの3ジョブ

リポジトリのルートから以下を実行する。画面では[2段階の型検査](../tech-stack.md#vueとtypescriptの型検査)、Oxlint、Vitest・Vue Test Utils、Viteビルドを実行する。Goではモジュールの整合性、gofmt、go vet、単体・HTTPテスト、ビルドを確認する。

```sh
docker build --progress=plain --target check -f frontend/Dockerfile .
docker build --progress=plain --target check -f backend/Dockerfile .
python3 -B scripts/local_env.py init
python3 -B -u scripts/verify_db.py
```

[実DBの検査](../../scripts/verify_db.py)は試験用の新規プロジェクトを2つ使用する。ローカルでは[確認後の取り扱い](../development-environment.md#4-初回の準備と日々の作業)を参照する。開発DBへの初期投入をCIから実行しない。

- 9表の定義、外部キー、索引、権限、[初期値](../initial-data.md)を照合し、制約違反の拒否、試験APIの再起動と再適用後の変更保持を確認する。
- 明細の投入を中断した別のDBで、全表の件数が0のまま、版2が中断状態で再適用されないことを確認する。
- 全検査の最後に両方の試験DBに再接続し、それぞれのサーバー識別子が起動時から変わっていないことを確認する。
- ST-01のHTTP・DB部分は、試験専用アカウントを作り、Nginx経由で画面の200、状態確認の401、固定期限、別々のCookieによる再ログイン・個別失効・一括失効を確認する。認証部分だけを再実行するときは `python3 -B -u scripts/verify_auth.py` で新規試験環境を1つ起動する。ブラウザの再起動、実機、編集中の復元はこの検査の対象外。
- 単独の認証試験では、開始時に開発DBが動いていれば終了時に同じコンテナと起動時刻を照合する。試験中に開発DBが停止・再起動した場合は、認証の各項目が成功しても環境全体の確認は不合格とする。
- ST-03・04・05のDB部分に加え、レシピ基本機能は次の試験で確認する。

### 第5段階のレシピ試験

画面の検査には、一覧・詳細の選択、登録と編集の入力検証、削除の取り消し、二重送信防止、保存結果の再照会、期限切れ後の下書き復元を含める。Goの検査では、API 04〜10の未認証時の拒否、入力形式、重複判定、役割の兼用、版照合、削除範囲を調べる。テスト用の応答で検査した結果と、実際のMySQL・ブラウザを使った結果を分けて記録する。

次の2つの試験は個別に再実行できる。試験DBの権限設定と試験アカウントでのログインが許可された環境で行う。先に[試験用イメージ](../../e2e/Dockerfile)を用意し、HTTP試験とブラウザ試験を順に実行する。Playwrightはアプリから独立した[依存定義](../../e2e/package.json)とロックファイルで版を固定する。

```sh
docker build --progress=plain -t mhw-recipe-browser:local e2e
python3 -B -u scripts/verify_recipes.py
python3 -B -u scripts/verify_recipes.py --browser
```

- 各回で新しい試験プロジェクトを1つ起動する。DBイメージはローカルに用意しておく。試験前にDockerの利用可能メモリを読み、2 GiB未満では起動を見送る。終了時に開発DBのコンテナと起動日時を照合する。試験プロジェクトは自動停止しない。[起動と試験環境の扱い](../development-environment.md#4-初回の準備と日々の作業)も参照。
- [HTTP試験](../../scripts/verify_recipes.py)は隔離MySQLとHTTPSを使用する。初期データ、配合重複、013の編集と削除、014の再登録、共有情報、付け替え、競合によるロールバック、試験APIの再起動後の保持を検査する。
- [ブラウザ試験](../../scripts/recipes_browser.cjs)は試験用の画面ネットワーク内でヘッドレスChromiumを使用する。通信をNode.jsで中継し、試験用の証明書を検証する。390・1023・1024・1025・1280pxでの表示と入力、独立した2つのブラウザコンテキスト間の競合を確認する。下書き復元ではPATCHへの401応答だけを模擬し、再ログインと最新値の取得は実際のAPIで行う。実機や実時間の期限経過は別に確認する。

### 第6段階の素材管理・検索・マイリスト試験

[レシピ試験](#第5段階のレシピ試験)と同じコマンドで第5段階の回帰と第6段階を続けて検査する。版2の9表を使い、実DBの試験では `check_privileges` でAPI用ユーザーの表別権限を照合する。既存DBの更新は[開発環境の手順](../development-environment.md#本人用アカウントとアプリの更新)に従う。

| 検査 | 確認内容 |
| --- | --- |
| Vue・Goの `check` | 変換中の入力、遅い応答、絞り込み外の詳細、候補消失、星の二重送信、版と同値、入手先の親子ID・入力上限・エリア0、応答消失、認証切れ後の下書き |
| 隔離MySQL・HTTPS | ST-04・08〜15のAPI部分。カテゴリ4・2・2・2・2件、直接素材だけの検索、同時刻の番号降順、星と独立した版、初期17素材、作り方候補、使用中の拒否、兼用の保持、入手先の追加・置換・削除と002・005の再取得 |
| Playwright | 「回復薬」2件から「薬草」で1件、解除して2件。星の登録と解除、空表示、002から薬草までの往復と復元、複数配合の選択、ハチミツの編集、兼用素材の削除、5幅での表示・操作 |

### 第7段階の端末間共有と総合テスト

[準備と片付け](../development-environment.md#5-自動テストとci)を確認する。CIの6つ目のジョブと手元で `python3 -B -u scripts/verify_stage7.py` を実行する。[実行スクリプト](../../scripts/verify_stage7.py)は第5・6段階のHTTP・ブラウザ試験を先に実行し、続いて[別接続でのDB照合](../../scripts/stage7_sharing.py)と[端末間の画面操作](../../scripts/sharing.cjs)を検査する。試験ごとに空のDBから開始する。

| [総合テスト](test-design.md#3-完成条件と総合テスト) | ローカルの観測点 |
| --- | --- |
| ST-01・02 | ブラウザを開き直した際の固定期限、未ログイン・期限経過後のAPI 02〜18、同じタブでの入力復元と再読込時の破棄、同じブラウザと別端末のログアウト範囲 |
| ST-03〜07 | 初期12件と各素材・入手先、5分類、番号・別配合・兼用素材の保持。全件削除と初期投入中断は実DBジョブの結果も使う |
| ST-08〜10 | 直接素材と完成品の複合検索、同時刻の並び、一覧・詳細の星とマイリスト、0件の案内 |
| ST-11〜15 | 新素材の取消・途中失敗・確定、素材と入手先の全使用先への反映、別配合との共有範囲、使用中・未使用の削除制限 |
| ST-16・17 | 不正な入力、DB確定前の失敗、確定後に応答だけを遮断、成功後の詳細取得失敗。送信回数と保存行を照合。端末間の星・同時登録・更新・削除と素材の競合 |
| ST-18 | 390・1023・1024・1025・1280pxでの選択、長い名前と入力の保持、検索と星の領域、Tab・Escとフォーカス復帰 |

実際のDBとHTTPを使った結果、試験用の応答や時計を用いた結果、実機分を区別する。試験DBの固定期限は登録時刻と比較する。編集中の期限経過はChromiumの時計を進めて再現し、再ログインと最新値の取得には実APIを使う。各条件を確認済み・検証保留・不合格に分けてIssue・PRに記録する。

### Macでの性能測定

`python3 -B -u scripts/verify_stage7.py --performance` は[測定設計](test-design.md#主要操作の性能測定)に従い、CIや機能試験から独立して実行する。[準備・集計](../../scripts/stage7_performance.py)は試験DBにだけ合成データを追加する。PT-01〜07を順に、PT-08〜10は各操作を別のブラウザで測る。書き込み後は対象行を戻し、件数と版を確認する。採番済みの番号は再利用しない。

- [計測処理](../../scripts/performance.cjs)は通常キャッシュのChromiumからNginxへ直接接続する。クリックまたは変換確定イベントから結果を照合し、次の描画フレームでも正しい表示を確認するまでを同じ時計で測る。検索には変換確定イベントを生成する。
- 予行を除き各20回。PT-01〜05は1秒、PT-06〜10は2秒を含む。19回以上達成で合格。エラーとタイムアウトは未達に数え、機能の異常も別途記録する。結果がそろわなければ検証保留。集計と片付け対象の判定は[自動テスト](../../ci/test_stage7.py)でも確認する。

### 後続の確認

| 対象 | 追加予定の検証 |
| --- | --- |
| 実機 | [対応環境の確認](test-design.md#対応環境の確認)に沿ってMacのChromeとSafariでST-01・06・08・17・18、iPhoneのSafariで再表示・片手操作・日本語入力・保存・個別ログアウトと双方向共有。各機能の手動確認、読み上げも別途記録 |
| ST-19 | 第8段階で承認済みの公開環境に限り、外出先からのHTTPS、公開範囲と運用設定を[リリース確認表](../operations/release-checklist.md)で確認 |
| インフラ | Terraformの形式・構文検査 |

ローカル実行環境、E2E、実機確認、外部サービス連携を実行しない場合は、未実行理由と残るリスクを報告する。
