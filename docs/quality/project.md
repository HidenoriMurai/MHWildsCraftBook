# プロジェクト品質チェック方針

## 1. 目的

ソフトウェア、運用ルール、ドキュメント、インフラの変更を、実装前からプッシュ前まで段階的に確認する。各工程の実行順と完了報告は [AGENTS.md の「開発中の確認」](../../AGENTS.md#開発中の確認) に従う。

品質チェックは、汎用的なフロントエンド、バックエンド、ドキュメント、セキュリティ、依存関係確認と、プロジェクト固有の設計方針、機能別の受け入れ条件を分けて扱う。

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
  F --> G["docs/quality/feature-template.md"]
  F --> H["docs/quality/features/<slug>.md"]
  E --> I["AGENTS.md"]
  E --> J["docs/quality/project.md"]
  E --> M["docs/architecture-template.md"]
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
| `frontend-quality-check` | ユーザー接点汎用の静的解析、型検査（該当する場合）、test、ビルド、UIスモーク確認、アクセシビリティ観点を扱う。 |
| `backend-quality-check` | サーバーサイド/データ汎用の永続化、データ移行、認証、権限、インターフェース、外部サービス、シークレット境界を扱う。 |
| `docs-quality-check` | Markdown、リンク、Mermaid、README、仕様docsの整合性を扱う。 |
| `security-quality-check` | 認証、認可、secret、PII、ログ、入力境界、特権credential、外部サービス境界を扱う。 |
| `dependency-quality-check` | 依存関係、lockfile、runtime、package manager、license、脆弱性、supply chainを扱う。 |
| `pre-push-quality-gate` | 変更全体を基に確認漏れと後続変更の影響を調べ、プッシュ前の最終確認をまとめる。 |
| `project-quality-check` | プロジェクト固有の設計方針、依存境界、運用ルールを扱う。 |
| `feature-quality-check` | 受け入れ条件に基づく期待値、共通の検証基準、機能単位の結合・回帰確認を扱う。 |

実際にCodexから利用する環境では、必要に応じて `.codex/skills/*` を `~/.codex/skills/` に同期する。Skillを変更する場合は、ローカルコピーだけを編集せず、repo内の `.codex/skills/` を更新してレビュー対象にする。

## 9. ローカルで優先するテスト

品質チェックスキルからは、まずリポジトリに定義済みのscripts、task runner、言語/プラットフォーム標準コマンドを優先する。以下は記入例であり、対象プロジェクトの実コマンドへ置き換える。

```text
<lint または静的解析コマンド>
<型検査コマンド（該当する場合）>
<単体/結合テストコマンド>
<ビルドまたは成果物生成コマンド（該当する場合）>
<format/docs確認コマンド>
<プラットフォーム固有のスモーク確認コマンド（該当する場合）>
```

ローカル実行環境、E2E、実機確認、外部サービス連携を実行しない場合は、未実行理由と残るリスクを報告する。
