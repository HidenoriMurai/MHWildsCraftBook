---
name: pre-push-quality-gate
description: プッシュ前の最終確認、またはローカル品質ゲートの計画・実行に使う。変更全体と実装中の検証結果を照合し、後続変更の影響と確認漏れを調べ、最終状態で必要な領域別・機能別チェックを統合する。
---

# プッシュ前品質ゲート

## モード

- `changed`: 標準。変更ファイルを確認し、関係する最小限のチェックを実行する。
- `all`: 設定済み領域全体の静的チェック、単体テスト、ビルド、docs確認を実行する。
- `full`: `all` に加え、設定されている場合はローカル実行環境、結合テスト、E2E/スモークテスト、機能フローを実行する。

指定がなければ `changed` から始め、変更リスクと `docs/quality/project.md` の方針に合わせて範囲を広げる。

## 手順

1. プロジェクトルールを読む。
   - `AGENTS.md` があれば読む。
   - branch、破壊的コマンド、外部サービス、報告形式に関するrepoルールを守る。

2. プッシュ対象の変更全体を把握する。
   - PRのベースブランチ（未指定なら既定ブランチ）との分岐点から `git diff --name-only <base>...HEAD` でコミット済みの差分を確認する。比較できない場合は確認範囲と制約を明記する。
   - `git status --short --branch`、`git diff --name-only HEAD`、`git diff --cached --name-only` で未コミット・未追跡の変更を区別し、検証した状態とプッシュ対象に差があれば報告する。

3. 変更pathを確認領域へ対応付ける。
   - フロントエンド: UI route/component、client config、static prototype、画面/端末向け実行単位、shared UI module。
   - バックエンド: interface route、job/functions、データ移行、repository、adapter、auth、生成物、external service integration。
   - セキュリティ: auth、authorization、secret、PII、logging、webhook、external service boundary、privileged credential。
   - 依存関係: 依存定義ファイル、lockfile、runtime version、package manager、workspace、registry、container、build config。
   - ドキュメント: `docs/`、`README.md`、`AGENTS.md`、`.codex/skills/`、`.github` docs/template。
   - プロジェクト固有: repo固有のarchitecture、security、GitHub運用、CI、dependency、environment変更。
   - 機能別: 変更されたfeature spec、feature directory、route name、service name、またはユーザー指定のfeature name。
   - `docs/feature/<feature>.md` または `docs/quality/features/<feature>.md` が変更された場合は、その `<feature>` を機能別チェック対象にする。

4. 実装中の確認結果と最終差分を照合する。
   - 領域ごとに未確認の条件、モックのみの結合、確認後に変わった契約や利用側を特定する。
   - 各スキルにはコミット済みの差分を含む対象範囲を引き継ぐ。作業ツリーがクリーンでも確認を省略しない。
   - 変更領域に応じて `$frontend-quality-check`、`$backend-quality-check`、`$docs-quality-check`、`$project-quality-check` を適用する。
   - 認証、認可、secret、PII、ログ、外部サービス境界、特権credentialに関わる変更では、必ず `$security-quality-check` を適用する。
   - manifest、lockfile、runtime、package manager、registry、依存監査、license、supply chainに関わる変更では、必ず `$dependency-quality-check` を適用する。
   - 対象機能を特定できた場合は品質仕様の導入状況を問わず、必ず `$feature-quality-check` を適用する。
   - 対象機能を推定できないが機能挙動に関わる変更がある場合は、関連しそうな機能定義と品質仕様を検索し、推定不能な理由を `WARN` として報告する。
   - 性能に影響する場合は [性能確認](../performance-quality-check/SKILL.md) で目標と比較元を確認する。
   - 必要な自動テストと回帰確認を最終状態で実行する。リポジトリのスクリプトを優先し、スキルが使えない場合もスクリプトとdocsから同じ基準を適用する。
   - gateの一部として、ファイル変更、依存追加、外部反映、push、merge、remote環境へのデータ移行適用を行わない。

## 確認結果を再利用できる条件

同じ作業中の成功記録にコマンド、対象、結果があり、検証対象とその利用先、テスト、依存関係、設定、実行環境が検証時から変わっていないと確認できる場合に限り、同じ検証の重複実行を省ける。再利用した項目と根拠を示す。

変更の影響がある場合や記録が不十分な場合は再実行する。最終差分の照合、修正箇所の再検証、対象コミットで必要なCIは省略しない。

## `changed` モードの確認範囲拡張ルール

`changed` モードでも、ファイル一覧以上に影響範囲が広い場合は確認範囲を広げる。

- package manager、型検査設定、ビルド設定、CI、実行時設定、shared modulesが変わった。
- auth、authorization、データ移行、privileged credential boundary、生成物が変わった。
- 依存定義ファイル、lockfile、runtime、registry、postinstall、native dependency、container base imageが変わった。
- public interface / API contract、validation schema、route params、shared domain typesが変わった。
- prototypeをproduct/spec sourceとして扱うrepoでprototype behaviorが変わった。
- docsに、将来実装の確認方法を変える新しいルールが追加された。
- 機能定義と機能別品質仕様の対応、受け入れ条件、テスト観点、回帰観点が変わった。

## 報告

日本語プロジェクトでは日本語、それ以外ではユーザーの言語で簡潔に報告する。

- 領域ごとに最終確認の内容と結果、参照した機能定義・品質仕様、指摘箇所と修正方法を示す。
- `AGENTS.md` に従い、未実行の確認と理由、残るリスクを必ず示す。検証保留は確認済みに含めず、プッシュ可否は各チェックの既存の判定基準に従う。
