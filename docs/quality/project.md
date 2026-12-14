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

各工程で変更に関係するスキルを選ぶ。機能別品質仕様が未導入でも、[`feature-quality-check`](../../.codex/skills/feature-quality-check/SKILL.md) で合意済みの受け入れ条件を確認する。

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

機能別品質仕様を導入したプロジェクトでは、[品質仕様テンプレート](feature-template.md) を `docs/quality/features/<slug>.md` にコピーし、同じslugの機能定義と1対1で管理する。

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

[GitHub Actions の CI](../../.github/workflows/ci.yml) は、PR の作成・再オープン・作業ブランチへの追加 push 時に次の検証を行う。変更ファイルにかかわらず全項目を対象とし、エラーがあればジョブは失敗する。

| 検証 | 対象 |
| --- | --- |
| 設定と構文 | `.codex/hooks.json` の構文と両フックの登録、`.codex/skills/` と `.github/workflows/` の YAML、`.codex/hooks/` と `ci/` の Python。 |
| ドキュメント | Git 管理下の Markdown にあるインライン形式の相対リンクと、`#` で始まる見出しへのリンク。外部 URL にはアクセスしない。 |
| フック | Codex の認証・HTTP 設定を伴う作業ブランチへの通常の push が通り、設定の不足・重複、ヘルパーの不一致、main 宛てや強制 push は拒否されること。変更の破棄や環境ファイル・作業メモのコミットを防ぐ判定。模擬入力を使い、実際の push や認証ヘルパーの実行、変更の破棄、環境ファイルの読み取りは行わない。 |

Git、Python 3.9 以上、Ruby（標準の YAML ライブラリを含む）が使える環境で、リポジトリのルートから実行する。新しい文書やリンク先は Git に追加してから確認する。

```sh
python3 -I -B -S -m unittest discover -s ci -v
```

失敗した項目だけを再確認する場合は、ワークフロー内の該当ステップと同じコマンドを実行する。リンク切れは出力されたファイル名と行番号を確認する。

アプリの Lint・型検査・自動テスト・ビルドは、技術選定後に実行コマンドを整備して CI に追加する。現時点の CI ではアプリの動作を検証しない。

ローカル実行環境、E2E、実機確認、外部サービス連携を実行しない場合は、未実行理由と残るリスクを報告する。
