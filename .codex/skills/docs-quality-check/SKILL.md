---
name: docs-quality-check
description: Markdown、README、architecture docs、feature specs、Mermaid図、リンク、変更メモ、ドキュメント整合性を対象に、ローカルでプッシュ前のドキュメント品質チェックを行うためのSkill。Codexがドキュメント変更を確認し、Markdown lint、リンク確認、Mermaid確認、format確認、仕様整合確認を実行または提案するときに使う。
---

# ドキュメント品質チェック

## 概要

このSkillは、ドキュメント変更をローカルで検証し、docsをコード、設定、プロダクト判断、運用ルールと揃えるために使う。まずリポジトリ定義のドキュメントチェックを優先し、なければ静的確認に切り替える。

## 手順

1. リポジトリ状況を把握する。
   - `AGENTS.md` があれば読む。
   - `git status --short` と `git diff --name-only` で変更されたdocsを確認する。
   - `README.md`、主要docs index、docs設定、scripts/task定義、docs固有ツールを確認する。

2. ドキュメントの対象領域を分類する。
   - Product/spec docs: requirements、features、screens、architecture、永続化、infrastructure。
   - Developer docs: setup、scripts、quality gates、interface contracts。
   - ワークフローdocs: issue/PR rules、review guidelines、CI instructions。
   - テンプレートdocs: `docs/feature-template.md`、`docs/architecture-template.md`、`docs/quality/feature-template.md` など。
   - 生成docs: プロジェクトが生成物を追跡すると定めていない限り、source-of-truthファイルだけを編集する。

3. 実行モードを選ぶ。
   - `changed`: 標準。変更docsと、それらがリンクまたは依存するdocsを確認する。
   - `all`: 全docs index、リンク、format、図を確認する。
   - `full`: 設定されている場合、rendered docsまたはツールによるdiagram/link検証を含める。

## コマンド選択

既存scriptsを優先する。

- 設定済みの場合はdocs check、Markdown lint、format checkなど、repoに定義されたドキュメント確認コマンド。
- 設定済みの場合はリンク確認ツール、repo固有scriptなどのリンク確認script。
- Mermaid検証/renderingは、repoに設定済みツールがある場合のみ実行する。

ツールがない場合は手動で確認する。

- 相対リンクが存在するファイルを指していること。可能ならanchorも確認する。
- table、code fence、Mermaid fence、headingが正しい形式であること。
- README、docs index、変更されたfeature docsが互いに矛盾していないこと。
- 実装挙動が適切なsource-of-truth docに記載されていること。
- architecture docsがある場合は `docs/architecture-template.md` の依存境界、外部サービス境界、運用前提と矛盾していないこと。
- 機能定義と機能別品質仕様を導入している場合、slugと受け入れ条件が整合していること。
- TODO/FIXME印が意図的で、必要な受け入れ条件の代わりになっていないこと。

ユーザーが依頼した場合、またはrepoにローカルコマンドがある場合を除き、ネットワークを使うリンク確認は避ける。

## 整合性確認

docsがコードや設定を説明する場合は、次を確認する。

- scripts/task定義、実行単位、modules、実行時設定、directoriesの名前がrepoと一致している。
- runtime/toolchain versionが依存定義ファイル、または意図的に文書化された将来方針と一致している。
- architecture docsが依存境界と配布/配置前提に合っている。
- feature docsが利用者フロー、永続化制約、acceptance scenariosに合っている。
- quality project docs、feature quality template、AGENTS.md、`.codex/skills/*` の品質運用ルールが矛盾していない。
- READMEが現在状態を正確に説明している。

## 報告

次の順で報告する。

1. 実行したコマンド/チェックと結果。
2. リンク切れ、Markdown形式不備、矛盾するdocs。
3. コードや設定変更に対するdocs更新漏れ。
4. 警告または未実行チェックと理由。

`PASS`、`FAIL`、`WARN`、`SKIP` ラベルを使う。提案する文言は短く具体的にする。
