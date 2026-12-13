# WorkLog

このディレクトリは、進行中Issue / Pull Requestの作業状況と、継続的に残す運用台帳を短く管理する場所である。READMEはAGENTS.mdから参照される運用補助としてGit管理し、`release-history.md` も継続的なリリース履歴としてGit管理する。`current.md` と `follow-ups.md` は `.gitignore` によりGit管理外として扱う。

## 運用ルール

- バージョン別の追加機能、セキュリティ/権限対策、永続化/外部連携/実行時設定、品質確認は [`release-history.md`](./release-history.md) に記録する。
- 現在進行中の作業は `current.md` に記録する。
- Issue / Pull Requestが変わる時は、`current.md` の対象Issue、ブランチ、進捗、残タスクを入れ替える。
- 次回以降も残すべき課題は `follow-ups.md` に移す。
- 外部確認は、OKならworkLog更新を必須にしない。問題や持ち越しが出た時だけ、`current.md` または `follow-ups.md` に追記する。
- 詳細な議論、細かいコマンド履歴、外部サービスの実行ログはGitHub Issue / Pull Requestへ寄せる。
- APIキー、シークレット、トークン、パスワード、接続先URLなどの実値、公開可能キーの実値、個人情報は記載しない。

## ファイルの役割

| ファイル | Git管理 | 役割 |
| --- | --- | --- |
| `release-history.md` | する | バージョンごとの追加/変更機能、セキュリティ/プライバシー/権限、サーバーサイド/データ/外部サービス、品質確認を残す内部向けリリース履歴。 |
| `current.md` | しない | 現在進行中のIssue / Pull Requestの作業メモ。対象Issueが変わる時に入れ替える。 |
| `follow-ups.md` | しない | Issue横断で残す確認メモや、次回以降の持ち越し候補。正本はGitHub Issue / Pull Requestへ寄せる。 |

## 状態ラベル

- `未着手`: まだ作業していない。
- `進行中`: 実装または確認を進めている。
- `完了`: 現在の作業範囲で必要な実装、docs更新、ローカル確認が完了している。
- `持ち越し`: 別Issueまたは次回作業へ移す。

## 外部確認の扱い

- 外部確認の予定は `current.md` の「外部確認 / 次アクション」に短く置く。
- 外部確認がOKだった場合は、必要に応じてIssue / Pull Requestへ結果を残す。workLogは更新しなくてよい。
- 外部確認でNGが出た場合は、`Status` を `進行中` または `持ち越し` に戻し、原因と次アクションだけを短く追記する。
