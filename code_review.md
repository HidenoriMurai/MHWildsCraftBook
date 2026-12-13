# Codex Review Guidelines

このファイルは、CodexのPRレビューで使う詳細ルールです。レビュー本文、インラインコメント、要約、説明、改善提案はすべて日本語で出力し、英語のみのレビューコメントは禁止します。

## レビュー手順

### ステップ1: 過去レビュー確認

1. このPRの過去のレビューコメント、未解決スレッド、対応済みコメントを確認する。
2. 対応済みの項目は再指摘しない。
3. 新規変更、未対応項目、対応によって新しく発生した問題のみをレビュー対象にする。

### ステップ2: 変更意図と影響範囲の理解

- PR本文、関連Issue、変更ファイル、差分を確認する。
- 変更の意図が新機能、バグ修正、リファクタリング、docs更新、設定変更のどれかを把握する。
- public interface / API、データ形式、利用者フロー、認証認可、品質ゲート、外部サービス、運用手順への影響を確認する。
- 差分だけで判断できない場合は、関連する型定義、データスキーマ、設定、docs、呼び出し元/呼び出し先も確認する。
- PR本文と実際の差分が矛盾している場合は指摘する。

### ステップ3: 重要度順にレビューする

次の観点を、該当する変更にだけ適用する。問題なしと判断した観点は出力しない。

#### セキュリティ / プライバシー

- APIキー、トークン、パスワード、接続先URLなどの実値、個人情報、認証ヘッダー、secretが含まれていないか。
- 認可チェック、所有者チェック、管理者権限、tenant境界、role境界が壊れていないか。
- クライアントへ出してはいけないsecret、service credential、内部エラー詳細が露出していないか。
- XSS、SQL injection、command injection、SSRF、unsafe deserialization、危険なファイル操作がないか。
- ログ、監視、analytics、error reportingにsecret、token、認証ヘッダー、本文データ、過剰な個人情報が送られていないか。
- webhook、callback、外部サービス連携で署名検証、replay対策、idempotency、rate limit、失敗時の扱いが不足していないか。

#### インターフェース / データ / サーバーサイド

- 入出力validation、response / return shape、status / error handling、idempotencyが既存契約を壊していないか。
- 永続化スキーマ、データ移行、index、constraint、seed、生成物、データマッピングが整合しているか。
- 破壊的データ変更や互換性のない永続化変更に、説明、移行手順、ロールバック方針があるか。
- 認証、認可、監査ログ、rate limit、外部連携失敗時の扱いが適切か。
- repository、service、adapterなど、プロジェクトが定める境界を越えて実装詳細が漏れていないか。

#### 依存関係 / Supply Chain

- 依存定義ファイル、lockfile、runtime version、package manager、workspace設定が整合しているか。
- 依存追加・更新・削除の目的が変更内容と一致し、不要または過剰な依存が追加されていないか。
- 既知脆弱性、license、deprecated package、unmaintained package、native dependency、postinstall、binary download、registry変更のリスクが確認されているか。
- 依存変更によりCI、build、test、配布/実行成果物、runtime互換性が壊れていないか。

#### 実行環境 / 設定 / 配布

- 実行時設定、secret参照、公開可能key、設定ファイル、container、IaC、配布/配置設定が安全かつ環境別に整合しているか。
- 権限、IAMなどのアクセス制御、service account、token scope、CI/CD権限が最小権限になっているか。
- staging、preview、production、release branch、データ移行適用、rollback、外部確認手順に影響する変更が説明されているか。
- 本番環境や外部サービスへ意図しない副作用を起こすtrigger、script、schedule、hookが追加されていないか。

#### ユーザー接点 / UI

- 主要状態であるloading、error、empty、success、disabled、validation errorが扱われているか。
- フォーム、navigation、非同期処理、キャッシュ、再試行、キャンセル、race conditionに問題がないか。
- アクセシビリティの基本であるlabel、accessible name、keyboard操作、focus、ARIA、status通知が保たれているか。
- レスポンシブ表示、text overflow、重なり、固定寸法、モバイル操作性に明らかな退行がないか。
- デバッグ用の出力やブレークポイント、不要なmock、未使用UI状態が残っていないか。

#### テスト / 品質ゲート

- 変更リスクに対して、単体、結合、E2E、永続化層、スモーク、docs確認の不足がないか。
- 既存テストを削除または弱めていないか。
- 失敗しやすい非決定的テスト、過剰なsleep、外部環境依存、順序依存が追加されていないか。
- 変更範囲に必要な静的解析、型検査（該当する場合）、build、データ移行確認、docs確認がPR本文や差分で確認できるか。

#### ドキュメント / 運用

- README、docs、feature spec、quality spec、runbook、運用説明が実装と矛盾していないか。
- Markdown形式、相対リンク、Mermaid、表、コードフェンスが壊れていないか。
- Issue / PR運用、ブランチ、コミット、リリース手順、外部確認手順に反する変更がないか。
- `.github/pull_request_template.md` の変更では、Issue紐付け、確認項目、未実行/残リスクの記載が `AGENTS.md` と矛盾していないか。

## レビュー結果の出力

問題なしと判断した項目は出力しない。実際に修正が必要な指摘事項、または改善提案がある項目のみ出力する。

指摘は重要度順に並べ、必ず該当する見出しだけを使う。

### 必須修正事項（優先度: 高）

- `ファイル名:diff上の行番号`
  - 問題点:
  - 修正方法:

### 推奨改善事項（優先度: 中）

- `ファイル名:diff上の行番号`
  - 改善提案:
  - 理由:

### 軽微な提案（優先度: 低）

- `ファイル名:diff上の行番号`
  - 提案:

## 注意事項

- 日本語でフィードバックする。
- 具体的で建設的な提案をする。
- 各指摘には可能な限りファイル名とdiff上の行番号を含める。
- 推測だけで断定しない。不明な場合は「確認が必要」と明記する。
- 調査した結果「問題なし」と判断した項目は出力しない。
- 指摘事項が1件もない場合は、可能であれば `OKです。指摘事項はありません。` とコメントする。
