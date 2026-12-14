# Codex Project Rules

このプロジェクトでCodexが作業する場合は、作業開始時に必ずこのファイルを確認し、ここに書かれた運用ルールに従うこと。

## 1. 基本方針

- Codex向けのプロジェクト運用ルールは、この `AGENTS.md` を唯一の正とする。
- このファイルはCodex向けの運用ルールである。プロジェクトが選択したフックはルールの一部を補助する。未導入時や検出対象外の操作にも同じルールを適用する。
- プロジェクト固有の技術設計方針は `docs/` 配下を正とし、作業時に関連ドキュメントを確認する。
- 低リスクの読み取り、調査、検証は、ユーザーの作業を進めるために実行してよい。
- 破壊的・不可逆な操作は禁止する。外部環境に影響する操作は第7〜9項の条件を満たす場合に限る。
- 禁止操作と事前確認が必要な操作は第9項に従う。判断に迷う場合は実行前にユーザーへ確認する。
- APIキー、シークレット、トークン、パスワード、接続先URLなどの実値、公開可能キーの実値、個人情報をコード、docs、workLog、Issue、PR本文に含めない。

## 2. 作業開始時の確認

作業開始時は、次の順に確認する。

1. `AGENTS.md`
2. `git status` と現在ブランチ
3. open Pull Request と open Issue
4. 対象作業に関係する `docs/`、機能定義、品質仕様
5. 作業状況台帳を使う場合は、対象Issue / Pull Requestと完了状況

未マージPull Requestや未クローズIssueがある場合は、[3. Issue / Pull Request 集約](#3-issue--pull-request-集約) に従う。

## 3. Issue / Pull Request 集約

- 全ての変更作業はIssueに紐付ける。
- 未マージPull Requestが存在する場合、新しいIssue、作業ブランチ、Pull Requestは作成せず、既存Pull Requestのブランチへ変更を追加する。
- 未クローズIssueが存在し、対応するPull Requestがまだない場合は、そのIssueに紐づくブランチとPull Requestを作成する。新しいIssueは作成しない。
- 未クローズIssueまたは未マージPull Requestが存在する場合、新しい変更は内容に関わらず既存のIssue / Pull Requestに含める。
- IssueやPull Requestが複数存在する場合は、作業前にユーザーへ統合先となる1件を確認し、以後の変更はその1件へ集約する。
- open Issueとopen Pull Requestが存在しない場合のみ、作業前に `gh issue create` でIssueを作成する。
- Issueには目的、背景、受け入れ条件、対象範囲を記載する。既存Issueに含める場合は、必要に応じて目的や受け入れ条件を追記する。

## 4. ブランチ / コミット / Pull Request

- `main` への直接コミット・直接pushを禁止し、反映はPull Request経由に限る。push先は現在のブランチ名だけでなく、リモートの更新先で判断する。
- 新規に作業ブランチを作成する場合は、必ず `main` から作成する。
- 既に未マージPull Requestが存在する場合は、そのPull Requestの作業ブランチを継続利用する。
- ブランチ名は `<type>/<issue-number>-<short-kebab-summary>` とする。
- 許可する `type` は `feature`, `fix`, `docs`, `chore` とする。
- Codexが作成するコミットメッセージの件名は日本語で記述する。英語のみの件名は禁止する。
- PR作成時は `.github/pull_request_template.md` を本文の土台として使い、各項目を埋める。
- PR本文には `Closes #N` を記載し、対象Issueを必ず紐付ける。
- PR作成前に、変更範囲に必要な自動テスト、静的解析、ビルド、型検査（該当する場合）、またはドキュメント確認を実行する。
- PRマージ後は、GitHub上でIssueが適切にクローズまたは参照されていることを確認する。

## 5. 作業状況台帳

- 作業状況台帳またはローカルworkLogを使う場合は、対象Issue / Pull Request、作業内容、完了判断、対応状況を短く記録する。
- workLogのファイル構成、状態ラベル、更新タイミングは [`docs/workLog/README.md`](docs/workLog/README.md) を参照する。このREADMEは本節の運用補助であり、AGENTS.mdと矛盾する場合はAGENTS.mdを優先する。
- 対象Issue / Pull Requestが変わる時は、作業ブランチ作成と同じ作業開始の節目で台帳内容を入れ替える。初期化だけのIssue、ブランチ、Pull Requestは作成しない。
- Issue対応中は、作業開始、実装完了、確認完了、持ち越し発生などの節目で対応状況を更新する。
- 完了済みIssueを指す台帳が「未完了」「未確認」「未着手」などを示している場合は、上書き前にユーザーへ確認する。
- 詳細な議論、調査ログ、細かいコマンド履歴はGitHub Issue / Pull Requestへ寄せる。
- 確認済みで残すべき情報だけを仕様docs、確認手順書、Issue / Pull Requestへ反映し、長期課題はGitHub Issue / Pull Request、安定docs、またはworkLogのfollow-up / backlog系ファイルへ分離する。

## 6. 機能定義 / 品質仕様

- 導入時に選んだコースと変更の影響範囲は [品質チェック方針](docs/quality/project.md) で確認する。コースにかかわらず本ファイルの確認・禁止事項を守る。
- 機能実装、仕様変更、回帰修正、レビュー、プッシュ前確認を行う場合は、対象機能の機能定義と機能別品質仕様を確認する。
- 機能定義を `docs/feature/<slug>.md` に置くプロジェクトでは、対応する品質仕様を `docs/quality/features/<slug>.md` に置く。
- `docs/feature/*.md` に対応する品質仕様が存在しない状態を通常運用上の不備として扱う場合は、該当変更のPR内で作成または復旧する。
- 機能定義を変更した場合は、対応する機能別品質仕様の受け入れ条件、テスト観点、回帰観点、手動確認も同じPRで確認し、必要に応じて更新する。

### 開発中の確認

1. 新機能・仕様変更・不具合修正ごとに、受け入れ条件・未決定事項・影響範囲を短く提示する。未決定事項を解消し、必ずユーザーの明示的な合意を得てから実装する。合意済みの計画に変更が生じたら、その点だけ改めて合意を得る。
2. 実装前に [`$feature-quality-check`](.codex/skills/feature-quality-check/SKILL.md) で検証内容を決める。
3. 単独で検証できる変更単位ごとに、画面は [`$frontend-quality-check`](.codex/skills/frontend-quality-check/SKILL.md)、サーバー処理は [`$backend-quality-check`](.codex/skills/backend-quality-check/SKILL.md) を `changed` で実行する。
4. 接続可能になり次第、`$feature-quality-check` で機能単位の結合確認を行う。
5. プッシュ前に [`$pre-push-quality-gate`](.codex/skills/pre-push-quality-gate/SKILL.md) で変更全体を確認し、実行コマンド、機能別品質仕様の確認結果、再利用した結果の根拠、未実行の理由を報告する。

途中の正常な結果は簡潔に伝える。問題発生時と完了報告では、受け入れ条件ごとに「確認済み」「検証保留」「不合格」を区別し、根拠（実行コマンドや手動確認の結果）、未実行の理由、残るリスクを示す。未検証の動作は完了と断定しない。

## 7. 固定確認ブランチ / staging

- 固定確認ブランチは、`staging`、`preview`、`release-candidate` など、外部確認環境へ確認対象の成果物を届けるための長期ブランチであり、`main` の完全ミラーではない。
- 通常の実装や修正は、`main` から作成したIssue作業ブランチ、または既存Pull Requestブランチで行う。固定確認ブランチは作業起点にせず、直接実装、修正、仕様変更を行わない。
- 固定確認ブランチはIssue作業ブランチではないため、Issue番号入りブランチ名ルールの対象外とする。
- 固定確認ブランチへの反映は、対象Issueの作業ブランチまたは `main` の内容を確認環境へ届ける時だけ行う。
- 反映前に、対象Issue、作業ブランチ、反映するcommit範囲、起動または更新される外部反映処理や確認環境を説明し、ユーザーの明示確認を取る。
- docs、AGENTS.md、`.gitignore`、PRテンプレート、レビュー手順など、実行成果物、永続化スキーマ、配布/配置設定、実行時設定に影響しない変更は、それだけを理由に反映しない。
- 後続の実行成果物変更を反映する際、`main` に入っている非実行差分が一緒に含まれるのは許容する。その場合は、外部確認が必要な実行差分と、同時に含まれる非実行差分を分けて伝える。
- 実行成果物や外部環境へ影響するか判断に迷う場合は、反映前にユーザーへ確認する。
- 確認結果は対象Issue、Pull Request、または関連ドキュメントに記録する。固定確認ブランチで確認済みでも、`main` 反映後の本番向け設定、実行時設定、配布/反映成功、最小スモーク確認は省略しない。
- 導入コースに応じ、リリース前後の確認には [`$release-quality-check`](.codex/skills/release-quality-check/SKILL.md) を使う。Production で必須の確認が残る場合は該当段階の判定を保留する。この確認はデプロイや復旧操作の許可を兼ねない。

## 8. gh コマンド

- ローカルの `gh` 認証はkeyringを利用しているため、Codexのサンドボックス内では認証情報にアクセスできない場合がある。
- Issue、Pull Request、認証状態確認などの一般的な `gh` コマンドは、ユーザー確認なしでサンドボックス外実行してよい。
- 対象例: `gh auth status`, `gh issue list`, `gh issue view`, `gh issue create`, `gh pr list`, `gh pr view`, `gh pr create`, `gh pr edit`, `gh repo view`。
- `gh` やGitHub連携を使う場合も第4項と第9項に従う。一般的な操作の許可にPull Requestのマージは含まれない。

## 9. 許可コマンド / 禁止コマンド

実行してよい操作:

- ファイル、ディレクトリの読み取り、検索、一覧表示。
- Gitの状態確認、差分確認、履歴確認。
- 自動テスト、静的解析、ビルド、型検査（該当する場合）などの検証。
- ユーザーから明示依頼があり、第4項の条件を満たす通常の `git add`、`git commit`、`git push`。

実行してはいけない操作:

- ファイルやディレクトリの削除、移動。
- Git履歴や作業ツリーを破棄する操作。
- 強制pushとリモート履歴の書き換えは全ブランチで一律禁止する。`--force`、`-f`、`--force-with-lease`、先頭に `+` を付けたrefspecも対象とする。
- 権限、所有者を変更する操作。
- プロセス終了、OS停止、再起動など環境に影響する操作。

代表例: `rm`, `rmdir`, `mv`, `git reset --hard`, `git clean`, `git branch -D`, `git checkout --`, `git restore .`, `git push --force`, `chmod`, `chown`, `kill`, `shutdown`, `reboot`

実行前にユーザーへ明示確認する操作:

- 禁止操作に該当しない履歴変更（`git merge`、`git rebase`、`git cherry-pick`、`git revert` など）、Pull Requestのマージ、ルールの削除。
- デプロイ、外部サービス更新、依存関係の追加・削除など、プロジェクト外へ影響しうる操作。第8項の一般的なIssue / Pull Request操作は同項に従う。

## 10. Review Guidelines

CodexのPull Requestレビューでは、このPRで変更されたファイルを確認し、詳細なレビュー手順、観点、出力形式は [`code_review.md`](code_review.md) に従う。

レビュー運用ルールは、この `AGENTS.md` から参照する `code_review.md` を正とし、PRテンプレートには記載しない。

レビュー本文、インラインコメント、要約、説明、改善提案はすべて日本語で出力し、英語のみのレビューコメントは禁止する。

再レビュー対応を依頼された場合は [修正と再レビューの手順](code_review.md#修正と再レビュー) に従う。3周後も指摘が残れば自動修正と追加pushを止め、残件と方針を報告してユーザーの指示を待つ。
