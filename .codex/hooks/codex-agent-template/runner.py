"""Shared entry point for the optional Codex PreToolUse checks (Python 3.9+)."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys


UNCERTAIN = "Git の対象を確認できません。対象リポジトリで操作を分けて実行してください。"
TARGET_ENV = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_NAMESPACE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_PARAMETERS",
    "GIT_REFERENCE_BACKEND", "GIT_REPLACE_REF_BASE", "GIT_NO_REPLACE_OBJECTS",
    "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS",
}
CONFIG_ENV = {"GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_GLOBAL"}
# Only unquoted digits adjacent to < or > at a word boundary name a descriptor.
REDIRECT = re.compile(r"[0-9]*(?:<<<|<<-?|<>|<&|>>|>&|>\||[<>])|&>>?")


def read_git(directory, *args, missing_ok=False, data=b""):
    """Only the checks' own read-only queries reach Git. Never run the proposed command."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_") or key in CONFIG_ENV}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "--no-pager", "-c", "core.fsmonitor=false", *args],
        cwd=directory, env=env, input=data,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3,
    )
    if result.returncode == 1 and missing_ok:
        return b""
    if result.returncode:
        raise ValueError("Git inspection failed")
    return result.stdout


def shell_word(source, pos, *, target=False):
    """Read one raw word. Leave quotes and escapes for shlex."""
    buf = []
    quote = ""
    while pos < len(source):
        char = source[pos]
        if char == "\\" and quote != "'":
            pair = source[pos:pos + 2]
            if len(pair) < 2:
                raise ValueError("Incomplete shell escape")
            if pair != "\\\n":
                buf.append(pair)
            pos += 2
            continue
        if target and quote != "'" and source.startswith(("$(", "`"), pos):
            raise ValueError("Cannot inspect command substitution in a redirect")
        if quote:
            if char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char in " \t\r\n;&|()<>":
            break
        buf.append(char)
        pos += 1
    if not buf or quote:
        raise ValueError("Missing or incomplete shell word")
    return "".join(buf), pos


def shell_segments(source):
    """Remove redirects and their operands before splitting shell command lists."""
    words = []
    pos = 0
    target = False
    while pos < len(source):
        char = source[pos]
        if char in " \t\r":
            pos += 1
            continue
        if source.startswith("\\\n", pos):
            pos += 2
            continue
        if char == "#":
            pos = source.find("\n", pos)
            if pos < 0:
                break
            continue
        if target:
            _, pos = shell_word(source, pos, target=True)
            target = False
            continue
        redirect = REDIRECT.match(source, pos)
        if redirect:
            pos = redirect.end()
            target = True
        elif char in ";&|()\n":
            if words:
                yield " ".join(words)
                words.clear()
            pos += 2 if source.startswith(("&&", "||", "|&"), pos) else 1
        else:
            word, pos = shell_word(source, pos)
            words.append(word)
    if target:
        raise ValueError("Missing redirection target")
    if words:
        yield " ".join(words)


def commands(source, depth=0):
    if depth > 4:
        raise ValueError("Too many shell wrappers")
    for segment in shell_segments(source):
        words = shlex.split(segment, comments=False)
        if words:
            yield from unwrap(words, depth)


def changes_target(key):
    return key.startswith("GIT_") or key in {"HOME", "XDG_CONFIG_HOME", "PATH"}


def wrapper_options(name, words, i):
    """Consume common wrapper options and their operands before locating Git."""
    changed = name == "sudo"
    while i < len(words) and words[i].startswith("-"):
        arg = words[i]
        i += 1
        if arg == "--":
            break
        if name == "env" and arg in ("-", "-i", "--ignore-environment"):
            changed = True
        elif name == "env" and arg in ("-v", "--debug"):
            continue
        elif name == "env" and arg in ("-u", "--unset"):
            changed |= changes_target(words[i])
            i += 1
        elif name == "env" and arg.startswith(("-u", "--unset=")):
            changed |= changes_target(arg[2:] if arg.startswith("-u") else arg.partition("=")[2])
        elif name == "command" and arg in ("-v", "-V"):
            return len(words), changed  # A command lookup never invokes the program.
        elif name == "command" and arg == "-p":
            continue
        elif name == "exec" and arg == "-a":
            i += 1
        elif name == "exec" and arg in ("-c", "-l"):
            changed |= arg == "-c"
        elif name == "sudo" and arg in ("-u", "-g", "--user", "--group"):
            i += 1
        elif name == "sudo" and arg in ("-n", "-E", "-H"):
            continue
        else:
            raise ValueError("Cannot determine wrapped command")
    return i, changed


def unwrap(words, depth):
    override = False
    i = 0
    while i < len(words):
        word = words[i]
        i += 1
        if re.match(r"^[a-zA-Z_]\w*=", word):
            override |= changes_target(word.partition("=")[0])
            continue
        name = os.path.basename(word)
        if name in {"env", "command", "exec", "sudo"}:
            i, changed = wrapper_options(name, words, i)
            override |= changed
            continue
        if name in {"then", "do", "if", "else", "!"}:
            continue
        if name in {"bash", "sh", "zsh", "dash", "ksh"}:
            for j in range(i, len(words) - 1):
                if re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", words[j]):
                    for args, changed in commands(words[j + 1], depth + 1):
                        yield args, changed or override
                    return
        yield [name, *words[i:]], override
        return


def git_args(words, cwd, override):
    i = 1
    while i < len(words) and words[i].startswith("-"):
        flag = words[i]
        i += 1
        if flag.startswith("-C"):
            path = flag[2:] or words[i]
            if flag == "-C":
                i += 1
            cwd = cwd / path
        elif flag in ("--git-dir", "--work-tree", "--namespace", "-c", "--config-env"):
            override = True
            i += 1
        elif flag not in ("--no-pager", "--no-optional-locks", "-P", "-p", "--paginate"):
            override = True
    return words[i:], cwd, override


def inspect_event(event, guard):
    if event.get("hook_event_name") != "PreToolUse" or event.get("tool_name") != "Bash":
        return
    source = event["tool_input"]["command"]
    if "git" not in source:
        return
    cwd = Path(event["cwd"])
    for index, (words, override) in enumerate(commands(source)):
        if words[0] != "git":
            continue
        args, directory, override = git_args(words, cwd, override)
        if not args or args[0] not in guard.COMMANDS:
            continue
        if args[0] in ("commit", "push", "checkout") and (
                index or override or TARGET_ENV.intersection(os.environ)
                or os.environ.get("GIT_CONFIG_COUNT", "") not in ("", "0")):
            # Never inspect a different index, repository or push configuration.
            return UNCERTAIN
        root = Path(os.fsdecode(read_git(directory, "rev-parse", "--show-toplevel").rstrip(b"\n")))
        if (root / ".codex/hooks/codex-agent-template").resolve() != Path(__file__).resolve().parent:
            return UNCERTAIN
        # Checkout pathspecs are relative to the effective working directory.
        base = directory if args[0] == "checkout" else root
        reason = guard.check(args[0], args[1:], base, read_git)
        if reason:
            return reason


if __name__ == "__main__":
    # -I -S keeps user/project import paths out. Load only the installed sibling.
    sys.path.append(str(Path(__file__).resolve().parent))
    try:
        if sys.argv[1:] == ["git"]:
            import git_guard as guard
        elif sys.argv[1:] == ["secret"]:
            import secret_guard as guard
        else:
            raise ValueError("Unknown check")
        reason = inspect_event(json.load(sys.stdin.buffer), guard)
    except (ImportError, OSError, ValueError, TypeError, KeyError, IndexError,
            AttributeError, RecursionError, subprocess.TimeoutExpired):
        reason = UNCERTAIN
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}))
