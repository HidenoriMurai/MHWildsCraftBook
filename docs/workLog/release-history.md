# Release History

このファイルは、内部向けバージョン別リリース履歴である。ユーザー公開用のリリースノートではなく、運用側が「どのバージョンに何が含まれ、どの確認を通したか」を短く把握するために使う。

## 運用ルール

- バージョンを上げるたびに、下の表へ1行追加する。
- 表には要約だけを残し、詳細な議論、コマンド履歴、外部サービスの実行ログはIssue / Pull Request / runbookへ寄せる。
- `Artifact / Build` は対象プロジェクトの成果物番号、build number、artifact ID、release candidate番号などを記録する。未確定時は `TBD` とする。
- `Commit` はrelease artifactや外部提出に使ったsource commitの短縮SHAを記録する。未確定時は `TBD` とする。
- `Status` は `Preparing`, `Testing`, `Submitted`, `Released`, `Superseded` のいずれかを基本にする。
- 公開前後の根拠は [リリース確認表](../operations/release-checklist.md) を参照し、Quality Gates と Notes に判定と未確認点を記す。
- APIキー、シークレット、トークン、パスワード、接続先URLなどの実値、公開可能キーの実値、デモアカウント情報、個人情報は記載しない。

| Version | Artifact / Build | Commit | Release Date | Status | Added / Changed Features | Security / Privacy / Permissions | Data / External Services | Quality Gates | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TBD | TBD | TBD | TBD | Preparing | TBD | TBD | TBD | TBD | TBD |
