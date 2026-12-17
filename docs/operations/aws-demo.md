# AWS実演の準備と当日の手順

[リリース確認表](release-checklist.md)と一緒に使う。8-1〜8-3で実施するのは、次のローカル検証と[費用確認](../infrastructure.md#5-費用の計算)まで。以下の各操作は、対象、影響、費用と期限を示して本人の承認を受ける。構築・IP返却・公開・復旧・撤去の判断は分ける。

## 1. 手元とCIで行う検証

Docker、Compose、Buildx、Python 3、OpenSSL、Gitを使う。TerraformはMacへインストールしない。リポジトリのルートで実行する。

```sh
python3 -I -B -S ci/test_release_ip.py -v
python3 -I -B -S ci/test_demo.py -v
python3 -B scripts/verify_infra.py
python3 -B -u scripts/verify_production.py
python3 -B scripts/estimate_demo.py
python3 -B scripts/package_demo.py
```

- [Terraform検証](../../scripts/verify_infra.py)は[共通](../../infra/terraform/shared/main.tf)・[実演](../../infra/terraform/demo/inputs.tf)・復旧訓練（`infra/terraform/recovery`）の定義、ロックファイル、モックテストだけを一時ディレクトリに複製する。Lambdaのzipを固定日時で作る。`fmt -check -recursive`、`init -backend=false -lockfile=readonly`、`validate`、`test` の順に実行する。イメージと署名済みProviderの取得以外はネットワークを切る。実際のStateやAWS設定をマウントしない。
- [公開設定の隔離試験](../../scripts/verify_production.py)はDockerホストに合わせてGoをビルドする。ダミーの接続先、試験証明書、ランダムなパスワードと別々のDB権限を使い、ホストにポートを公開しない。試験ごとに新しい内部ネットワークと一時DBを使い、終了時にそのプロジェクトだけを片付ける。
- [配布物生成](../../scripts/package_demo.py)は開始時のHEADを固定する。未コミットの変更は入らない。`out/<commit>/` にLinux ARM64の `bin/api`、`bin/migrate`、`bin/account`、`public/`、`runtime/`、`COMMIT`、`SHA256SUMS` が揃う。実行形式と実行ビットを検査し、同じ出力先には重ねない。表示されたマニフェストのSHA-256と対象コミットを配布物とは別に記録する。Macでは出力先で `shasum -a 256 -c SHA256SUMS` を実行する。

[実演用モック試験](../../infra/terraform/demo/demo.tftest.hcl)では、IP返却の承認前（`closed`）と承認後（`approved_closed`）を比較する。外部受信はどちらも0件。予約は3件から4件、異常通知のアラームは1件から4件になる。HTTPSを許可する試験は別に行う。

## 2. 初回の共通環境（8-4）

[構築前の確認](release-checklist.md#構築前)を終えてから共通環境を用意する。すでにある場合は、既存のStateと通知設定を照合して再利用する。Stateの所在が不明な場合や作成途中の資源がある場合は、新しいローカルStateから作成しない。

1. 請求画面で当月利用額と更新時刻を確認し、未反映分、税、残る保管、訓練を足す。値引き前で10ドルを超えたら見送り、いずれか不明なら保留する。`estimate_demo.py` の `--current` と `--pending` は確認した金額に限り指定し、超過見込みを `--extra` に加える。[Cost Explorer API](https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/)は呼ばない。
2. 本人が構築先アカウントと東京リージョン、構築用の一時権限、既存の同名リソースがないことを照合する。既存の承認済みプロファイルで実行する。`account_id` は対象アカウントの照合用。入力はリポジトリ外の非公開領域に置く。State、plan、認証情報、接続先、アドレス、実行ログをGitやPRに貼らない。
3. [検証スクリプト](../../scripts/verify_infra.py)の固定イメージを使い、構築専用の作業コピーをDockerの作業ディレクトリにする。必要な入力ファイルと最小限の一時認証だけを読み取り専用で渡す。以下のTerraform操作はそのコンテナ内で行う。CI用の検証スクリプトに資格情報を渡さない。

### 共通基盤の反映とState移行

[保存済みplanの適用時は再確認を求められない](https://developer.hashicorp.com/terraform/cli/commands/apply)。実行前に必ず本人の承認を得る。変更内容が変わった場合は再計画して承認を取り直す。

1. 初回のみ `shared` で暗号化された専用領域にローカルStateを置き、`terraform init -lockfile=readonly`、`terraform plan -out=shared.tfplan` を実行する。作成対象が非公開S3、バージョニング、SSE-S3、TLS必須ポリシー、SNS、月次予算に限られることを確認する。対象、費用、権限とStateの移行先を本人と確認し、共通基盤の承認を受けてから `terraform apply shared.tfplan` を実行する。
2. 非公開設定、暗号化、TLS必須ポリシーとバージョニングを照合する。[初回の有効化から15分待って](https://docs.aws.amazon.com/AmazonS3/latest/userguide/manage-versioning-examples.html)Stateを書き込む。構築専用コピーの `shared/backend_override.tf` に下のブロックを用意し、バケット名と固定キー `shared/terraform.tfstate` は非公開のbackend設定に置く。`terraform init -migrate-state -backend-config=<設定ファイル>` でコピー元・先を照合した上で移行する。以後の共通環境操作では必ず同じbackendを選び、ローカルから再作成しない。旧版へのアクセスは管理者のみ。ロックファイルは読み書きと削除が必要で、State本体と権限を区別する。移行後の版、ロック、差分なしを確認し、ローカルの複製も保護する。
3. 本人がSNSのコンソールでEmail購読を登録し、確認メールから購読を確定する。本人の購読だけが有効で確認待ちがなく、月額12ドルのAWS Budgetsで実績通知3・6・9・12ドルがすべて同じトピックを参照することを確認する。本人の了承を得てテスト通知を1通送り、受信を確認する。予算のしきい値到達による配信実績とは区別する。メールアドレスはTerraformで管理しない。

```hcl
terraform {
  backend "s3" {
    region       = "ap-northeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

## 3. 実演ごとの構築と予約

[共通基盤の確認表](release-checklist.md#8-4-共通基盤)を満たしたら、費用と通知先を再確認する。6時間は実演用リソースの構築開始から数える。8-5の準備や撤去まで立ち会える時間帯を本人と決めてから、次の手順に進む。

| 順番 | 作業 | 進めない条件 |
| --- | --- | --- |
| 1 | 既存環境と重複しない `demo_id`（英小文字・数字6〜20文字）、`account_id`、Canonical公式Ubuntu 26.04 ARM64の `ami_id`、東京の異なる2つの `zones` を固定する。先頭のAZでEC2とRDSを同居させる | 提供状況・単価・費用・通知先が未確認 |
| 2 | `started_at` を構築開始予定のUTC分境界（RFC3339、秒00、末尾Z）で固定し、JSTに換算した停止時刻も記録する。初回適用は合意した開始分に行う。未着手のまま過ぎたら再計画する。作成開始後はやり直しでも期限を延長しない | 予約が間に合わない、または別の実演とStateを共用 |
| 3 | `python3 -B scripts/verify_infra.py --package-only` で今回のLambdaを生成する。`demo` のS3 backendに共通バケットと `demo/<demo_id>/terraform.tfstate` を指定し、`terraform init -lockfile=readonly -backend-config=<設定ファイル>`。`release_approval=null`、`exposure="closed"` で `terraform plan -out=demo.tfplan` を確認する | 予定外の置換・削除、アカウント違い、ロック未確認 |
| 4 | 作成対象、IAMロール、費用、撤去対象と期限を示し、実演環境の承認後に `terraform apply demo.tfplan` を実行する。予告、EC2停止、RDS停止の予約3件と配信失敗アラーム1件を照合する | 予約が揃わない、意図しない受信経路がある |
| 5 | `approval_candidates` の4項目を本人が非公開の画面で実リソースと照合する。実演ID・開始時刻・EC2 ID・割り当てIDを指定した返却承認を受けたら、その値だけを `release_approval` に設定する。`exposure="closed"` のまま `terraform plan -out=release.tfplan` で返却用Lambda、実行権限、4件目の予約、追加アラーム3件の差分を本人と確認し、承認された計画を `terraform apply release.tfplan` で反映する | 承認なし、対象の差し替え、時刻変更、監視未設定 |

自動返却は5の完了後に有効になる。それまでは本人が停止とIPを監視する。停止と返却を同時には行わない。[予約の時系列](../infrastructure.md#3-terraformと停止予約)を手元のタイマーとも照合する。SSH鍵・22番受信は不要。管理にはSession Managerを使う。SSM Agent、IMDSv2、HTTPSでの外向き通信を確認する。

### 8-4の完了確認

- EC2の状態チェックとSession Managerの管理接続、RDSの利用可能状態を確認する。EC2に付いた全セキュリティグループで受信が0件、RDSは非公開で今回のEC2のグループからのTCP 3306だけを許可していることを照合する。
- AWS側で予約4件が有効、時刻はUTC、柔軟な時間枠は無効であることを確認する。開始から330分で本人への予告、360分でEC2とRDSの停止、365分で今回の返却関数の呼び出しとなる。各対象とロール、[異常監視4件](monitoring.md#2-異常の目安と初動)の指標・対象・通知先を確認する。
- 共通・実演の各作業ディレクトリで、反映時と同じ入力を使い、ロックを有効にして [`terraform plan -detailed-exitcode`](https://developer.hashicorp.com/terraform/cli/commands/plan) を実行する。終了コード0で差分なし、1はエラー、2は差分あり。1・2の場合は内容を確認し、自動で再適用しない。
- [確認表](release-checklist.md#8-4-非公開の実演環境)に記録し、残り時間を本人に伝える。アプリ配置・証明書取得は8-5以降。予約の実行結果は期限到達後に別途確認する。

### 構築を中断したとき

適用途中でもAWS側の作成状況とStateを照合し、EC2・EBS・RDS・Elastic IPなどの課金対象、停止予約の有無と期限を直ちに本人へ報告する。予約が欠けている場合は手元のタイマーを使い、期限にEC2とRDSの稼働状態、5分後にIPの残存を確認する。再開までの保管費と次の確認時刻を決め、必要な停止・手動返却・撤去は対象ごとに承認を取る。[IP返却後は通常のplanを反映しない](#5-自動返却と手動撤去)。

## 4. 配置と公開（8-5以降）

1. `out/<commit>` の内容だけを実行ビットを保持するアーカイブにする。対象の一時S3の `release/` 配下に置き、EC2で承認したオブジェクトだけを取得する。専用の新しい配置先で、手元の `SHA256SUMS` のダイジェスト、`sha256sum -c SHA256SUMS`、`COMMIT`、実行ビットを照合する。配置先は `/opt/mhw`。EC2からStateを読ませない。配布用S3のオブジェクトは撤去確認に含める。
2. [RDSの信頼済みCA](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html)を `/etc/mhw/rds-ca.pem` に配置する。RDS管理のマスター情報は本人の一時的なDB管理に限定する。空の `mhw_demo`、`utf8mb4_0900_bin`、TLS必須を確認する。Secrets Managerで `mhw-<demo_id>/{api,migrate,account}` に各々独立したランダム32バイトを小文字16進64桁の文字列として設定し、対応する同名の用途別DB利用者を `REQUIRE SSL` で作成する。入力は保護された経路で渡し、コマンド引数・環境変数・SQL履歴・セッション記録に値を残さない。
3. `runtime/migrate.sql` をDB管理者が適用してから、移行用に `bin/migrate up` を一度実行する。版2、9表、[初期データ](../initial-data.md#3-初回投入後の照合)を照合する。その後 `runtime/roles.sql` を管理者が適用する。`bin/account create` は `loginId` と `password` のJSONを保護された標準入力から渡す。管理処理ごとに本人の限定権限で該当Secretを取得し、その用途の実行ユーザーだけが読める一時ファイルに渡す。終了時に一時領域と権限の失効を確認する。EC2の通常ロールに管理用Secretの読み取りを追加しない。公開先を案内するときは、本人がログインIDとパスワードを確認できる保管先も本人に伝える。値はチャット、作業記録、Issueに転記しない。
4. 下表のAPI設定は `/etc/mhw/api.env` に置く。非特権の `mhw-api` 利用者、AWS CLI v2、Python 3と [systemd unit](../../infra/release/mhw-api.service)を用意する。起動前に [取得処理](../../infra/release/fetch_api.py)がインスタンスロールでAPI用Secretだけを取得する。再起動時も取得し直す。`bin/api check` の401判定を確認する。
5. 証明書取得の承認後だけ `exposure="challenge"` と [検証専用設定](../../infra/release/challenge.conf)を使う。既定サイトを無効にし、`/var/lib/mhw-acme` をwebrootとして[短期IP証明書](../infrastructure.md#4-手動配置とhttps)を取得する。取得後は `closed` に戻す。裏付けのない自己署名証明書で公開しない。
6. チェーンと鍵を `/etc/mhw/fullchain.pem`、`/etc/mhw/privkey.pem` に置き、[HTTPS設定](../../infra/release/https.conf)をNginxのhttpブロックから読み込む。`nginx -t`、IP SAN、期限、初期表示、APIエラー、ログ、監視、[復旧訓練](recovery.md)を確認する。本人の公開承認後、`exposure="https"` の差分を確認して反映する。公開受信は443番だけ。接続元の家庭用IPは固定しない。外出先の回線でも同じ実演先と証明書を使い、[ST-19と別端末の再取得](release-checklist.md#公開後)を確認する。

| 実行環境変数 | 設定 |
| --- | --- |
| `APP_ENV` | `production`。APIはループバックの8080番で待ち受ける |
| `DB_INSTANCE_ID`、`DB_HOST` | `mhw-<demo_id>` と、その識別子で始まる東京のRDSエンドポイント。復元先も別の承認済み識別子と照合する |
| `DB_PORT`、`DB_NAME`、`DB_CA_FILE` | `3306`、`mhw_demo`、`/etc/mhw/rds-ca.pem`。TLS 1.2以上、サーバー名とCA検証、UTCセッションを必須にする |
| `DB_USER`、`DB_PASSWORD_FILE` | `mhw_demo_<role>` と `/run/mhw-<role>/<role>_password`。用途は `api`、`migrate`、`account` のいずれか |
| API専用の `PUBLIC_IPV4`、`APP_ORIGIN` | 今回のElastic IPと、そのIPだけをホストとするHTTPSオリジン。末尾スラッシュなし |
| API専用の `LOGIN_FAILURE_LIMIT`、`LOGIN_WINDOW_MINUTES`、`LOGIN_BLOCK_MINUTES` | 順に5、10、5。管理ツールには不要 |

### 8-6〜8-9の確認と閉鎖

1. 配置版のチェックサムと試験入力を照合する。Macの隔離環境で `python3 -B -u scripts/verify_stage7.py --performance` を実行し、[性能目標](../quality/test-design.md#主要操作の性能測定)を確認する。負荷試験を実演環境に送らない。
2. [復旧訓練](recovery.md#4-復旧訓練と記録)と監視の確認結果、対象の版、残り時間、費用を確認表にまとめる。実演の予告・停止2件・返却の4件は訓練用の停止予約と区別する。
3. 既存の実演用State、開始時刻、返却承認を維持する。非公開の全体計画が差分なしの状態から `exposure="https"` で保存計画を作る。全IPv4からWeb用グループへのTCP 443受信1件だけが追加されることを照合し、公開と閉鎖の対象について承認を受ける。証明書、監視、復旧または時間の条件に未確認があれば公開を保留する。
4. 承認済みの計画だけを適用し、全体再計画とロック解放を確認する。実演環境外から証明書を検証し、画面と静的ファイルの200、未認証のセッションとレシピの401、未定義APIの404とJSON形式を確認する。未認証で図鑑を表示できないことを確かめる。本人の実機確認は別に判定する。
5. [監視手順](monitoring.md#1-いつ何を見るか)に従う。終了・異常時はIPの返却前に、同じ設定の `closed` への変更が今回の443受信1件だけを取り除くことを確認する。承認範囲で反映し、外部受信0件と全体再計画の差分なしを確認する。予定外の差分や承認対象の不一致があれば適用せず本人に連絡する。

## 5. 自動返却と手動撤去

- 30分前の予告で保存を終え、全端末でログアウトする。必要なら管理処理の `revoke-all` で全セッションを失効させる。実演先IPを再利用しない。早く終わった場合も撤去対象を確認して個別承認を取る。
- 期限でEC2・RDS双方の停止結果を確認する。5分後のLambdaは今回の割り当て、タグ、停止済みEC2、主ネットワークインターフェースを照合する。中断時は関連付け解除済みの状態から再確認する。割り当てが残る、停止できない、通知が届かない場合は[監視手順](monitoring.md)に従う。手動の関連付け解除と返却には別に承認を取る。
- **返却後に通常のplanを反映しない。** Stateとのずれから新しいIPを取得するおそれがある。本人が対象IDとタグ、保管データ、費用に同意してから実演環境だけの撤去計画を作る。事前にRDS削除保護の解除、一時S3の中身の整理、最終スナップショット作成の可否も個別に確認する。解放済みの場合、承認された保護解除は対象RDSだけに行い、通常の再構築を避ける。`terraform plan -destroy` で最新の状態を再照合し、承認した計画だけを実施する。中断時は予約・停止・課金残存を直ちに再確認する。
- ルートEBSはEC2終了後も残す設定。最終スナップショット、復旧用DB・ディスク、保持バックアップ、Secretの削除待ち、予約とロール、監視、ログ、配布物、Elastic IPの残存を照合する。自動削除に頼らず、残す理由と費用、破棄承認、次回確認時刻を個別に記録する。共通S3、State旧版、予算とSNSは別管理。翌日、請求と未反映分を再確認し、反映が遅れた場合は再確認日を決めて[確認表](release-checklist.md#撤去と翌日の確認)に記録する。
