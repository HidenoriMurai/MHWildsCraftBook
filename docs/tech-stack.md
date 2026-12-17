# MHWildsCraftBook 技術スタック定義書

初版では、**Vue 3とTypeScriptで画面を、GoとGinでREST APIを構築する**。MySQLにデータを保存し、AWSのインフラはTerraformで管理する。

[要件定義書](requirements.md)にある機能を一人で開発・運用できるよう、実務での利用実績がある技術を選んだ。採用バージョンの基準日は **2026年12月14日** とする。環境構築後にこの組み合わせでビルドと結合テストを行い、AWS上の動作も確認する。

## 1. システム構成

[開発と試験](development-environment.md)はMacのDocker Composeで行う。以下は[課題を実演する間だけのAWS構成](infrastructure.md)である。独自ドメインを取得せず、準備を含めて原則6時間、1回1米ドル・月12米ドル以内を目指す。

```mermaid
flowchart TD
    Browser["PC・スマートフォンのブラウザ"]
    Terraform["Terraform"]

    subgraph AWS["AWS 東京リージョン"]
        IP["実演用のElastic IP"]
        subgraph Network["VPC"]
            subgraph Public["パブリックサブネット"]
                subgraph App["EC2 / Ubuntu Server"]
                    Web["Nginx"]
                    Assets["Vueのビルド成果物"]
                    API["Go / Gin"]
                    Web -->|静的ファイルを読み込む| Assets
                    Web -->|REST APIへのリクエストを転送| API
                end
            end
            subgraph Private["プライベートサブネット群"]
                DB[("Amazon RDS / MySQL")]
            end
        end
        State["非公開のS3バケット"]
    end

    Browser <-->|HTTPS| IP
    IP <--> Web
    API -->|SQL| DB
    Terraform -.->|インフラを管理| Network
    Terraform -.->|Stateを保存・ロック| State
```

### 画面とAPIの連携

Nginxが同一オリジンで画面とAPIのリクエストを受け付ける。実演では固定IPに対応する証明書を使う。ブラウザはNginxが配信する静的ファイルを読み込み、Vueのシングルページアプリケーション（SPA）を実行する。画面とAPIはJSONでデータをやり取りする。

例えば、PCでレシピに星を付けると、VueがAPIに登録を依頼する。Go側でログイン状態と入力を確認し、MySQLに保存する。スマートフォンで一覧を開き直すと、APIから最新のお気に入りを取得できる。

### ログインとデータ保護

- 本人用のアカウントを1件用意し、IDとパスワードでログインする。パスワードはハッシュ化して保存する。
- サーバー側でセッションをMySQLに保存し、ブラウザにはセッションIDをCookieで渡す。ログアウト時に対象のセッションを無効化する。
- 個人データを扱うAPIではログインを必須とし、データを変更するリクエストにはCSRF対策を行う。

APIのパスとJSONの形式は[API設計書](api.md)、Argon2idによるパスワード保護、Cookieの属性、セッションの期限と失効は[共通処理・セキュリティ設計書](common-security.md#2-本人確認とセッション管理)を参照する。

## 2. 採用技術とバージョン

### フロントエンド

| 技術 | 採用バージョン | 用途・選定理由 |
| --- | --- | --- |
| [Vue.js](https://github.com/vuejs/core/releases/tag/v3.5.47) | 3.5.47 | レシピ一覧や素材選択欄を再利用できる部品に分ける |
| [TypeScript](https://github.com/microsoft/TypeScript/releases/tag/v7.0.2) | 7.0.2 | 入力値やAPIの応答に型を付け、実装時の取り違えを検出する |
| [Vite](https://github.com/vitejs/vite/releases/tag/v8.4.2) | 8.4.2 | 開発サーバーの起動と本番用の静的ファイルの生成を担う |
| [Vue Router](https://github.com/vuejs/router/releases/tag/v5.7.1) | 5.7.1 | レシピ一覧・詳細・素材詳細などの画面遷移を管理する |
| [Tailwind CSS](https://github.com/tailwindlabs/tailwindcss/releases/tag/v4.3.5) | 4.3.5 | PCとスマートフォンの画面幅に合わせて配置を調整する |
| [shadcn-vue](https://github.com/unovue/shadcn-vue/releases/tag/v2.9.0) | 2.9.0（CLI） | 入力欄や削除確認ダイアログに既製のUI部品を取り込む |
| [Node.js](https://nodejs.org/en/blog/release/v26.15.0) | 26.15.0 LTS | 開発・テスト・ビルド用の実行環境をそろえる |
| [npm](https://github.com/nodejs/node/blob/v26.15.0/deps/npm/package.json) | 11.21.3 | フロントエンドの依存関係と実行スクリプトを管理する |

選定時点で[Vue 3.6はリリース候補版](https://github.com/vuejs/core/releases/tag/v3.6.0-rc.19)のため、正式版の3.5.47を採用する。

### バックエンド・データベース

| 技術 | 採用バージョン | 用途・選定理由 |
| --- | --- | --- |
| [Go](https://go.dev/doc/devel/release) | 1.27.5 | APIの処理を実装し、実行ファイルをEC2に配置する |
| [Gin](https://github.com/gin-gonic/gin/releases/tag/v1.12.0) | 1.12.0 | APIのルーティング、認証の共通処理、JSONの入出力を扱う |
| `golang.org/x/crypto/argon2` | v0.53.0 | 本人用パスワードの登録と照合にArgon2idを使う |
| `database/sql` | Go標準ライブラリ | SQLの実行とトランザクションを管理する |
| [go-sql-driver/mysql](https://github.com/go-sql-driver/mysql/releases/tag/v1.11.0) | 1.11.0 | `database/sql`からMySQLに接続する |
| [golang-migrate](https://github.com/golang-migrate/migrate/releases/tag/v4.20.1) | 4.20.1 | SQLによるスキーマ変更の適用順と履歴を管理する |
| [MySQL](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/MySQL.Concepts.VersionMgmt.html) | 9.7.4 LTS | レシピ、共有素材、入手先の関係とセッションを保存する |
| Go Modules | Go標準機能 | Goの依存関係を管理する |

初版ではテーブルの結合条件と検索結果の関係を学べるよう、ORMを導入せずにSQLを直接記述する。例えば「薬草」での素材名検索では、薬草を直接使う「回復薬」を取得し、回復薬を介して使う「回復薬グレート」は除外する。

MySQLは[AWSが2026年11月18日に一般提供を開始した9.7 LTS](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-rds-mysql-974-available/)を選ぶ。[Goドライバーのテスト対象](https://github.com/go-sql-driver/mysql/blob/v1.11.0/.github/workflows/test.yml)にも9.7系が含まれる。

### インフラ・開発環境

| 技術 | 採用バージョン | 用途・選定理由 |
| --- | --- | --- |
| [Terraform](https://releases.hashicorp.com/terraform/) | 1.17.3 | AWS構成をコードで管理し、反映前に変更内容を確認する |
| [Terraform AWS Provider](https://github.com/hashicorp/terraform-provider-aws/releases/tag/v6.75.0) | 6.75.0 | TerraformからAWSリソースを管理する |
| [Ubuntu Server](https://releases.ubuntu.com/26.04/) | 26.04 LTS | EC2のOSに長期サポート版を使う |
| [Nginx](https://nginx.org/en/download.html) | 1.30.9 Stable | HTTPSの受付、静的ファイルの配信、APIへの転送を担う |
| [Docker Engine](https://docs.docker.com/engine/release-notes/29/) | 29.10.2（設計基準）、29.10.1（Mac実測） | 段階1は既存のDocker Desktop 4.102.0を使い、開発用・試験用MySQLの起動と分離を確認 |
| [Docker Compose](https://github.com/docker/compose/releases/tag/v5.8.1) | 5.8.1 | アプリとMySQLを含む開発環境を再現する |
| Python・OpenSSL | 3.9.6・3.6.4（Mac実測） | Python標準ライブラリで環境を準備し、OpenSSLで環境別の証明書を生成・検査する |
| [Certbot](https://github.com/certbot/certbot/releases/tag/v5.11.0) | 5.11.0 | HTTPS用の証明書を取得・更新する |
| GitHub Actions | マネージドサービス | プルリクエストの変更を自動検証する |

### テスト・品質管理

| 技術 | 採用バージョン | 用途・選定理由 |
| --- | --- | --- |
| [Vitest](https://github.com/vitest-dev/vitest/releases/tag/v5.1.2) | 5.1.2 | 検索条件の組み合わせなど画面側の処理を単体で検証する |
| [Vue Test Utils](https://github.com/vuejs/test-utils/releases/tag/v2.6.0) | 2.6.0 | 入力・クリックに対するVueコンポーネントの動作を確認する |
| [vue-tsc](https://github.com/vuejs/language-tools/releases/tag/v3.4.1) | 3.4.1 | Vueのテンプレートを含めて型を検査する |
| [Oxlint](https://github.com/oxc-project/oxc/releases/tag/oxlint_v1.97.0) | 1.97.0 | TypeScriptとVueファイルのスクリプト部分を静的解析する |
| [Playwright](https://github.com/microsoft/playwright/releases/tag/v1.66.0) | 1.66.0 | ブラウザでログインからレシピの登録・検索までを通して確認する |
| `testing`・`net/http/httptest` | Go標準ライブラリ | 業務処理とAPIの応答をテストする |
| `gofmt`・`go vet` | Go標準機能 | コードの整形と静的解析を行う |

### VueとTypeScriptの型検査

[アプリ](../frontend/package.json)のTypeScriptは7.0.2、[Vueの型検査](../frontend/vue-check/package.json)はvue-tsc 3.4.1。vue-tscが使用する `typescript/lib/tsc` をTypeScript 7は公開せず、Volar 2.4.33も7未満を指定する。Vueの検査環境だけにMicrosoftの互換パッケージ `@typescript/typescript6` 6.0.2を配置する。内部で使う6系列のコンパイラーも専用のロックファイルで固定する。

`npm run typecheck` はvue-tscでテンプレートとスクリプトを検査し、型定義を `.cache/vue` に生成する。次にTypeScript 7.0.2の `tsc --noEmit` がその定義を参照してアプリを検査する。どちらかが失敗するとCIも失敗する。静的解析はOxlintを使う。Vue Test Utilsの整形処理が間接的に使うglobとeditorconfigには検証済みの版を指定した。

[現在のCI](quality/project.md#9-pr-の自動検証とローカルでの確認)ではPython標準ライブラリで設計書とテストケースの対応を確認し、Dockerで画面・APIの検査、ビルド、実DBへの移行を行う。

## 3. Terraformで管理するAWSリソース

実演時はEC2を1台、RDSをシングルAZ構成とする。[AWS公式の構成例](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.Scenarios.html)に沿って、RDSはインターネットに公開せず、同じVPC内のEC2からだけ接続できるようにする。

構築前に、対象リージョンで[MySQL 9.7.4に対応するDBインスタンス](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.DBInstanceClass.RegionSupport.html)を調べ、小型インスタンスの有無と料金を確認する。

| AWSリソース | 管理する内容 |
| --- | --- |
| VPC | アプリとDBを配置するネットワーク |
| Subnet | EC2用のパブリックサブネットとRDS用のプライベートサブネット |
| Internet Gateway・Route Table | パブリックサブネットからインターネットへの経路 |
| Security Group | EC2への通信と、EC2からRDSへの接続制限 |
| EC2・EBS | NginxとGoのAPIを実行するサーバーと暗号化ディスク |
| Elastic IP | 実演期間中に使う固定パブリックIPアドレス |
| RDS | MySQLの実行環境 |
| IAM Role | EC2、通知・停止・関数呼び出しの各予約、IP返却の権限を分離 |
| EventBridge Scheduler | 終了予告、EC2とRDSの停止、承認済みIPの返却を一度ずつ予約 |
| Lambda・CloudWatch | Python 3.13のARM64関数で停止確認とIP返却。スケジュールと関数の失敗を監視 |
| AWS Budgets・SNS | 月12ドルの実績通知、期限予告・異常通知。メール購読は本人が別途確認 |
| Secrets Manager | RDS管理のマスターとAPI・移行・アカウント管理用の3件。用途別に実行時に取得 |
| S3 | 実演環境と分けて管理するTerraformの状態ファイル（State）の保存先と、別の一時配布用バケット |

[検証用コンテナ](../scripts/verify_infra.py)はTerraform 1.17.3のイメージをダイジェストで固定する。共通・実演・復旧訓練の各ルートでAWS Provider 6.75.0を固定し、Linux ARM64とAMD64のロックファイルを照合する。GoとVueの[配布物](operations/aws-demo.md)には同じコミットを使う。EC2でのAPI起動前にPython 3とAWS CLI v2を使う。

Stateは非公開のS3バケットに保存し、暗号化とバージョニングを有効にする。同時更新を防ぐため、[S3バックエンドのネイティブロック](https://developer.hashicorp.com/terraform/language/backend/s3)を使う。

管理接続にはSession Manager、DBの認証情報にはSecrets Managerを使う。CloudWatchの標準指標とAWS Budgetsの通知で[稼働と費用を確認](operations/monitoring.md)する。停止後も保管料金が残るため、終了時は[承認を受けて撤去し、翌日に請求を確認](operations/release-checklist.md#撤去と翌日の確認)する。

## 4. バージョンの固定と更新

1. 正式リリース済みの最新安定版を選び、長期サポート版がある場合は最新のLTSを優先する。Alpha、Beta、RC、Preview、Nightlyは原則採用しない。
2. 環境構築時に最新のリリースと依存関係の互換性を再確認する。動作確認したバージョンを固定し、ローカル・CI・本番で共通の技術は同じバージョンを使う。
3. 更新時は対象のテストとビルドを実行し、採用バージョンと選定理由をこの文書に反映する。

| 対象 | 環境構築時に使う管理ファイル |
| --- | --- |
| フロントエンド | `package.json`・`package-lock.json` |
| Node.js | `.nvmrc` |
| Go | `go.mod`・`go.sum` |
| Terraform | `versions.tf`・`.terraform.lock.hcl` |
| Docker | `Dockerfile`・`compose.yaml` |

- Dockerイメージにはバージョンを明示し、可変の `latest` タグは使わない。[公式MySQL 9.7.4](https://hub.docker.com/_/mysql) は `compose.yaml` にタグとマルチアーキテクチャ用ダイジェストを記載する。更新時はLinuxのARM64とAMD64の両方を含むことを照合し、[開発用・試験用の起動](development-environment.md#4-初回の準備と日々の作業)を確認する。
- Terraformの[依存関係ロックファイル](https://developer.hashicorp.com/terraform/language/files/dependency-lock)には、選択したプロバイダーのバージョンが記録される。このファイルはGitで管理する。
- Terraform State、環境変数の実値、認証情報はGit管理対象外とする。
