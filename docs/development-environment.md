# MHWildsCraftBook 開発環境設計書

**段階1では、Mac上で開発用と試験用のMySQLを独立して起動する。** [初回の準備と日々の作業](#4-初回の準備と日々の作業)に沿って、設定、証明書、DBの分離を確認できる。開発・試験・PRの検査にAWSアカウントや公開用の接続情報は使わない。

次の図とサービス表は[初版の完成時の構成](development-plan.md)を示す。現在のサービスは `db` のみ。画面は[操作モック](../README.md#操作モックを試す)で試せる。外出先での実機確認には[実演用のAWS環境](infrastructure.md)を使う。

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
| `db` | 3306 | MySQL。Macにポートを公開しない。開発用は名前付きボリューム、試験用は実行ごとに独立した512 MiB上限の `tmpfs` を使う |
| `migrate`・`account` | なし | DBの版を進める処理と、本人用アカウントを用意する処理を個別に起動する |
| `e2e` | なし | 試験時のみPlaywrightを起動し、独立したブラウザで2端末を再現する |

画面用ネットワークにNginx・Vite・API・試験時のPlaywrightを、DB用にAPI・MySQL・DB管理処理を接続する。どちらの環境でもブラウザは相対パス `/api/v1` を使う。APIのエラーをSPAのHTMLに置き換えない。

Composeの `healthcheck` でDBが接続を受け付けること、API・Viteが応答することを順に確認する。Nginxは両方の準備が整ってから起動する。APIの確認には認証情報を送らず、既存の `GET /api/v1/session` が未ログインを示す401を返すことを使う。DBの状態は別に調べる。

## 2. ツールと配置

[技術スタック定義書](tech-stack.md#2-採用技術とバージョン)を版の基準とする。Mac側にはGit、Linuxコンテナを動かせるDocker環境、Python 3.9以上、OpenSSL 3、Bashを用意する。Pythonの追加パッケージは不要。ターミナルで `openssl version` がOpenSSL 3を示すことを確認する。画面とAPIの実行環境は後続段階でコンテナ内にそろえる。

| 対象 | 採用版と固定方法 |
| --- | --- |
| コンテナ | 設計基準はDocker Engine 29.10.2。Macでは既存のEngine 29.10.1とCompose 5.8.1で確認。MySQLの版とダイジェストは `compose.yaml` で固定する |
| 画面 | Node.js 26.15.0、npm 11.21.3、Vue 3.5.47、TypeScript 7.0.2、Vite 8.4.2。`.nvmrc` とnpmのロックファイルを使う |
| API | Go 1.27.5、Gin 1.12.0。`go.mod` と `go.sum` で管理する |
| DB・配信 | MySQL 9.7.4、golang-migrate 4.20.1、Nginx 1.30.9。DB設定は[DB設計](database.md#2-テーブル定義の読み方)に合わせる |

2026年12月15日に[MySQLの公式配布情報](https://github.com/docker-library/official-images/blob/master/library/mysql)でLinuxのARM64とAMD64への対応を確認した。実起動の確認はApple Silicon上で行った。後続のイメージ・依存関係・ブラウザも採用時に両方への対応を調べる。

[既存の配置方針](architecture.md#2-リポジトリ構成)に次を加える。ルートでComposeを実行する。

```text
compose.yaml             共通のサービス、ネットワーク、起動条件
compose.dev.yaml         開発用DBの永続化
compose.test.yaml        試験用DBの一時保存
.env.example             設定名と説明のみ
scripts/local_env.py     環境の準備、起動前の検査、DB起動、分離確認
scripts/mysql_client.sh  DBコンテナ内での起動検査とSQL実行
frontend/                後続段階でVue、Dockerfile、ブラウザ試験を追加
backend/                 後続段階でGo、Dockerfile、cmd/api、cmd/account、migrationsを追加
infra/nginx/             後続段階で開発・試験・実演の振り分け設定を追加
```

## 3. HTTPSと設定

1. `init` は開発用の `localhost` と試験用の `nginx` に別々の自己署名証明書を作る。有効期間は365日。OpenSSLで署名、有効期間、ホスト名、秘密鍵との対応を確認する。Macの信頼設定は変更しない。試験ブラウザでの信頼設定とNginx経由のHTTPS確認は後続段階で行う。証明書検証は無効にしない。
2. `.env.example` に記載した設定名で `.env.development` と `.env.test` を生成する。パスワード、証明書、秘密鍵は `~/.config/mhwildscraftbook/` の下で `development` と `test` に分けて保管する。ファイルは所有者だけが読み書きできる状態で作成し、Gitとビルド対象から外す。DBには `MYSQL_ROOT_SECRET_FILE` が指すファイルだけを[Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)で渡す。
3. 起動前に設定ファイル、シェルの上書き、Dockerの接続先、Composeの展開結果を調べる。環境とDB名の不一致、外部DB指定、開発・試験でのパスワードや鍵の共有、ポート公開を拒否する。エラーには設定名と原因の区分だけを出す。

| 設定名（後続段階を含む） | 読み手と検査内容 |
| --- | --- |
| `APP_ENV`・`APP_ORIGIN` | 現在は環境区分を検査する。Go導入時にブラウザから見たHTTPSの配信元を加え、開発時は外側のポートも含める |
| `DB_HOST`・`DB_PORT`・`DB_NAME` | DB利用側で同じ環境のDBサービス・ポート・対象DBを確認する |
| `MYSQL_ROOT_SECRET_FILE` | コンテナ内での初期化とSQL確認専用。管理接続はコンテナ内のソケットに限定する |
| `DB_USER`・`DB_PASSWORD_FILE` | 後続段階でAPI、マイグレーション、アカウント管理に別々のDB権限を用意する。Goは指定したファイルから読み込む |
| `TLS_CERT_FILE`・`TLS_KEY_FILE` | Nginxだけが証明書と秘密鍵を読み込む。ホスト名・有効期間も確認する |
| `LOGIN_FAILURE_LIMIT`・`LOGIN_WINDOW_MINUTES`・`LOGIN_BLOCK_MINUTES` | Goで正の整数を検査する。初期設定は10分間で5回失敗すると5分間制限 |

VueにDB設定や秘密情報を渡さない。ログインを含む変更要求では配信元と専用ヘッダーを照合する。Cookieの `Secure` などの属性、30日の固定期限、ログの制限は[共通処理・セキュリティ設計](common-security.md)に従う。

## 4. 初回の準備と日々の作業

### 段階1で使えるコマンド

リポジトリのルートで上から順に実行する。Docker Desktopを起動し、ローカルのDockerコンテキストを使う。

| コマンド | 結果 |
| --- | --- |
| `python3 scripts/local_env.py init` | 初回設定と検査。既存の設定、鍵、認証情報は上書きしない |
| `python3 scripts/local_env.py check` | 両環境の設定と証明書を再検査する。コンテナは起動しない |
| `python3 scripts/local_env.py up` | 検査後に開発用 `mhw-dev` だけを起動し、SQLで設定を確認する。既存のコンテナを再利用する |
| `python3 scripts/local_env.py smoke` | 開発DBの稼働を確認し、新しい試験プロジェクトでDBを起動する。分離を確認するときだけ実行する |

通常は `up` だけでよい。開発データは名前付きボリュームで保持する。MySQLの初期化中に動く一時サーバーを除外してから、SQLの成功で準備完了を判定する。既存コンテナの作業ディレクトリやイメージが現在の構成と異なる場合は再作成せずに検査を止める。DBの文字コードは `utf8mb4`、照合順序は `utf8mb4_0900_bin`、時刻はUTC。

`smoke` はプロジェクト、ネットワーク、ポート、保存領域とDBの識別子を確認する。試験DBだけに確認用テーブルを作り、別の接続で読み直した後、開発DBにそのテーブルが存在しないことを確認する。業務用のテーブル作成と初期投入は段階3で行う。

**試験環境は確認後も稼働し、実行ごとに増える。** 起動前に表示される `mhw-test-` で始まる固有の名前を控える。終了時は `docker compose ls` で照合し、了承を得た試験プロジェクトのコンテナとネットワークだけを片付ける。試験DBの一時データはコンテナ停止時に失われる。開発用の `mhw-dev` とそのボリュームは対象外。

### 画面・APIと管理処理の実装後に使う操作例

以下は段階4以降の予定。`migrate` は版管理用、`account` は本人確認用の管理処理とする。通常起動ではどちらも実行しない。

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

PRでは[環境設定のテスト](quality/project.md#9-pr-の自動検証とローカルでの確認)にダミー設定を使う。実際のDBの起動と分離は手元で確認する。試験側は `--env-file .env.test`、実行ごとに固有の `-p`、`-f compose.yaml -f compose.test.yaml` を使う。開発側のオプションを併用しない。後続の結合・E2Eでは空の試験DBに同じ版を適用し、試験専用の本人用アカウントを別途用意する。書き込みを伴うケース間ではデータを分ける。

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
| 設定検査で止まる | 表示された項目にシェルの上書きがないか、環境とファイルが一致するかを確認する。接続先や認証情報はログに貼らない |
| 証明書の検査で止まる | OpenSSLの版、端末時刻、有効期間、対象環境と鍵の組み合わせを確認する。`init` は既存の証明書を更新しない |
| イメージが起動しない | 配布されているCPUアーキテクチャ、固定した版、ビルド対象を照合する |
| 画面を開けない・変更が反映されない | ホスト側ポートの競合、証明書の対象名、Viteの待受とWebSocketの中継を確認する |
| ログインで403・Cookieが届かない | HTTPS、外側のポートを含む配信元、専用ヘッダー、Cookie属性を照合する |
| DBに接続できない・版の適用が中断した | 選択したプロジェクト、DBの準備状態、適用済みの版と実データを確認する。再投入や版の強制変更は行わない |
| 試験結果が前回に左右される | 試験用のプロジェクト名、ボリューム、初期データ、ブラウザ状態の共有がないか確認する |
