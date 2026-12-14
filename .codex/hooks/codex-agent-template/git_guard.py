"""Guard explicit Git writes. The runner never runs a user-supplied Git command."""
import re


COMMANDS = {"commit", "push", "branch", "reset", "clean", "checkout", "switch", "restore"}
MAIN = "main への直接コミット・push は禁止です。作業ブランチと PR を使ってください。"
FORCE = "強制 push は全ブランチで禁止です。差分と履歴を確認してください。"
DISCARD = "履歴や作業内容を破棄する操作を検出しました。変更を保持してください。"
UNSURE = "push 先を特定できません。送信元:送信先 の形式で作業ブランチを明示してください。"


def short_flag(args, flag):
    return any(re.fullmatch("-[a-zA-Z0-9]*" + flag + "[a-zA-Z0-9]*", a) for a in args)


def long_flag(args, *names):
    """Treat abbreviated forms of destructive options conservatively."""
    for arg in args:
        option = arg.partition("=")[0]
        if option.startswith("--") and option != "--" and any(n.startswith(option) for n in names):
            return True
    return False


def branch(root, git):
    return git(root, "symbolic-ref", "--quiet", "HEAD", missing_ok=True).rstrip(b"\n")


def push_source(spec, root, git):
    """Resolve the ref used as destination when the refspec has no colon."""
    if spec in ("HEAD", "@"):
        return branch(root, git)
    ref = git(root, "rev-parse", "--verify", "--quiet", "--symbolic-full-name",
              "--end-of-options", spec, missing_ok=True).rstrip(b"\n")
    if ref:
        return ref
    # An unborn branch has a name but no object for rev-parse to resolve.
    head = branch(root, git)
    if head in (spec.encode(), b"refs/heads/" + spec.encode()):
        return head


def push(args, root, git):
    if (short_flag(args, "f") or any(a.startswith("+") for a in args)
            or long_flag(args, "--force", "--force-with-lease", "--force-if-includes", "--mirror")):
        return FORCE
    if short_flag(args, "d") or long_flag(args, "--all", "--branches", "--prune", "--delete", "--repo"):
        return UNSURE

    positional = []
    flags = True
    tags = False
    it = iter(args)
    for arg in it:
        if flags and arg == "--":
            flags = False
        elif flags and arg == "--tags":
            tags = True
        elif flags and arg.startswith("--no-") and "--no-tags".startswith(arg):
            tags = False
        elif flags and "=" not in arg and (re.fullmatch(r"-[^-o]*o", arg) or long_flag(
                [arg], "--push-option", "--receive-pack", "--exec", "--recurse-submodules")):
            next(it, None)  # An option value such as -o --tags is not a flag.
        elif not flags or not arg.startswith("-"):
            positional.append(arg)

    # The first positional argument is the remote. Check *every* destination.
    specs = positional[1:]
    if not specs:
        # A configured refspec or upstream can redirect a seemingly plain push.
        if git(root, "config", "--get-regexp", r"^remote\..*\.(push|mirror)$", missing_ok=True):
            return UNSURE
        if tags:
            # --tags supplies its own refs. --follow-tags still needs a branch.
            return
        mode = git(root, "config", "--get", "push.default", missing_ok=True).strip()
        if mode not in (b"", b"simple", b"current", b"nothing"):
            return UNSURE
        specs = ["HEAD"]
    elif any(":" not in spec for spec in specs):
        # Even an explicit source can be redirected by this remote's push rules.
        # Require an explicit destination instead of guessing which mapping wins.
        remote = positional[0]
        if (any(c in remote for c in "$*?[]")
                or git(root, "config", "--get-all", f"remote.{remote}.push", missing_ok=True)):
            return UNSURE
    for spec in specs:
        if spec.startswith(":") or spec.endswith(":") or any(c in spec for c in "*$?[]"):
            return UNSURE
        destination = spec.rsplit(":", 1)[-1]
        if destination in ("main", "refs/heads/main", "heads/main"):
            return MAIN
        if ":" not in spec:
            ref = push_source(spec, root, git)
            if not ref:
                return UNSURE
            if ref == b"refs/heads/main":
                return MAIN
        elif destination in ("HEAD", "@"):
            return UNSURE  # A remote symbolic target need not match local HEAD.


def checkout_restores(args, directory, git):
    if ("--" in args or short_flag(args, "p")
            or long_flag(args, "--patch", "--pathspec-from-file")):
        return True
    if any(a.startswith(("-b", "--orphan")) for a in args):
        return False  # Branch creation takes a name and an optional start point.
    targets = [a for a in args if not a.startswith("-")]
    if not targets:
        return False
    if len(targets) > 1 or targets[0] == "." or any(c in targets[0] for c in "$*?[]"):
        return True
    # A single revision wins over a file with the same name. Otherwise check
    # the index, including paths that no longer exist in the working tree.
    name = targets[0]
    if git(directory, "rev-parse", "--verify", "--quiet", "--end-of-options",
           name + "^{commit}", missing_ok=True):
        return False
    return bool(git(directory, "ls-files", "--cached", "-z", "--", name))


def clean_dry_run(args):
    """An exclude pattern can itself look like an option, including -n."""
    dry_run = False
    it = iter(args)
    for arg in it:
        if arg == "--":
            break
        if arg.startswith("--"):
            name, attached, _ = arg.partition("=")
            if "--exclude".startswith(name):
                if not attached:
                    next(it, None)
            elif "--no-dry-run".startswith(name):
                dry_run = False
            elif name == "--dry-run":
                dry_run = True
        elif arg.startswith("-"):
            flags, exclude, pattern = arg[1:].partition("e")
            if "n" in flags:
                dry_run = True
            if exclude and not pattern:
                next(it, None)
    return dry_run


def restore_staged_only(args):
    """Only an index-only restore leaves the working tree untouched."""
    staged = worktree = False
    it = iter(args)
    for arg in it:
        if arg == "--":
            break
        if arg.startswith("--"):
            name, attached, _ = arg.partition("=")
            if "--no-staged".startswith(name):
                staged = False
            elif "--no-worktree".startswith(name):
                worktree = False
            elif "--staged".startswith(name) and name.startswith("--st"):
                staged = True
            elif "--worktree".startswith(name):
                worktree = True
            elif not attached and long_flag([name], "--source", "--conflict", "--unified",
                                            "--inter-hunk-context", "--pathspec-from-file"):
                next(it, None)
        elif arg.startswith("-"):
            for i, flag in enumerate(arg[1:], start=1):
                if flag in "sU":  # Attached or separate source/context argument.
                    if i == len(arg) - 1:
                        next(it, None)
                    break
                if flag == "S":
                    staged = True
                if flag == "W":
                    worktree = True
    return staged and not worktree


def check(command, args, root, git):
    flags = args[:args.index("--")] if "--" in args else args
    if command == "commit":
        if branch(root, git) == b"refs/heads/main":
            return MAIN
    elif command == "push":
        return push(args, root, git)
    elif command == "reset" and long_flag(flags, "--hard", "--merge"):
        return DISCARD
    elif command == "branch" and (short_flag(flags, "D") or short_flag(flags, "f")
                                  or long_flag(flags, "--force")):
        return DISCARD
    elif command == "clean" and not clean_dry_run(args):
        return DISCARD
    elif command == "restore" and not restore_staged_only(args):
        return DISCARD
    elif command in ("checkout", "switch"):
        if (long_flag(flags, "--discard-changes", "--force") or short_flag(flags, "f")
                or (command == "switch" and ("-C" in flags or long_flag(flags, "--force-create")))
                or (command == "checkout" and any(a.startswith("-B") for a in flags))
                or (command == "checkout" and checkout_restores(args, root, git))):
            return DISCARD
