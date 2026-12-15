# コンテナ内の起動検査・SQL確認専用。パスワードを引数やログに出さない。
set -eu
local_mysql() {
  mysql --defaults-extra-file=<(printf '[client]\npassword=%s\n' "$(< "$MYSQL_ROOT_PASSWORD_FILE")") \
    --protocol=SOCKET --user=root --database="$MYSQL_DATABASE" \
    --batch --skip-column-names "$@"
}

# 初期化中の一時サーバーはソケット接続に応答するが、TCP待受は無効。
test "$(local_mysql --execute='SELECT @@global.skip_networking')" = 0
local_mysql "$@"
