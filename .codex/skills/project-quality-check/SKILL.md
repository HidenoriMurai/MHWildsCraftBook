---
name: project-quality-check
description: AGENTS.mdルール、docs主導の設計判断、プロジェクト固有のアーキテクチャ境界、外部サービス境界、シークレット管理、機能docs整合性、ローカルプッシュ前確認を検証する汎用プロジェクト品質チェックSkill。Codexが特定リポジトリで作業する場合、またはcommit/push前にプロジェクト固有品質を確認する場合に使う。
---

# プロジェクト品質チェック

## 概要

このSkillは、汎用のユーザー接点、サーバーサイド/データ、docsチェックだけでは判断できない、プロジェクト固有ルールと設計境界を確認するために使う。コピー先プロジェクトでは、このSkillに固有のarchitecture、security、release、外部サービス方針を追記する。

## 必須コンテキスト

プロジェクト固有の判断をする前に、存在する場合は次のファイルを読む。

- `AGENTS.md`
- `README.md`
- `docs/quality/project.md`
- `docs/architecture-template.md` または実プロジェクトのarchitecture docs
- 関連する機能定義、機能別品質仕様、architecture docs、runbook
- 依存定義/workspace設定、CI設定、配布/配置設定、env example

## プロジェクト確認

関係する場合は次のルールを確認する。

- GitHub運用: `main` への直接push禁止、変更はIssue/PRに紐付け、PR本文と実変更が一致していること。
- 現在状態の正確性: READMEやdocsが、存在しない実行単位、module、サーバーサイド処理、scriptを実装済みのように主張していないこと。
- source of truth: プロジェクト技術設計は `docs/` またはAGENTS.mdで定めたsource-of-truthに従っていること。
- architecture boundary: 表示/操作、domain、service、repository、adapter、infrastructureの依存境界を越えて実装詳細が漏れていないこと。
- provider containment: 外部SDK、永続化client、auth provider session、raw response、provider IDsを必要な境界内に閉じ込めていること。
- identity boundary: application-level ownership、tenant、role、provider user IDの使い分けが文書化された方針と一致していること。
- privileged credential boundary: service credential、admin token、private keyは許可されたサーバーサイド、CI、local admin script内に閉じ込めること。
- execution split: mobile、web、admin、backend、workerなど、対象プロジェクトで定義した責務分離がプロジェクト方針と一致していること。
- local execution: docsが意図的に変更しない限り、ローカル確認は本番環境へ触れずに実行すること。
- feature docs sync: 挙動変更時は、関係するfeature docs、quality docs、README、runbookを確認すること。
- feature quality coverage: 機能定義と機能別品質仕様を1対1で管理すると定めたプロジェクトでは、slug対応が崩れていないこと。

## 固有リスクの追記テンプレート

コピー先プロジェクトでは、次のような固有リスクをこの節に追加する。

- 認証/認可方式と管理者権限境界。
- 永続化、storage、queue、job/function、external APIのprovider固有ルール。
- ログ、監視、PII、監査イベント、保持期間。
- 検証環境/staging/production、実機確認、release branch、配布/反映の扱い。
- モバイル、管理画面、CLI、workerなどの分離ルール。

## 報告

日本語プロジェクトでは日本語で報告する。それ以外ではユーザーの言語に合わせる。プロジェクト固有の違反を先に出し、その後に未実行チェックを示す。`PASS`、`FAIL`、`WARN`、`SKIP` ラベルを使う。
