---
name: dependency-quality-check
description: 依存関係、依存定義ファイル、lockfile、runtime version、package manager、ライセンス、脆弱性、supply chain、ビルド設定を対象に、ローカルで依存品質を確認するためのSkill。Codexが依存追加、依存更新、lockfile変更、runtime更新、CI/build設定変更、セキュリティ監査を確認するときに使う。
---

# 依存関係品質チェック

## 概要

このSkillは、依存関係の追加・更新・削除や、runtime / package manager / build設定変更をローカルで確認するために使う。特定の言語やpackage managerに固定せず、repoに定義済みのscriptsとlockfileを優先する。

## 手順

1. リポジトリ状況を把握する。
   - `AGENTS.md`、`README.md`、`docs/quality/project.md`、architecture / security docsがあれば読む。
   - `git status --short` と `git diff --name-only` で変更ファイルを確認する。
   - 依存定義ファイル、lockfile、workspace設定、runtime version、container、CI、build configの変更を確認する。

2. 変更種別を分類する。
   - 依存追加、削除、更新、downgrade。
   - lockfileのみの変更、依存定義ファイルのみの変更、両方の変更。
   - package manager、workspace、registry、runtime、compiler、build toolの変更。
   - transitive dependency、peer dependency、optional dependency、native dependencyの変化。
   - audit、license、supply chain、postinstall、binary download、codegenのリスク。

3. 確認深度を選ぶ。
   - `changed`: 変更された依存定義ファイル/lockfileと直接影響する依存を確認する。
   - `all`: 全体のinstall前提、静的解析、型検査（該当する場合）、test、build、auditを確認する。
   - `full`: 設定済みの場合、container build、E2E、runtime smoke、配布/実行成果物確認を含める。

## 優先する確認

- 依存定義ファイルとlockfileが整合している。
- 依存追加の目的がPR本文、Issue、docs、実装差分と一致している。
- 不要な依存、重複依存、巨大な依存、過剰なframework導入がない。
- runtime、package manager、workspace設定の変更がCIや開発手順に反映されている。
- transitive dependencyの大きな変化が意図的で、既存機能を壊さない。
- postinstall、native binary、remote download、codegen、registry変更などのsupply chainリスクが説明されている。
- 既知脆弱性、license違反、deprecated package、unmaintained packageのリスクが確認されている。
- lockfileだけの不自然な変更や、依存定義ファイルだけでlockfileが更新されていない状態がない。

## コマンド選択

repoに定義済みのscriptsと、対象言語/プラットフォームの既存ツールを優先する。

- 依存監査: 設定済みの脆弱性監査、license確認、dependency list、outdated確認。
- 整合確認: lockfile検証、依存解決確認、install前提確認、workspace/module整合確認。
- 通常品質確認: 静的解析、型検査（該当する場合）、test、build。
- 配布/実行環境確認: 設定済みのimage scan、policy check、build check、runtime smoke。

必要なツールが未導入の場合、品質チェック中に追加しない。代わりに依存定義ファイル/lockfile差分、既存scripts、docs、CI設定から確認し、未実行理由を報告する。

## セキュリティ連携

依存変更に既知脆弱性、credential漏えい、registry変更、postinstall、binary download、native code、permission増加が関係する場合は、`$security-quality-check` の観点も適用する。

## 報告

次の順で報告する。

1. 実行した依存確認コマンドと結果。
2. 脆弱性、license、supply chain、runtime互換性の指摘。
3. 依存定義ファイル/lockfile不整合、CI/docs更新漏れ。
4. 未実行のauditやbuild確認と理由。

`PASS`、`FAIL`、`WARN`、`SKIP` ラベルを使う。未実行チェックがある場合は、残るリスクも短く記載する。
