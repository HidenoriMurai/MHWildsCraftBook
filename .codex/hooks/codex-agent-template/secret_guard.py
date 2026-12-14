"""Check staged paths and blobs. Never send matches, paths or command text to Codex."""
import re


COMMANDS = {"commit"}
STAGE = "コミット対象を確定できません。先に必要なファイルだけをステージし、git commit を単独で実行してください。"
PATH = "環境ファイル、認証ファイル、秘密鍵またはローカル作業メモがコミット対象です。対象を確認してください。"
VALUE = "秘密鍵または認証情報らしき値を検出しました。コミット対象を手元で確認してください。"
LARGE = "検査する変更が大きすぎます。コミットを小さく分けてください。"
MAX_BYTES = 32 * 1024 * 1024
KEY = re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|"
                 rb"\b(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|xox[baprs]-)[A-Za-z0-9_-]{24,}|"
                 rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")
ASSIGN = re.compile(
    rb"""(?i)(?:\b|_)(?:api[_-]?key|(?:access|refresh|auth)[_-]?token|token|password|"""
    rb"""(?:client[_-]?)?secret|secret[_-]?(?:access[_-]?)?key)["']?[ \t]*[:=][ \t]*(["'\x60]?)"""
    rb"""([a-z0-9+_./=@%-]{12,})"""
)
EXAMPLE = re.compile(rb"(?i)^(?:example|dummy|placeholder|replace[_-]?me|your[_-]|change[_-]?me|x+$)")
REFERENCE = re.compile(rb"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*")
SOURCE = (b".py", b".js", b".jsx", b".mjs", b".cjs", b".ts", b".tsx", b".mts", b".cts",
          b".java", b".kt", b".swift", b".go", b".rs", b".cs", b".rb", b".php")
CHANGES_SNAPSHOT = ("--all", "--include", "--only", "--interactive", "--patch",
                    "--pathspec-from-file")
FIXUP_OPTIONS = ("--fixup", "--fixu", "--fix")  # --fi is ambiguous with --file.
TAKES_VALUE = ("--message", "--file", "--author", "--date", "--reuse-message",
               "--reedit-message", "--trailer", "--template", "--squash", "--cleanup",
               *FIXUP_OPTIONS)


def protected(path):
    path = path.lower()
    name = path.rsplit(b"/", 1)[-1]
    if path.startswith(b"docs/worklog/"):
        return path not in (b"docs/worklog/readme.md", b"docs/worklog/release-history.md")
    if name == b".env" or name.startswith(b".env."):
        return not name.endswith(b".example")
    return (name in {b"id_rsa", b"id_ed25519", b"id_ecdsa", b"credentials.json",
                     b"service-account.json", b".netrc", b".npmrc"}
            or name.endswith((b".key", b".pem", b".p12", b".pfx", b".jks")))


def has_secret(blob, source):
    if KEY.search(blob):
        return True
    for match in ASSIGN.finditer(blob):
        quote, value = match.groups()
        if source and not quote and REFERENCE.fullmatch(value):
            continue
        if not EXAMPLE.match(value):
            return True
    return False


def staged_only(args):
    # A pathspec or an option such as -a can commit a different snapshot.
    it = iter(args)
    for arg in it:
        if arg == "--":
            return next(it, None) is None
        if arg.startswith("--"):
            # Git also accepts unambiguous prefixes, including --option=value.
            option, attached, value = arg.partition("=")
            if any(name.startswith(option) for name in CHANGES_SNAPSHOT):
                return False
            if option in TAKES_VALUE and not attached:
                value = next(it, None)
                if value is None:
                    return False
            # --fixup=reword:<commit> implies --only and ignores the index.
            if option in FIXUP_OPTIONS and value.startswith("reword:"):
                return False
        elif arg.startswith("-"):
            for i, option in enumerate(arg[1:], start=1):
                if option in "aiop":
                    return False
                if option in "Su":  # Optional signing key or untracked-files mode is attached.
                    break
                if option in "mFCctU":
                    if i == len(arg) - 1:
                        next(it, None)
                    break
        else:
            return False
    return True


def check(command, args, root, git):
    if not staged_only(args):
        return STAGE
    # Raw -z output preserves whitespace, newlines and non-UTF-8 filenames.
    raw = git(root, "diff", "--cached", "--raw", "--no-abbrev", "-z",
              "--no-ext-diff", "--no-textconv", "--no-renames", "--diff-filter=ACMT")
    fields = raw.split(b"\0")
    source_only = {}
    for i in range(0, len(fields) - 1, 2):
        _, mode, _, oid, _ = fields[i].split()
        path = fields[i + 1]
        if protected(path):
            return PATH
        if mode != b"160000":  # A gitlink points to a commit in another repository.
            # Identical content shared with a config file gets the stricter check.
            source_only[oid] = source_only.get(oid, True) and path.lower().endswith(SOURCE)
    if not source_only:
        return
    # Inspect immutable index objects, including examples. Never follow symlinks.
    data = b"".join(oid + b"\n" for oid in sorted(source_only))
    sizes = git(root, "cat-file", "--batch-check", data=data).splitlines()
    if len(sizes) != len(source_only):
        raise ValueError("Incomplete index")
    total = 0
    for line in sizes:
        oid, kind, size = line.split()
        if oid not in source_only or kind != b"blob":
            raise ValueError("Unexpected object")
        total += int(size)
    if total > MAX_BYTES:
        return LARGE
    blobs = git(root, "cat-file", "--batch", data=data)
    if len(blobs) != total + sum(len(line) + 2 for line in sizes):
        raise ValueError("Incomplete staged content")
    offset = 0
    for header in sizes:
        oid, _, size = header.split()
        start = offset + len(header) + 1
        end = start + int(size)
        if blobs[offset:start] != header + b"\n" or blobs[end:end + 1] != b"\n":
            raise ValueError("Invalid staged object")
        if has_secret(blobs[start:end], source_only[oid]):
            return VALUE
        offset = end + 1
