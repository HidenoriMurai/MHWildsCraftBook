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
| 初版・実演 | Linux ARM64・Vue | `dd10d3c` | 2026-12-17 | Testing | 8-6〜8-9の時間限定実演 | HTTPSのみ、DB非公開 | AWS東京、復旧訓練は別State | PT全200回、隔離切り戻し、時点指定復旧と別接続からの再取得に合格。公開中のAPI 73件で5xxなし | [確認表](../operations/release-checklist.md)・[Issue #46](https://github.com/HidenoriMurai/MHWildsCraftBook/issues/46)。訓練用State復旧・訓練用DB撤去済み。16時20分に外部受信0件、非公開の再計画で差分なし。実機・ログアウト・停止とIP返却の結果・請求は検証保留 |
