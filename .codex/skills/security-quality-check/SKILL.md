---
name: security-quality-check
description: 認証、認可、シークレット、個人情報、ログ、外部サービス境界、入力検証、脆弱な実装パターンを対象に、ローカルでセキュリティ品質を確認するためのSkill。Codexがセキュリティレビュー、プッシュ前確認、権限変更、credential変更、ログ変更、外部連携変更を確認するときに使う。
---

# セキュリティ品質チェック

## 概要

このSkillは、特定の技術スタックに依存せず、セキュリティ上の退行をローカルで確認するために使う。本番環境、外部管理画面、secret値には触れず、repo内のコード、docs、設定、テスト、env exampleを確認する。

## 手順

1. リポジトリ状況を把握する。
   - `AGENTS.md`、`README.md`、`docs/quality/project.md`、security / architecture docsがあれば読む。
   - `git status --short` と `git diff --name-only` で変更ファイルを確認する。
   - 認証、認可、実行時設定、CI、logging、外部連携、永続化、storage、job/function、特権機能に関係する変更を優先して読む。

2. 変更をリスク領域へ分類する。
   - 認証: session、token、OAuth、password、MFA、logout、account linking。
   - 認可: role、owner、tenant、admin、policy、permission checks。
   - 秘密情報: API key、private key、service credential、token、password、接続先URLなどの実値。
   - 個人情報: email、電話番号、住所、氏名、自由入力、認証ID、決済情報。
   - 入力境界: validation、escaping、file upload、query、command、template、redirect。
   - 外部境界: SDK、webhook、callback、signature verification、rate limit、retry。
   - ログ/監視: PII、secret、認証ヘッダー、本文データ、監査イベント、保持期間。

3. 確認深度を選ぶ。
   - `changed`: 変更差分と直接関係するセキュリティ境界を確認する。
   - `all`: セキュリティ関連設定、env example、CI、auth flows、logs、データアクセスpolicyを広めに確認する。
   - `full`: 設定済みの場合、ローカル実行環境で認可、policy、webhook、E2E smokeを確認する。

## 優先する確認

- シークレットがコード、docs、Issue/PR向け文面、env example、配布/クライアント向け成果物へ混入していない。
- 公開可能keyとsecret keyの扱いが区別されている。
- 認証済みユーザー、匿名ユーザー、管理者、別tenant/別ownerの境界が壊れていない。
- 特権操作はサーバーサイド、CI、local admin scriptなど許可された場所に閉じている。
- 入力値は境界で検証され、SQL/command/template/HTML/redirect/file pathなどに安全に渡されている。
- 外部webhookやcallbackは署名、送信元、replay、idempotency、失敗時を確認している。
- ログ、監視、analytics、error reportingにsecret、token、認証ヘッダー、本文データ、過剰な個人情報が出ていない。
- 権限変更、データ移行、policy変更にはテストまたは手動確認の根拠がある。
- セキュリティ例外を許可する場合は、理由、範囲、期限、代替策がdocsまたはIssue/PRに残っている。

## コマンド選択

repoに定義済みのscriptsを優先する。

- 静的解析、型検査（該当する場合）、test、buildなど通常の品質確認。
- secret scan、dependency audit、SAST、policy test、データアクセスpolicy test、webhook testなど、repoに設定済みのsecurity scripts。
- scriptsがない場合は、`rg` によるsecretらしき文字列、危険API、認証ヘッダー、PIIログ、unsafe DOM/SQL/command usageの静的確認を行う。

品質チェック中に依存関係追加、外部secret取得、本番環境更新、外部反映、remote環境へのデータ移行は実行しない。

## 報告

セキュリティ上のpush停止要因を最初に出す。

- `FAIL`: secret混入、認可抜け、特権境界違反、危険な入力処理、PII/secretログ、破壊的データリスク。
- `WARN`: テスト不足、docs不足、確認できない外部境界、手動確認が必要な権限変更。
- `PASS`: 実行した確認と安全と判断した根拠。
- `SKIP`: 未実行の確認と理由。

可能な限り、ファイル名、行番号、修正方法、未実行理由を含める。
