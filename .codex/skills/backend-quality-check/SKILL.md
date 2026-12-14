---
name: backend-quality-check
description: API・サーバー処理・データ永続化・移行・認証認可・ジョブ・外部連携の実装中、個々の処理を単独で試せる時点と修正後に使う。データ境界、同時更新、重複処理、異常終了、関連処理の回帰をローカルで確認し、プッシュ前の検証にも使う。
---

# バックエンド品質チェック

## 実行タイミング

処理を単独で試せるようになったら、画面の完成を待たずに `changed` を実行する。本番・外部環境には触れず、ローカルで [機能別チェックの共通基準](../feature-quality-check/SKILL.md#共通の検証基準) を適用する。認証・認可、データ移行、シークレット、データ分離は高リスクとして扱う。

## 手順

1. リポジトリ状況を把握する。
   - `AGENTS.md` があれば読む。
   - 指定された変更範囲と `git status --short`、`git diff --name-only` から対象を特定し、同じデータや契約を使う呼び出し元も確認する。
   - 依存定義/workspace設定、データ移行、function/job、interface route、データアクセス設定、ローカル実行環境、テスト設定を確認する。

2. バックエンドの対象領域を分類する。
   - 永続化: データ移行、schema、seeds、生成物、stored functions、policies。
   - サーバーサイド/interface: route handlers、services、repositories、adapters、validation schemas。
   - 認証/認可: session handling、role checks、tenant boundaries、user-owned data isolation。
   - job/functions: handlers、実行時設定、privileged operations。
   - 共有契約: DTO、生成物、API contracts、共有validation modules。

3. 実行モードを選ぶ。
   - `changed`: 標準。変更されたバックエンドファイルに関係するチェックを実行する。
   - `all`: 設定済みのバックエンド静的解析、型検査（該当する場合）、単体テスト、データ移行/schema確認を実行する。
   - `full`: 設定されている場合、ローカル永続化環境、結合テスト、権限テスト、function smoke確認を含める。

## コマンド選択

リポジトリ定義のscriptsを優先する。

- root scripts: 静的解析、型検査（該当する場合）、test、build、バックエンド固有scriptsなど、repo直下に定義された確認コマンド。
- workspace scripts: workspaceやmodule指定で対象領域の静的解析、型検査（該当する場合）、test、buildを実行する。
- 永続化確認: 設定済みのデータ移行lint、schema diff、永続化層test、policy test、seed validationを使う。
- function確認: function unit testやlocal serving用のrepository scriptsを使う。
- その他の実行環境: 設定済みの場合、言語/プラットフォーム標準のtest、build、framework固有チェックなどrepoの標準ツールを使う。

ユーザーが明示し、プロジェクトルールで許可されている場合を除き、ローカル品質チェックの一部として外部反映、本番データ移行、cloud update、依存関係変更を実行しない。

## 確認範囲

関係する場合は次を確認する。

- データ移行安全性: 決定的な順序、reversibleまたは意図が明確な変更、明示承認のない破壊的データ損失がないこと、必要な生成物更新。
- データ境界は、許容範囲、NULLの可否、一意制約、外部キー、列挙値、状態遷移、論理削除を確認する。
- 同時更新や同一要求の再送時は、応答と保存結果を照合し、意図しない上書きや二重処理がないか確認する。
- 途中の異常終了や外部連携のタイムアウト時は、部分更新の有無、再試行後の整合性、同じデータを扱う既存処理への影響を確認する。
- 認可: user-owned data isolation、admin-only operations、least-privilege policies、service credential containment。
- 認証境界: provider IDやsession型がプロジェクトのadapter/repository境界で変換されていること。
- インターフェース契約: request validation、response shape、error handling、必要な箇所のidempotency。
- シークレット: service credential、token、password、private env valueがclient codeやdocsにcommitされていないこと。
- 結合挙動: 重要フローでローカル永続化環境とアプリケーション操作を組み合わせて確認する。

## 報告

`PASS`、`FAIL`、`WARN`、`SKIP` で実行内容と結果を示し、セキュリティ・データ移行・認可の指摘を優先する。テスト不足、未実行理由、起動しなかったローカル環境を明記する。
