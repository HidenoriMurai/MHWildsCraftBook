# MHWildsCraftBook 開発環境設計書

[初回準備・通常起動](#4-初回の準備と日々の作業) ・ [既存環境の更新](#本人用アカウントとアプリの更新) ・ [自動テストと性能測定](#5-自動テストとci) ・ [困ったとき](#6-困ったとき)

開発・試験・PRの検査にAWSのアカウントや公開用の接続情報は不要。画面だけ試す場合は[操作モック](ui-ux.md#操作モックを試す)を使う。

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

MacにはGit、Docker Desktop（Linuxコンテナ・Compose）、Python 3.9以上、OpenSSL 3、Bashを用意する。`openssl version` で3系を確認する。Node.jsとGoはコンテナ内で動く。

[採用バージョン](tech-stack.md#2-採用技術とバージョン)に従い、MySQL・Node・Go・Nginxの公式イメージをダイジェストで固定する。MacではApple Silicon、PRではUbuntuのAMD64で検査する。Macでの確認環境はDocker Engine 29.10.1とCompose 5.8.1。

| 用途 | ファイル |
| --- | --- |
| サービス・ネットワーク | [共通構成](../compose.yaml)に[開発用の永続DB](../compose.dev.yaml)か[試験用の一時DB](../compose.test.yaml)を組み合わせる |
| 設定・起動 | [設定例](../.env.example) ・ [環境準備](../scripts/local_env.py) ・ [DB移行・アプリ起動](../scripts/app_db.py) ・ [アカウント管理](../scripts/account.py) |
| 単独試験 | [実DB](../scripts/verify_db.py) ・ [認証](../scripts/verify_auth.py) ・ [レシピ・素材](../scripts/verify_recipes.py) |
| 総合試験 | [実行・片付け](../scripts/verify_stage7.py) ・ [端末間共有](../scripts/stage7_sharing.py) ・ [性能測定](../scripts/stage7_performance.py) ・ [ブラウザ試験用イメージ](../e2e/Dockerfile) |

画面・API・インフラの配置は[リポジトリ構成](architecture.md#2-リポジトリ構成)を参照。

## 3. HTTPSと設定

1. `init` は開発用の `localhost` と試験用の `nginx` に別々の自己署名証明書を作る。有効期間は365日。OpenSSLで署名、有効期間、ホスト名、秘密鍵との対応を確認する。Macの信頼設定は変更しない。証明書検証は無効にしない。
2. `.env.example` に記載した設定名で `.env.development` と `.env.test` を生成する。パスワード、証明書、秘密鍵は `~/.config/mhwildscraftbook/` の下で `development` と `test` に分けて保管する。ファイルは所有者だけが読み書きできる状態で作成し、Gitとビルド対象から外す。DBには `MYSQL_ROOT_SECRET_FILE` が指すファイルだけを[Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)で渡す。
3. 起動前に設定ファイル、シェルの上書き、Dockerの接続先、Composeの展開結果を調べる。環境とDB名の不一致、外部DB指定、開発・試験でのパスワードや鍵の共有、ポート公開を拒否する。エラーには設定名と原因の区分だけを出す。

| 設定名 | 読み手と検査内容 |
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

[必要なツール](#2-ツールと配置)を用意し、Docker Desktopのローカル環境でリポジトリのルートから実行する。初期化済みなら[通常起動](#通常起動)、旧版からの移行は[既存環境の更新](#本人用アカウントとアプリの更新)へ進む。

### 初回のみ

**1. 設定を作り、開発DBを起動する。** `init` は既存の設定値・鍵・証明書を保持し、第1段階の設定には不足する3項目と用途別の認証ファイルを補う。Macの信頼設定は変更しない。

```sh
python3 scripts/local_env.py init
python3 scripts/local_env.py up
```

**2. 空の開発DBだけを初期化する。** 先に独立した2つのDBで[正常系・異常系](quality/project.md#画面api実dbの3ジョブ)を検査する。試験環境は自動停止しないため、表示される[プロジェクト名を控える](#試験環境の扱い)。

```sh
python3 -B -u scripts/verify_db.py && python3 -B scripts/app_db.py migrate
```

試験に成功すると、開発DBにユーザーを作り、[9表と初期データ](database.md#7-初期データの投入)を適用・照合する。既存の表や同名ユーザーがあれば中止する。失敗時は版とデータを照合し、版を強制変更しない。初期データを編集する前で、本人用アカウントも未作成なら `python3 -B scripts/app_db.py verify` で再照合できる。

**3. 本人用アカウントを作り、アプリを起動する。** ターミナルの非表示入力でログインID（1〜64文字）とパスワード（空欄不可、確認を含め2回）を入力する。既存アカウントは上書きしない。

```sh
python3 -B scripts/account.py create
python3 -B scripts/app_db.py start
```

### 通常起動

```sh
python3 scripts/local_env.py up
python3 -B scripts/app_db.py start
```

`up` で開発DBを起動し、SQLの疎通を確認する。`start` はDBの版2を確認して画面・API・Nginxを起動する。既存コンテナとデータを再利用する。初期データの再投入、権限設定、アカウント作成は不要。

### 起動の確認

Macのブラウザで `localhost` のHTTPS（8443番）を開く。初回ログイン後は一覧に001〜012が並ぶ。自己署名証明書で警告が出る場合は、次の通信だけに開発用証明書を指定し、画面の200と未ログイン時のAPIの401を確認する。

```sh
for route in / /api/v1/session; do
  curl --cacert "$HOME/.config/mhwildscraftbook/development/server.crt" \
    --silent --show-error --output /dev/null --write-out '%{http_code} %{content_type}\n' \
    --proto-default https "localhost:8443$route"
done
```

### 本人用アカウントとアプリの更新

開発DBを `python3 scripts/local_env.py up` で起動する。旧版のDBは権限変更の承認を得て、該当する行を上から実行する。各処理は版2の9表と既存のAPI用ユーザーを照合する。再移行や初期値の再投入は行わない。

| 初期化した時期 | 実行するコマンド | 追加するAPI権限 |
| --- | --- | --- |
| 第3段階のみ | `python3 -B scripts/app_db.py enable-auth` | 本人確認とセッション管理 |
| 第3〜5段階 | `python3 -B scripts/app_db.py enable-recipes` | レシピ・素材・入手先。第5段階からは素材の削除と入手先の追加・更新・削除が差分 |
| 第6段階以降 | 不要 | 初回移行で設定済み |

- アカウントがなければ[初回の手順3](#初回のみ)で作成する。入力は標準入力から管理用コンテナに渡し、空白を含めて照合する。パスワードはArgon2idでハッシュ化する。
- 通常のログアウトは同じブラウザの全タブに反映される。[端末紛失時](common-security.md#端末を紛失したとき)に全端末を失効する場合のみ、`python3 -B scripts/account.py revoke-all` で開発用IDと影響範囲を確認して確定する。失効件数・残り0件と、各端末の次の照会で再認証を求められることを確認する。

第3・4段階の画面・APIコンテナを更新する場合は、DBを起動したまま次を実行する。更新中は一時的にアプリを利用できない。

```sh
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml up -d --build --no-deps --wait frontend api
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml up -d --no-deps --wait nginx
docker compose --env-file .env.development -p mhw-dev -f compose.yaml -f compose.dev.yaml exec -T nginx nginx -s reload
```

Vueの変更はViteが反映する。Goや依存・設定の変更は対象イメージを再ビルドする。DB変更時は適用版と未適用分を先に確認する。

日常の操作では上の `docker compose` から `-f compose.dev.yaml` までを共通にし、末尾を次のように替える。

| 場面 | 末尾の操作 | 確認点 |
| --- | --- | --- |
| Goの変更 | `up -d --build --wait api` | APIの応答と既存セッション |
| 状態・ログ | `ps`、`logs --tail 50 api nginx` | 稼働状態とリクエストID。入力内容は出力しない |
| 作業終了 | `stop` | 開発用DBのボリュームを保持 |

### 試験環境の扱い

- `python3 scripts/local_env.py check` はコンテナを起動せず、設定・証明書・Compose構成を検査する。DBの分離確認には、開発DBの起動後に `python3 scripts/local_env.py smoke` を使う。試験DBだけに確認用テーブルを作り、別接続と開発DBから照合する。
- `smoke` と単独のDB・認証・レシピ試験は**自動停止しない**。`mhw-test-` で始まる今回の名前を控え、`docker compose ls` と照合する。承認された試験用コンテナとネットワークだけを片付ける。停止で試験データは消える。開発用の `mhw-dev` とそのボリュームは対象外。
- 試験用MySQLは1台512 MiB（一時ファイル込み）、バッファプール32 MiB、ログバッファ8 MiB、REDOログ16 MiB。Goのビルドはパッケージを直列処理し、並列数2、1プロセスのメモリ目標256 MiBとする。
- `verify_db.py` は試験の最後に両DBの識別子を起動時と照合する。途中で停止した場合は `docker compose ls --all` と `docker stats --no-stream` で負荷を調べ、メモリを確保して新しい環境でやり直す。

## 5. 自動テストとCI

初回は `python3 -B scripts/local_env.py init` で設定を用意する。開発DBの起動・移行・本人用アカウントは不要。ほかの試験の終了を待ち、Dockerの空きメモリを2 GiB以上確保する。

```sh
python3 -B scripts/local_env.py check
docker compose --env-file .env.test -f compose.yaml -f compose.test.yaml pull db nginx
docker build --progress=plain -t mhw-recipe-browser:local e2e
python3 -B -u scripts/verify_stage7.py
```

PRのCIと同じ順に、HTTP・実DB、ブラウザ、同時保存・失効、端末間共有・通信中断後の復帰を検査する。試験ごとに独立したプロジェクトに権限と一時アカウントを設定する。認証情報は標準入力で渡し、再起動は試験APIに限る。

Macでは別途、レシピ500件・素材500種類で[10操作](quality/test-design.md#主要操作の性能測定)を各20回測る。初回は専用イメージのビルド時に `libnss3-tools` を取得する。試験サーバーの証明書は使い捨てコンテナのChromium用にだけ登録する。Macの証明書設定やブラウザを操作しない。

```sh
python3 -B -u scripts/verify_stage7.py --performance
```

両コマンドは失敗時も今回のコンテナ、ネットワーク、専用イメージを片付け、終了を表示する。強制中断などで表示が出ない場合は[試験環境の照合](#試験環境の扱い)を行う。共通イメージ、ビルドキャッシュ、別の試験、開発用リソースは保持する。

[PRの全7ジョブと個別の再実行](quality/project.md#9-pr-の自動検証とローカルでの確認)にはAWS権限を渡さない。環境設定の検査にはダミー値、実DB・結合試験にはランナー内で作った認証ファイルを使う。試験では `--env-file .env.test`、固有の `-p`、`-f compose.yaml -f compose.test.yaml` を組み合わせ、開発用オプションを混ぜない。

[総合テスト](quality/project.md#第7段階の端末間共有と総合テスト)と性能の結果はIssue・PRに記録する。スマホの片手操作や外出先からのHTTPSは[実機での確認](quality/test-design.md#対応環境の確認)に分ける。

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
