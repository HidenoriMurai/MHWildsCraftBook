# アーキテクチャ方針テンプレート

このテンプレートは、プロジェクトの構造、依存境界、データフロー、外部サービス境界、運用前提を定義するために使う。技術スタックを固定するためではなく、どのような技術を選んだ場合でもCodexと開発者が判断を揃えられるようにするための文書である。

## 1. 目的

- このアーキテクチャ文書で守りたい判断:
- 対象範囲:
- 対象外:

## 2. システム構成

- 実行単位 / サービス / モジュール:
- 実行環境:
- 配布 / 配置単位:
- 永続化ストア:
- 外部サービス:
- 開発 / 検証 / 本番環境:

```mermaid
flowchart LR
  User["User / Client"] --> App["Application"]
  App --> Domain["Domain / Use case"]
  Domain --> Data["Data access / Repository"]
  Data --> Store["Persistence / Storage"]
  App --> External["External service"]
```

## 3. 依存境界

- 表示 / 操作 / presentation層:
- domain / use case層:
- service層:
- repository / data access層:
- adapter / provider境界:
- infrastructure層:
- 共有モジュール / 共通契約:

## 4. データフロー

- 主要な読み取りフロー:
- 主要な作成 / 更新 / 削除フロー:
- 非同期処理 / queue / batch / job:
- cache / sync / retry:
- エラー処理:

## 5. 認証 / 認可 / 所有者境界

- 認証方式:
- ロール / 権限:
- 所有者判定:
- 管理者 / 特権操作:
- tenant / workspace / organization境界:
- 特権credential / private keyの扱い:

## 6. 外部サービス境界

- 外部SDK / API / コネクタを直接呼べる層:
- 外部provider固有IDやresponse形式を閉じ込める層:
- retry / timeout / rate limit:
- provider障害時のfallback:
- vendor lock-inを許容する範囲:

## 7. データ設計方針

- スキーマ / モデル / エンティティ:
- データ移行:
- 生成物 / 生成型:
- validation:
- 監査ログ / イベント:
- 個人情報 / 機密情報:
- retention / deletion:

## 8. 品質 / テスト境界

- 単体テスト対象:
- 結合テスト対象:
- E2E / smoke対象:
- ローカル実行環境 / emulator:
- CI / release前品質ゲート:
- 手動確認:

## 9. 運用 / リリース

- 検証 / ステージング / 本番など:
- 配布 / 配置 / 反映:
- rollback:
- データ移行適用:
- observability:
- incident / support:

## 10. 変更ルール

- この文書を更新するタイミング:
- 関連して更新するdocs:
- 例外を許可する条件:
- 未決定事項:
