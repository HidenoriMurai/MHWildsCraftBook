# Release History

配布した版ごとに、変更点と確認結果を記録する内部向けの台帳。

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
| 初版・実演 | Linux ARM64・Vue | `dd10d3c` | 2026-12-17 | Testing | 8-6〜8-9の時間限定実演 | HTTPSのみ、DB非公開 | AWS東京、訓練環境は撤去済み | 性能200回、切り戻し、時点指定復旧に合格。API 73件で5xxなし。iPhone・Macの実機確認完了（本人申告） | 16時20分に公開終了。[公開記録](../operations/release-checklist.md#8-9-外部公開)に実機確認の範囲と保留項目を記載。ログアウト、停止・IP返却、実演環境の撤去・請求は[終了確認](../operations/release-checklist.md#撤去と翌日の確認)を参照 |
