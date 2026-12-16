# MHWildsCraftBook 開発環境設計書

アプリを使う場合は[初回の準備と日々の作業](#4-初回の準備と日々の作業)、第7段階の検証は[自動テストとCI](#5-自動テストとci)から始める。開発・試験・PRの検査にAWSアカウントや公開用の接続情報は使わない。

図は[初版の完成時の構成](development-plan.md)を示す。ブラウザ試験は後続段階で追加する。図鑑の操作は[操作モック](../README.md#操作モックを試す)で試せる。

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
| Playwright | なし | 試験用の画面ネットワーク内だけで起動する単発コンテナ。独立した2つのブラウザコンテキストで2端末の編集を再現する |

画面用ネットワークにNginx・Vite・API・試験時のPlaywrightを、DB用にAPI・MySQL・DB管理処理を接続する。どちらの環境でもブラウザは相対パス `/api/v1` を使う。APIのエラーをSPAのHTMLに置き換えない。

Composeの `healthcheck` でDB、API、Viteの応答を確認する。Nginxは両方のアプリの準備後に起動する。APIでは未ログイン時の `GET /api/v1/session` が401とJSONの `SESSION_REQUIRED`、リクエストID、キャッシュ禁止を返すことを検査する。

## 2. ツールと配置

[技術スタック定義書](tech-stack.md#2-採用技術とバージョン)を版の基準とする。Mac側にはGit、Linuxコンテナを動かせるDocker環境、Python 3.9以上、OpenSSL 3、Bashを用意する。ターミナルで `openssl version` がOpenSSL 3を示すことを確認する。NodeとGoはコンテナ内で実行する。

| 対象 | 採用版と固定方法 |
| --- | --- |
| コンテナ | 設計基準はDocker Engine 29.10.2。Macでは既存のEngine 29.10.1とCompose 5.8.1で確認。MySQLの版とダイジェストは `compose.yaml` で固定する |
| 画面 | Node.js 26.15.0、npm 11.21.3、Vue 3.5.47、TypeScript 7.0.2、Vite 8.4.2。`.nvmrc` とnpmのロックファイルを使う |
| API | Go 1.27.5、Gin 1.12.0。`go.mod` と `go.sum` で管理する |
| DB・配信 | MySQL 9.7.4、golang-migrate 4.20.1、Nginx 1.30.9。DB設定は[DB設計](database.md#2-テーブル定義の読み方)に合わせる |

MySQL、Node、Go、Nginxの公式イメージはLinuxのARM64とAMD64を含むマニフェストのダイジェストで固定する。MacではApple Silicon、PRではUbuntuのAMD64で確認する。

[既存の配置方針](architecture.md#2-リポジトリ構成)に次を加える。ルートでComposeを実行する。

```text
compose.yaml             共通のサービス、ネットワーク、起動条件
compose.dev.yaml         開発用DBの永続化
compose.test.yaml        試験用DBの一時保存
.env.example             設定名と説明のみ
scripts/local_env.py     環境の準備、起動前の検査、DB起動、分離確認
scripts/mysql_client.sh  DBコンテナ内での起動検査とSQL実行
scripts/app_db.py        開発DBの初回移行、初期値照合、認証・レシピ・素材用権限設定、アプリ起動
scripts/account.py       開発用の本人アカウント作成と全端末失効
scripts/verify_auth.py   新しい試験DBでのHTTPS・認証の結合確認
scripts/verify_db.py     一時DBでの正常系・異常系検証
scripts/verify_recipes.py  新規試験DBでのレシピ、素材、検索、星の検査
scripts/verify_stage7.py  第7段階の試験環境の準備、順次実行、片付け
scripts/stage7_sharing.py、stage7_performance.py  競合・永続化の検査、測定データの準備と集計
scripts/browser.cjs、recipes_browser.cjs、sharing.cjs、performance.cjs  Playwrightによる画面操作
e2e/                     試験専用イメージとPlaywrightの依存定義
frontend/                Vue、型検査、コンポーネントテスト、Dockerfile
backend/                 Go、Dockerfile、cmd/api、cmd/account、cmd/migrate、migrations
infra/nginx/             開発・試験用のHTTPSと振り分け設定
```

## 3. HTTPSと設定

1. `init` は開発用の `localhost` と試験用の `nginx` に別々の自己署名証明書を作る。有効期間は365日。OpenSSLで署名、有効期間、ホスト名、秘密鍵との対応を確認する。Macの信頼設定は変更しない。証明書検証は無効にしない。
2. `.env.example` に記載した設定名で `.env.development` と `.env.test` を生成する。パスワード、証明書、秘密鍵は `~/.config/mhwildscraftbook/` の下で `development` と `test` に分けて保管する。ファイルは所有者だけが読み書きできる状態で作成し、Gitとビルド対象から外す。DBには `MYSQL_ROOT_SECRET_FILE` が指すファイルだけを[Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)で渡す。
3. 起動前に設定ファイル、シェルの上書き、Dockerの接続先、Composeの展開結果を調べる。環境とDB名の不一致、外部DB指定、開発・試験でのパスワードや鍵の共有、ポート公開を拒否する。エラーには設定名と原因の区分だけを出す。

| 設定名（後続段階を含む） | 読み手と検査内容 |
| --- | --- |
| `APP_ENV`・`APP_ORIGIN` | API起動時に環境とHTTPSの配信元を照合する。開発側だけ外側のポートも含める |
| `DB_HOST`・`DB_PORT`・`DB_NAME` | DB利用側で同じ環境のDBサービス・ポート・対象DBを確認する |
| `MYSQL_ROOT_SECRET_FILE` | コンテナ内での初期化とSQL確認専用。管理接続はコンテナ内のソケットに限定する |
| `API_PASSWORD_FILE`・`MIGRATE_PASSWORD_FILE` | 環境・用途ごとに別の認証ファイルを使い、それぞれ1つだけ該当サービスに渡す |
| `DB_USER`・`DB_PASSWORD_FILE` | APIはカテゴリ・本人用アカウントの参照、セッション・必要素材明細・素材登録の参照・挿入・削除、共通名・完成品・作り方・入手先の参照・挿入・更新・削除を行う。移行とアカウント管理では管理用DBユーザーを使う。権限は対象DB内の表作成・参照・外部キー・挿入・削除 |
| `TLS_CERT_FILE`・`TLS_KEY_FILE` | Nginxだけが証明書と秘密鍵を読み込む。ホスト名・有効期間も確認する |
| `LOGIN_FAILURE_LIMIT`・`LOGIN_WINDOW_MINUTES`・`LOGIN_BLOCK_MINUTES` | ComposeでAPIに設定し、Goで正の整数を検査する。初期設定は10分間で5回失敗すると5分間制限 |

VueにDB設定や秘密情報を渡さない。ログインを含む変更要求では配信元と専用ヘッダーを照合する。Cookieの `Secure` などの属性、30日の固定期限、ログの制限は[共通処理・セキュリティ設計](common-security.md)に従う。

## 4. 初回の準備と日々の作業

### 設定・DBの準備

リポジトリのルートで上から順に実行する。Docker Desktopを起動し、ローカルのDockerコンテキストを使う。

| コマンド | 結果 |
| --- | --- |
| `python3 scripts/local_env.py init` | 初回設定と検査。第1段階の設定が一式そろっている場合にだけ、新しい3項目を末尾に追記する。既存の値、鍵、認証情報は上書きしない |
| `python3 scripts/local_env.py check` | 両環境の設定と証明書を再検査する。コンテナは起動しない |
| `python3 scripts/local_env.py up` | 検査後に開発用 `mhw-dev` だけを起動し、SQLで設定を確認する。既存のコンテナを再利用する |
| `python3 scripts/local_env.py smoke` | 開発DBの稼働を確認し、新しい試験プロジェクトでDBを起動する。分離を確認するときだけ実行する |

通常は `up` だけでよい。開発データは名前付きボリュームで保持する。MySQLの初期化中に動く一時サーバーを除外してから、SQLの成功で準備完了を判定する。既存コンテナの作業ディレクトリやイメージが現在の構成と異なる場合は再作成せずに検査を止める。DBの文字コードは `utf8mb4`、照合順序は `utf8mb4_0900_bin`、時刻はUTC。

`smoke` は試験DBだけに確認用テーブルを作り、別接続で読み直して開発DBに同名テーブルがないことを確認する。初期データの検証は次の手順を使う。

### 初回移行と通常起動

1. `python3 -B -u scripts/verify_db.py` で2つの独立した試験DBを起動する。正常系で移行、初期値、権限、制約、画面・API起動、Nginx設定、試験API再起動と再適用を検査する。異常系では版1に試験専用のトリガーを追加し、明細の挿入失敗で全9表に行が残らないことを確認する。
2. 試験が成功したら、空の開発DBに一度だけ `python3 -B scripts/app_db.py migrate` を実行する。対象を再確認してDBユーザーを用意し、[スキーマと初期投入](database.md#7-初期データの投入)を順に適用する。既存の表や同名ユーザーがある場合は停止する。失敗時は管理版と確定状況を照合し、版を強制変更しない。
3. 初回移行の最後に[初期データ](initial-data.md)と照合する。編集前かつ本人用アカウント作成前は `python3 -B scripts/app_db.py verify` でも読み取り確認できる。
4. [本人用アカウントとアプリの更新](#本人用アカウントとアプリの更新)を済ませる。通常は `python3 scripts/local_env.py up`、`python3 -B scripts/app_db.py start` の順に実行する。版2の適用を確認し、既存コンテナは再作成しない。APIはDBの設定を照合してから待ち受ける。Viteは開発時に画面のソースを読み取り専用でマウントする。

開発用証明書をこの通信だけで信頼し、HTMLの200と未ログイン時のAPIの401を確認する例。

```sh
for route in / /api/v1/session; do
  curl --cacert "$HOME/.config/mhwildscraftbook/development/server.crt" \
    --silent --show-error --output /dev/null --write-out '%{http_code} %{content_type}\n' \
    --proto-default https "localhost:8443$route"
done
```

**第7段階の専用コマンド以外は試験環境を自動で停止しない。** 起動前に表示される `mhw-test-` で始まる固有の名前を控える。終了時は `docker compose ls` で照合し、了承を得た試験プロジェクトのコンテナとネットワークだけを片付ける。試験DBの一時データはコンテナ停止時に失われる。開発用の `mhw-dev` とそのボリュームは対象外。

試験用MySQLは、2台分の負荷を抑えるため[試験用Compose](../compose.test.yaml)で1台当たりのメモリを512 MiBに制限する。この枠には一時ファイルのメモリ使用分も含まれる。InnoDBのバッファプールは32 MiB、ログバッファは8 MiB、REDOログ容量は16 MiBとする。開発DBには適用しない。

Goの検査・ビルドではパッケージの処理を直列にし、Goの並列実行数を2、プロセスごとのメモリ目標を256 MiBにする。これはビルド中の負荷を抑えるための設定で、コンテナ全体の使用量には上限を設けない。既存の試験環境がある場合は実行前に `docker stats --no-stream` で余力を確認する。

検査の最後に両DBへ再接続し、起動時のサーバー識別子と照合する。試験DBが途中で停止した場合は、`docker compose ls --all` と `docker stats --no-stream` で残っているプロジェクトと負荷を確認する。メモリ不足が解消したら新しい試験環境で最初から検査する。

### 本人用アカウントとアプリの更新

1. **既存の第3段階のDBだけ**、開発DB起動後に `python3 -B scripts/app_db.py enable-auth` を実行する。対象DB、版2、各テーブルとAPI用DBユーザーの存在を検査してから、本人確認とセッション管理の権限を設定する。新規DBでは初回移行時に設定する。既存データの再投入は不要。
2. **第3〜5段階で初期化したDB**では、権限変更の許可を得てから、開発DB起動後に `python3 -B scripts/app_db.py enable-recipes` を実行する。対象DB、版2の9表と既存のAPIユーザーを照合して表単位で付与する。第5段階の設定には `materials` の `DELETE`、`material_sources` の `INSERT`・`UPDATE`・`DELETE` が加わる。新規DBでは初回移行時に設定する。通常起動では権限を変更せず、既存DBの再移行・初期値の再投入も不要。
3. **本人用アカウントが未作成のときだけ**、ターミナルで `python3 -B scripts/account.py create` を実行する。ログインIDは1〜64文字、パスワードは空欄不可。入力は非表示で、空白を含めて照合する。管理用コンテナに標準入力で渡し、パスワードはArgon2idでハッシュ化する。アカウントが既にあれば中止する。
4. 第3・4段階の画面・APIコンテナが既にある場合は次のコマンドで更新する。起動中のアプリは更新中に一時的に利用できなくなる。DBは起動したまま、Nginxが変更後の接続先を参照するようにする。

```sh
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml up -d --build --no-deps --wait frontend api
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml up -d --no-deps --wait nginx
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml exec -T nginx nginx -s reload
```

- ログイン後はレシピ一覧に進む。ヘッダーのログアウトは操作したブラウザだけに適用する。初回投入時は一覧で001〜012を確認する。
- **全端末を失効させる場合のみ**、[紛失時の確認](common-security.md#端末を紛失したとき)を行い、`python3 -B scripts/account.py revoke-all` を実行する。開発用ログインIDを入力し、全端末への影響を確認して確定する。失効件数と残り0件を確認し、操作前の各端末で次の状態照会時に本人確認が必要になることを確認する。一般画面にはこの操作を設けない。
- Vueの変更はViteで反映する。Goの変更はAPIを再ビルドして起動し直す。依存や設定の変更時は対象イメージを再ビルドし、DB変更時は先に現在の版と未適用分を確認する。

日常の操作は上の `docker compose` から `-f compose.dev.yaml` までを共通にし、末尾を次のように替える。

| 場面 | 末尾の操作 | 確認点 |
| --- | --- | --- |
| 2回目以降 | `up -d --wait db frontend api nginx` | 編集内容と削除結果を保持し、全件削除後も再投入しない |
| Goの変更 | `up -d --build --wait api` | APIの応答と既存セッションを確認する |
| 状態・ログ | `ps`、`logs --tail 50 api nginx` | 稼働状態とリクエストIDで調べる。入力内容を出力しない |
| 作業終了 | `stop` | 開発用のDBボリュームを保持する |

## 5. 自動テストとCI

第7段階の試験だけを行う場合も、初回は `python3 -B scripts/local_env.py init` で開発・試験の設定を準備する。既存の環境では以下の検査から始める。開発DBの起動・移行・アカウント作成は不要。Dockerの空きメモリを2 GiB以上確保し、ほかの試験が終了してから実行する。

```sh
python3 -B scripts/local_env.py check
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml pull db nginx
docker build --progress=plain -t mhw-recipe-browser:local e2e
python3 -B -u scripts/verify_stage7.py
```

機能試験は既存のHTTP・DB、既存のブラウザ、同時保存・失効、端末間の共有・復帰の順に実行する。各回、固有の試験用Composeプロジェクトで権限を設定し、一時アカウントを作成する。認証情報は標準入力から渡す。試験用のAPIだけを再起動する。

性能はMacで以下を別途実行する。初回は専用イメージのビルド時に `libnss3-tools` を取得する。試験サーバーの証明書は使い捨てコンテナのChromium用にだけ登録する。Macの証明書設定やブラウザを操作しない。

```sh
python3 -B -u scripts/verify_stage7.py --performance
```

両コマンドは失敗時も今回のコンテナ、ネットワーク、専用イメージを片付け、終了を表示する。強制中断などで表示が出ない場合は[試験環境の照合](#4-初回の準備と日々の作業)を行う。共通イメージ、ビルドキャッシュ、別の試験、開発用リソースは保持する。

PRの[環境設定のテスト](quality/project.md#9-pr-の自動検証とローカルでの確認)にはダミー設定を使う。実DBと機能結合の各ジョブではランナー内に認証ファイルを生成する。試験側は `--env-file .env.test`、実行ごとに固有の `-p`、`-f compose.yaml -f compose.test.yaml` を使う。開発側のオプションを併用しない。

| 順 | コンテナ内での確認 | 合格の目安 |
| --- | --- | --- |
| 1 | 画面とVue型生成環境で `npm ci`、Oxlint、vue-tsc、tsc、Vitest・Vue Test Utils、ビルド | ログイン、一覧・詳細、検索、星、登録・編集・削除の表示と操作、型を検査でき、ビルドが成功する |
| 2 | APIで `gofmt -l .`、`go vet ./...`、`go test ./...`、`go build ./...` | 未整形ファイルがなく、設定検査・DB識別・HTTPエラー処理の検査が通る |
| 3 | 実MySQLでマイグレーション、制約、認証、再起動を検査 | 初期12件、HTTPS経由のログインと個別・一括失効、編集後の保持、失敗時の取り消し、適用中断後の停止が成立する |
| 4 | ローカルの隔離MySQL・HTTPSとPlaywrightでレシピを操作 | カテゴリと直接素材の検索、星、素材・入手先、登録・編集・削除、選択位置の保持、競合、期限切れ応答後の下書き復元を確認できる |

上記4項目と文書・設定、設計、[公開用ビルドとインフラ検証](operations/aws-demo.md)の計7ジョブをPRで検査する。AWSの権限は付与しない。[性能測定](quality/test-design.md#主要操作の性能測定)の結果と[第7段階の判定](quality/project.md#第7段階の端末間共有と総合テスト)をIssue・PRに記録する。スマホの片手操作と外出先からのHTTPSは実機で別途確認する。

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
