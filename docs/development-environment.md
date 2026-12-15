# MHWildsCraftBook 開発環境設計書

**MacとDocker Composeだけで、画面からMySQLへの保存・再取得までを確認する。** 開発・試験・PRの検査にAWSアカウントや公開用の接続情報は使わない。外出先からの実機確認は[実演用のAWS環境](infrastructure.md)で行う。

本書のアプリ構成、ファイル名、起動コマンドは**次工程で実装する設計**。現時点で試せるのは[操作モック](../README.md#操作モックを試す)と[既存の自動検査](quality/project.md#9-pr-の自動検証とローカルでの確認)である。

## 1. 開発と試験の分け方

```mermaid
flowchart TD
    Browser["Macのブラウザ"]
    subgraph Dev["開発用のComposeプロジェクト"]
        N["Nginx"] -->|画面・変更通知| V["Vue / Vite"]
        N -->|/api/v1| A["Go / Gin"]
        A --> D[("開発用MySQL")]
        M["初回投入・版の更新"] --> D
    end
    subgraph Test["試験用のComposeプロジェクト"]
        P["Playwright"] -->|HTTPS| TN["Nginx"]
        TN -->|画面| TV["Vue / Vite"]
        TN -->|/api/v1| TA["Go / Gin"]
        TA --> T[("試験用MySQL")]
        I["初回投入・結合テスト"] --> T
    end
    Browser -->|HTTPS・8443| N
```

[Composeのプロジェクト名](https://docs.docker.com/compose/how-tos/project-name/)を開発と試験で分ける。同じサービス名でも接続先は各プロジェクト内に閉じる。試験は実行ごとに新しい名前を使い、CIでもジョブごとに分ける。ネットワーク、DBボリューム、認証情報は共有しない。

| サービス | コンテナ内のポート | 役割と接続先 |
| --- | --- | --- |
| `nginx` | 443 | 開発時だけMacのループバックの8443番へ公開。試験時はPlaywrightが内部から接続する |
| `frontend` | 5173 | ViteでVueを配信。Nginxが開発時の変更通知用WebSocketも中継する |
| `api` | 8080 | GinがNginxからの要求を受け、同じプロジェクトのDBを使う |
| `db` | 3306 | MySQL。開発データは名前付きボリュームで保持し、試験用領域は実行ごとに分ける |
| `migrate`・`account` | なし | DBの版を進める処理と、本人用アカウントを用意する処理を個別に起動する |
| `e2e` | なし | 試験時のみPlaywrightを起動し、独立したブラウザで2端末を再現する |

画面用ネットワークにNginx・Vite・API・試験時のPlaywrightを、DB用にAPI・MySQL・DB管理処理を接続する。どちらの環境でもブラウザは相対パス `/api/v1` を使う。APIのエラーをSPAのHTMLに置き換えない。

Composeの `healthcheck` でDBが接続を受け付けること、API・Viteが応答することを順に確認する。Nginxは両方の準備が整ってから起動する。APIの確認には認証情報を送らず、既存の `GET /api/v1/session` が未ログインを示す401を返すことを使う。DBの状態は別に調べる。

## 2. ツールと配置

[技術スタック定義書](tech-stack.md#2-採用技術とバージョン)を版の基準とする。Mac側にはGitとLinuxコンテナを動かせるDocker環境を用意する。開発用の実行環境をコンテナ内でそろえ、MacのNode.jsやGoの版に依存しない。

| 対象 | 採用版と固定方法 |
| --- | --- |
| コンテナ | Docker Engine 29.10.2、Docker Compose 5.8.1。サービスごとにDockerfileとイメージの版を固定する |
| 画面 | Node.js 26.15.0、npm 11.21.3、Vue 3.5.47、TypeScript 7.0.2、Vite 8.4.2。`.nvmrc` とnpmのロックファイルを使う |
| API | Go 1.27.5、Gin 1.12.0。`go.mod` と `go.sum` で管理する |
| DB・配信 | MySQL 9.7.4、golang-migrate 4.20.1、Nginx 1.30.9。DB設定は[DB設計](database.md#2-テーブル定義の読み方)に合わせる |

構築時にApple SiliconのLinux/ARM64とCIの実行環境で対象イメージ・依存関係・ブラウザの対応を確認する。入手できない版は、代替の互換性検証と技術スタックの更新を経て採用する。

[既存の配置方針](architecture.md#2-リポジトリ構成)に次を加える。ルートでComposeを実行する。

```text
compose.yaml             共通のサービス、ネットワーク、起動条件
compose.dev.yaml         Macへのポート公開、ソースのマウント、開発用の永続化
compose.test.yaml        試験用DB、試験ブラウザ、試験専用の設定
.env.example             設定名と説明のみ
frontend/                Vue、Dockerfile、ブラウザ試験
backend/                 Go、Dockerfile、cmd/api、cmd/account、migrations
infra/nginx/             開発・試験・実演の振り分け設定
```

## 3. HTTPSと設定

1. 開発用の証明書と鍵は端末ごとに用意する。Macで開くホスト名を証明書の対象に含め、信頼設定を変更する場合は事前に本人の許可を得る。試験は内部の配信名に合う別の証明書を用い、試験ブラウザ内で信頼させる。証明書検証を無効にしない。
2. `.env.example` を基に、開発用 `.env.development` と試験用 `.env.test` をGit管理外に用意する。実値を含むファイルや証明書の鍵をビルド対象からも外す。秘密情報はリポジトリ外のファイルから[Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)で必要なサービスにだけ渡す。
3. 起動前に対象プロジェクト、設定の区分と接続先の組み合わせを検査する。シェルからの上書きも含め、試験が開発用DBを指す場合や、ローカルで外部DBを指す場合は処理を止める。エラーには設定名と原因の区分だけを出す。

| 設定名（予定） | 読み手と検査内容 |
| --- | --- |
| `APP_ENV`・`APP_ORIGIN` | Goで環境区分と、ブラウザから見たHTTPSの配信元を確認する。開発時は外側のポートも含める |
| `DB_HOST`・`DB_PORT`・`DB_NAME` | DB利用側で同じ環境のDBサービス・ポート・対象DBを確認する |
| `DB_USER`・`DB_PASSWORD_FILE` | API、マイグレーション、アカウント管理で別々のDB権限を使用する。Goは指定したファイルから読み込む |
| `TLS_CERT_FILE`・`TLS_KEY_FILE` | Nginxだけが証明書と秘密鍵を読み込む。ホスト名・有効期間も確認する |
| `LOGIN_FAILURE_LIMIT`・`LOGIN_WINDOW_MINUTES`・`LOGIN_BLOCK_MINUTES` | Goで正の整数を検査する。初期設定は10分間で5回失敗すると5分間制限 |

VueにDB設定や秘密情報を渡さない。ログインを含む変更要求では配信元と専用ヘッダーを照合する。Cookieの `Secure` などの属性、30日の固定期限、ログの制限は[共通処理・セキュリティ設計](common-security.md)に従う。

## 4. 初回の準備と日々の作業

以下は**構築後の操作例**。`migrate` は版管理用、`account` は本人確認用の管理処理とする。通常起動ではどちらも実行しない。

```sh
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml build
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml up -d --wait db
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml run --rm migrate up
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml run --rm account create
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml up -d --wait frontend api nginx
```

- [DBの準備完了](https://docs.docker.com/compose/how-tos/startup-order/)を待ち、スキーマと初期データを[別の版で一度ずつ適用](database.md#7-初期データの投入)する。本人用アカウントは環境ごとに1件だけ用意し、既存なら上書きしない。パスワードを引数や履歴に残さない。
- ログイン後、001〜012の全件が星なしで、回復4件、ほか4カテゴリ各2件であることを確認する。初期値の照合には[初期データ定義書](initial-data.md)を使う。モックの仮データは投入しない。
- Vueの変更はViteで反映する。Goの変更はAPIを再ビルドして起動し直す。依存や設定の変更時は対象イメージを再ビルドし、DB変更時は先に現在の版と未適用分を確認する。

日常の操作は上の `docker compose` から `-f compose.dev.yaml` までを共通にし、末尾を次のように替える。

| 場面 | 末尾の操作 | 確認点 |
| --- | --- | --- |
| 2回目以降 | `up -d --wait db frontend api nginx` | 編集内容と削除結果を保持し、全件削除後も再投入しない |
| Goの変更 | `up -d --build --wait api` | APIの応答と既存セッションを確認する |
| 状態・ログ | `ps`、`logs --tail 50 api nginx` | 稼働状態とリクエストIDで調べる。入力内容を出力しない |
| 作業終了 | `stop` | 開発用のDBボリュームを保持する |

## 5. 自動テストとCI

試験側は `--env-file .env.test`、実行ごとに固有の `-p`、`-f compose.yaml -f compose.test.yaml` を使う。開発側のオプションを併用しない。結合・E2Eでは空の試験DBに同じ版を適用し、試験専用の本人用アカウントを別途用意する。書き込みを伴うケース間ではデータを分ける。試験終了時は対象プロジェクトを照合し、その試験専用のコンテナ・ボリュームだけを片付ける。

| 順 | コンテナ内で予定する確認 | 合格の目安 |
| --- | --- | --- |
| 1 | 画面で `npm ci`、Oxlint、vue-tsc、Vitest・Vue Test Utils、`npm run build` | 型、入力・表示、検索条件、ビルドを確認できる |
| 2 | APIで `gofmt -l .`、`go vet ./...`、`go test ./...`、`go build ./...` | 未整形ファイルがなく、Service・HTTPの成功と失敗を検査できる |
| 3 | 実MySQLでマイグレーション、制約、同時更新、再起動を検査 | 初期12件と編集後の保持、古い版の拒否、失敗時の取り消しが成立する |
| 4 | `e2e` でPlaywrightからNginx経由で操作 | ログイン、検索、保存、別端末相当の再取得、片方のログアウトを確認できる |

[総合テスト設計](quality/test-design.md#2-テスト環境と自動化)の順序と試験データを使う。[主要操作の性能測定](quality/test-design.md#主要操作の性能測定)には、機能試験と分けた試験用DBを用意する。スマホの片手操作と外出先からのHTTPSは実機で別途確認する。既存のGitHub Actionsの2ジョブを維持し、上記を手元で検証できた順に[PR検査](quality/project.md#9-pr-の自動検証とローカルでの確認)に追加する。PR用のジョブにAWSの権限を付与しない。

## 6. 困ったとき

| 症状 | 最初に確認すること |
| --- | --- |
| イメージが起動しない | 配布されているCPUアーキテクチャ、固定した版、ビルド対象を照合する |
| 画面を開けない・変更が反映されない | ホスト側ポートの競合、証明書の対象名、Viteの待受とWebSocketの中継を確認する |
| ログインで403・Cookieが届かない | HTTPS、外側のポートを含む配信元、専用ヘッダー、Cookie属性を照合する |
| DBに接続できない・版の適用が中断した | 選択したプロジェクト、DBの準備状態、適用済みの版と実データを確認する。再投入や版の強制変更は行わない |
| 試験結果が前回に左右される | 試験用のプロジェクト名、ボリューム、初期データ、ブラウザ状態の共有がないか確認する |
