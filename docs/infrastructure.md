# MHWildsCraftBook インフラ詳細・運用設計書

**AWSを使うのは課題を実演する数時間だけ。** 東京リージョンで準備開始から原則6時間、1回1米ドル・月12米ドル以内を目指す。開発と試験は[Mac上のDocker Compose](development-environment.md)で済ませる。無料キャンペーン、無料利用枠、クレジットによる値引きは見込まない。

[AWS実演の手順](operations/aws-demo.md)に構築前の隔離検証と、別途承認後に行う設定をまとめた。実施時は[リリース確認表](operations/release-checklist.md)に沿って対象と費用を確認し、構築・公開・復旧・撤去の各操作に必要な承認を取る。実演中は[監視計画](operations/monitoring.md)、障害時は[バックアップ・復旧計画](operations/recovery.md)を参照する。

## 1. 実演の流れ

| 時点 | 本人が行うこと | 次へ進む条件 |
| --- | --- | --- |
| Macで準備 | 対象コミットの検査、ビルド、料金と提供状況の確認 | 当月の利用額・未反映分・追加見込みの合計が10ドル以下で、構築の承認がある |
| 構築開始 | 開始・終了予定を記録し、Terraformで今回の環境を用意する | 対象のEC2・RDSにそれぞれ停止予約があり、期限と権限を確認できる |
| 公開前 | 手動配置、初期投入、証明書と公開設定の確認 | 実演用の本人アカウント、初期12件、監視と復旧手段を確認できる |
| 公開中 | 承認を受けてスマホからHTTPSで実演。保存・再取得と監視値を確認する | 撤去の時間を確保し、異常時は新規の書き込みを中断する |
| 実演終了 | 結果と残すものを確認し、本人の承認後に今回の環境を手動で撤去する | 課金対象を照合し、残したものの理由・費用・確認期限を記録する |
| 翌日 | 請求明細と残存リソースを再確認する | 未反映分や想定外の料金は、確認できるまで持ち越す |

6時間は実演用のAWSリソースを作り始めた時点から数える。例えば13時に構築を始めたら18時30分には実演を終えて撤去に移り、停止を19時、承認済みのIP返却を19時5分に予約する。構築のやり直しや復旧で期限を延長しない。早く終われば停止予約の時刻を待たずに撤去へ進む。

## 2. 構成と通信経路

```mermaid
flowchart TD
    User["PC・スマホ"]
    Operator["本人 / Terraform"]
    subgraph Tokyo["AWS 東京リージョン"]
        IP["実演中のElastic IP"]
        subgraph Network["VPC"]
            subgraph Public["パブリックサブネット / AZ A"]
                EC2["EC2 / Ubuntu・Nginx・Vue・Go"]
                Disk[("EBS gp3")]
                EC2 --- Disk
            end
            subgraph Private["DBサブネットグループ / 非公開"]
                subgraph Primary["プライベートサブネット / AZ A"]
                    DB[("RDS for MySQL / Single-AZ")]
                end
                SubnetB["プライベートサブネット / AZ B"]
            end
        end
        Timer["EventBridge Scheduler"]
        Session["Systems Manager"]
        State[("S3 / Terraform State")]
        Metrics["CloudWatch"]
    end
    User -->|HTTPS| IP
    IP -->|443| EC2
    EC2 -->|MySQL・TLS| DB
    Operator -->|管理| Session
    EC2 -->|管理用の外向き通信| Session
    Operator -->|状態の保存とロック| State
    Timer -.->|終了時刻に停止| EC2
    Timer -.->|終了時刻に停止| DB
    EC2 -.->|標準指標| Metrics
    DB -.->|標準指標| Metrics
```

| 対象 | 設計 |
| --- | --- |
| VPC・経路 | 重ならない3サブネットを用意する。インターネットゲートウェイへの既定経路はパブリック側だけに設定する |
| EC2 | `t4g.micro` 1台、Ubuntu Server 26.04 LTS、暗号化したgp3 20GiB。ビルドはMac側で済ませる。公開IPv4は今回のElastic IP 1個だけを使う |
| Nginx | 443番でVueの静的ファイルを配信し、`/api/v1` を同じEC2のループバック上のGoに転送する。80番は証明書の所有確認だけに使う |
| RDS | MySQL 9.7.4、`db.t3.micro` 候補、Single-AZ、暗号化したgp3 20GiB。パブリックアクセスを無効にし、3306番はEC2のセキュリティグループからだけ許可する |
| 管理 | [Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html)を使う。EC2の管理エージェント・通信先・IAMロールを確認し、SSH用の受信ポートは開けない |

RDSはEC2と同じAZに1台を配置する。[DBサブネットグループ](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.WorkingWithRDSInstanceinaVPC.html)は別のAZを含む2つの非公開サブネットで構成する。AZ Bに待機DBは置かない。NAT Gateway、ロードバランサー、Multi-AZ、Route 53、常設の検証環境は使わない。

## 3. Terraformと停止予約

- **管理単位**　`infra/terraform/` に一時環境の定義を置く。実演ごとに識別子を割り当て、対象名・タグ・Stateのキー・予約名をそろえる。VPC、サブネット、経路、セキュリティグループ、EC2、EBS、Elastic IP、RDS、IAMロール、停止予約を対象とする。適用前に変更予定と対象外のリソースへの影響を確認する。
- **状態管理**　[非公開のS3バックエンド](https://developer.hashicorp.com/terraform/language/backend/s3)は実演環境から分けて先に用意する。暗号化、バージョニング、`use_lockfile` を有効にし、Stateと旧版の閲覧を管理者に限定する。撤去完了までStateを保持し、旧版を含む保管量と費用を確認する。実演用EC2にはアクセスを許可しない。
- **管理権限**　本人の構築権限、EC2の実行ロール、予約の実行ロールを分ける。DB認証情報は[Secrets Manager](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html)で管理し、アプリには通常利用分だけを渡す。移行・本人用アカウント管理は別権限で一時的に実行する。パスワードをTerraformの入力、State、起動スクリプト、Git、成果物に書き込まない。

[共通環境](../infra/terraform/shared/main.tf)はState用S3・AWS Budgets・SNSを管理する。[実演環境](../infra/terraform/demo/timers.tf)で[EventBridge Schedulerの一度限りの予約](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html)を設定する。開始時刻は更新時にも固定する。本人の記録は日本時間、Terraformと予約はUTCで照合する。柔軟な時間枠は無効。停止完了には別途時間が必要になる。

| 構築開始から | 予約 | 対象の制限 |
| --- | --- | --- |
| 5時間30分 | SNSで終了予告 | 同じアカウントの共通トピック |
| 6時間 | [EC2 StopInstances](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_StopInstances.html) | 今回のEC2だけ |
| 6時間 | [RDS StopDBInstance](https://docs.aws.amazon.com/AmazonRDS/latest/APIReference/API_StopDBInstance.html) | 今回のDBだけ |
| 6時間5分 | [Lambdaを呼び出す](https://docs.aws.amazon.com/ja_jp/lambda/latest/dg/with-eventbridge-scheduler.html) | 事前承認済みの割り当てIDとEC2だけ |

初回は受信を閉じて3件を設定し、本人が実際のIDを承認した後に4件目を有効化する。予約ごとにIAMロールを分ける。停止の成否は両サービスで個別に確認する。初回構築が中断した場合も作成済みの課金対象を確認する。

[返却処理](../infra/terraform/demo/release_ip.py)は承認された実演、時刻、割り当ての所有タグ、停止済みEC2と主ネットワークインターフェースを確認し、関連付け解除、停止と割り当ての再確認、[ReleaseAddress](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_ReleaseAddress.html)、割り当て消失の確認の順で進む。解放済みなら終了し、対象不一致なら操作を止める。実行時刻の15分後を過ぎた遅延呼び出しも拒否する。

[Schedulerの配信失敗](https://docs.aws.amazon.com/scheduler/latest/UserGuide/monitoring-cloudwatch.html)と関数内の一時エラーは各最大2回再試行する。Lambdaの非同期関数エラーの再試行は0回にして重複を抑える。最終失敗はSNSで知らせ、関数エラーと配信の取りこぼしを別に監視する。通知系そのものの障害に備え、本人も[監視計画](operations/monitoring.md)に沿って確認する。DBとディスクの自動削除は行わない。

## 4. 手動配置とHTTPS

1. 対象コミットからVueの配信ファイル、Linux/ARM64向けGo実行ファイル、同じ版のマイグレーションと管理処理を用意する。本人が非公開の一時配布用S3からEC2へ配置し、手元で記録したチェックサムと照合する。State用バケットと分け、EC2は今回の成果物だけを読み取れるようにする。
2. [DBの初期投入](database.md#7-初期データの投入)を新しい空DBに一度だけ適用し、本人用アカウントを別に用意する。APIはRDSのサーバー証明書と接続先を照合して接続する。実演用に開発DBや試験データをコピーしない。
3. 独自ドメインを取得せず、[CertbotのIPアドレス対応](https://letsencrypt.org/2026/03/11/shorter-certs-certbot)を使う。割り当てたIPv4を対象に `webroot` と `shortlived` を指定し、[HTTP-01](https://letsencrypt.org/docs/challenge-types/)の検証用ファイルだけを80番で配信する。証明書取得後は検証経路を閉じる。
4. Nginxの既定のHTTPSサーバーに証明書と鍵を設定する。[IP指定時のSNIに依存しない](https://nginx.org/en/docs/http/configuring_https_servers.html)構成で、対象IP、有効期限、証明書チェーン、送信元の一致を確認する。Goはサービスとして起動し、APIエラーをSPAへ転送しない。
5. [IP証明書の有効期間は160時間](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability)。実演終了まで有効な証明書を使う。取得失敗やIP変更時は公開を止め、対象IP、証明書、許可する配信元を再確認する。平文HTTPでのログインには切り替えない。

## 5. 費用の計算

2026年12月16日に無料の[AWS Price List](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html)で再確認した東京のオンデマンド単価を使う。金額は米ドル、税・追加費用を除く。以下は提供状況と単価を確認するための試算であり、請求実績ではない。

| 基本料金 | 数量 | 単価 | 6時間分の計算 |
| --- | --- | --- | ---: |
| [EC2 Linux t4g.micro](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/ap-northeast-1/index.csv) | 1台 | 0.0108 / 時間 | 0.0648 |
| [EBS gp3](https://aws.amazon.com/ebs/pricing/) | 20GiB | 0.096 / GB月 | 0.0160 |
| [RDS MySQL db.t3.micro](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonRDS/current/ap-northeast-1/index.csv) | 1台 | 0.026 / 時間 | 0.1560 |
| [RDS gp3](https://aws.amazon.com/rds/mysql/pricing/) | 20GiB | 0.138 / GB月 | 0.0230 |
| [パブリックIPv4](https://aws.amazon.com/vpc/pricing/) | 1個 | 0.005 / 時間 | 0.0300 |

短時間の試算は30日を720時間とし、ストレージの月額を時間配分する。すべて同じ時間だけ存在すると仮定し、合計後に小数第2位まで丸める。

- 時間単価の合計は `0.0108 + 0.026 + 0.005 = 0.0418` ドル。ディスク2本の月額は `20 × (0.096 + 0.138) = 4.68` ドル。
- 短時間の基本料金は `(0.0418 + 4.68 ÷ 720) × 利用時間`。比較用の常時稼働は平均月730時間を使い、`0.0418 × 730 + 4.68` で計算する。

| 使い方 | 基本料金の概算 |
| --- | ---: |
| AWSを使わないローカル開発 | $0.00 |
| 1回・6時間 | **$0.29** |
| 3回・合計18時間 | $0.87 |
| 合計24時間 | $1.16 |
| 合計5日間・120時間 | $5.80 |
| 比較用・1か月常時稼働 | $35.19 |

### 1回分の追加見込み

[見積もりスクリプト](../scripts/estimate_demo.py)は値引き前の単価を使い、最後にセント単位で切り上げる。6時間の基本料を含む。IP返却までの5分と撤去の遅れを合わせて最大1時間と仮定した。請求の上限ではない。

| 対象 | 仮定と単価（USD） | 金額 |
| --- | --- | ---: |
| 上記の基本構成 | 7時間。未関連付けのIPv4も同単価 | 0.338100 |
| [Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/) | RDS管理分と3用途で4件を7時間、0.40/件月。100要求、0.05/1万要求 | 0.016056 |
| [S3](https://aws.amazon.com/s3/pricing/) | 旧版込みState 0.1GBを1か月、配布物0.1GBを7時間、0.025/GB月。書き込み系500回、読み取り系2000回、各1000回0.0047と0.00037 | 0.005614 |
| [Scheduler](https://aws.amazon.com/eventbridge/pricing/)・[Lambda](https://aws.amazon.com/lambda/pricing/) | 12配信を100万回1.25、ARM 128MiBで120秒×3回をGB秒0.0000133334、要求100万回0.20で試算 | 0.000616 |
| [SNS](https://aws.amazon.com/sns/pricing/) | 小さな通知100件。要求100万件0.50、メール10万件2.00。予算の通知のみの利用にアクションなし | 0.002050 |
| [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/) | 標準アラーム4件を7時間、0.10/件月、標準API要求1000件0.01。詳細監視・ログ転送なし | 0.013889 |
| [外向き通信](https://aws.amazon.com/ec2/pricing/on-demand/)・RDS CPU超過 | 0.1GBを0.114/GB、0.1 vCPU時間を0.075/時間。EC2はStandard | 0.018900 |
| [RDSバックアップ](https://aws.amazon.com/rds/mysql/pricing/) | 合計20GB相当を24時間、0.095/GB月。翌日以降の残存は加算 | 0.063333 |
| 復旧訓練 | 同型RDSと20GiB、Secret 1件を追加で1時間、停止予約最大3配信 | 0.030393 |
| 予備費 | 税・端数・変動分の仮置き。実際の税額や費用を確認して補正 | 0.100000 |
| **1回分** | 通常分約0.56、訓練を含めて約0.59。月3回を同条件で保守的に積んだ場合は1.77 | **0.59** |

共通Stateの保管だけで月0.0025ドルと仮定した。実績へ反映済みの分は重ねない。スナップショットが20GBのまま1か月残ればそれだけで1.90ドル。残存時間や通信、復旧、監視の種類が想定を超えれば目標を超えるため、差額を見込む。

**構築前に再計算する。** [リージョン別の対応確認](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.DBInstanceClass.RegionSupport.html)でMySQL 9.7.4、Single-AZ、gp3を組み合わせられるクラスを確認する。`db.t3.micro` が選べない場合、例えば `db.t3.small` が利用可能で単価が0.052ドルなら6時間の基本料金は約0.45ドル。構成変更は金額とともに再確認する。

## 6. 予算の判断

[月額12ドルの費用予算](https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/)を設定し、実績額の通知を3・6・9・12ドルに設定する。通知先は本人だけとし、実際の連絡先は記載しない。[通知には遅延がある](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)ため、通知を待たずに次の計算を行う。

**判断額 ＝ 当月のアカウント利用額 ＋ 未反映の利用見込み ＋ 今回の追加見込み**。値引き分を予算の余裕に含めず、反映済みの費用は二重に加算しない。

- 追加見込みには基本料金、通信量、CPUクレジット超過、バックアップ・復旧用DB、[秘密情報管理](https://aws.amazon.com/secrets-manager/pricing/)、[S3](https://aws.amazon.com/s3/pricing/)の保管・リクエスト、監視・予約、税金を含める。実演後も残るものはその月の保管費用まで計上する。開発自体が0ドルでも、前回のStateの[旧版を含む保管料](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html)は翌月以降も確認する。
- 訓練込み0.59ドルなら、1回1ドルまでの余裕は約0.41ドル。追加費用が余裕を超える場合は公開時間や構成を見直す。実際の稼働・保管時間と単価が違えば見積もりも変わる。
- 判断額が**10ドルを超える場合は新規構築を見送る**。例えば9.40ドル利用済みで未反映0.20ドル、今回0.50ドルなら10.10ドルとなり見送る。10ドル以下でも承認は別途必要。残り2ドルは請求遅延などに備える。
- [RDSは停止後も保管料がかかり、最長7日で自動起動する](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_StopInstance.html)。EBSとElastic IPも保持中は課金される。6時間後の停止も予算通知も、請求額を12ドルに制限する機能ではない。[撤去と翌日の確認](operations/release-checklist.md#撤去と翌日の確認)まで行う。
