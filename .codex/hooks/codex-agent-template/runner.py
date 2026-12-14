"""Shared entry point for the optional Codex PreToolUse checks (Python 3.9+)."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
from typing import NamedTuple, Optional


UNCERTAIN = "Git の対象を確認できません。対象リポジトリで操作を分けて実行してください。"
EXPANSION = "展開後の Git 操作やオプションを確認できません。操作と対象を明示してください。"
TARGET_ENV = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_NAMESPACE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_PARAMETERS",
    "GIT_REFERENCE_BACKEND", "GIT_REPLACE_REF_BASE", "GIT_NO_REPLACE_OBJECTS",
    "GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS", "GIT_ICASE_PATHSPECS",
}
CONFIG_ENV = {"GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_GLOBAL"}
COLOR_MODES = {"auto", "always", "never", "true", "false", "yes", "no", "on", "off", "1", "0"}
# Only plain HTTPS hosts and optional paths. No userinfo, wildcards or URL parameters.
HTTPS_SCOPE = re.compile(
    r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
    r"(?:/[a-z0-9_-][a-z0-9._-]*)*/?"
)
CODEX_HELPER = re.compile(
    r"!(?:env|exec) (?P<path>(?:/(?!\.{1,2}/)[A-Za-z0-9_.-]+)*/codex) git-credential(?:-helper)?"
)
PUSH_TRANSPORT_SETTINGS = {"helper-reset", "helper", "usehttppath", "proactiveauth", "followredirects"}
# Only unquoted digits adjacent to < or > at a word boundary name a descriptor.
REDIRECT = re.compile(r"[0-9]*(?:<<<|<<-?|<>|<&|>>|>&|>\||[<>])|&>>?")
SHELLS = {"bash", "sh", "zsh", "dash", "ash", "ksh", "ksh93", "mksh"}
TIMEOUTS = {"timeout", "gtimeout"}
BUFFERS = {"stdbuf", "gstdbuf"}
WRAPPERS = {"env", "command", "exec", "sudo", "builtin", "time", "nice", "nohup", "setsid",
            "busybox", "toybox"} | TIMEOUTS | BUFFERS
COMMAND_PREFIXES = {"if", "elif", "then", "else", "while", "until", "do", "!", "coproc"}
CONTROL_END = {"if": "fi", "while": "done", "until": "done",
               "for": "done", "select": "done", "case": "esac"}
GROUP_START = {")": "(", "}": "{"}
STANDARD_FDS = {"/dev/stdin": "0", "/dev/stdout": "1", "/dev/stderr": "2"}
UNKNOWN_OUTPUT = object()
UNKNOWN_ARGS = object()
POSITIONAL = re.compile(r"\$(?:([0-9@*])|\{([0-9]+|[@*])\})")
MAX_JOINED_CHARS = 1024 * 1024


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


class SubstitutedWord(str):
    """Preserve embedded commands that shlex would otherwise treat as text."""

    def __new__(cls, raw, scripts):
        word = super().__new__(cls, raw)
        word.scripts = scripts
        return word


def substitution_end(source, start):
    # Reuse the lexer so a ')' in a quote, comment or document is not a
    # terminator. The nested scan returns just after the matching ')'.
    lexer = shell_segments(source, start=start)
    try:
        while True:
            next(lexer)
    except StopIteration as end:
        if end.value is None:
            raise ValueError("Unclosed command substitution") from None
        return end.value


def shell_word(source, pos, *, target=None):
    """Read one word, preserving quotes for shlex."""
    buf = []
    scripts = []
    quote = ""
    heredoc = target in ("<<", "<<-")
    while pos < len(source):
        char = source[pos]
        if heredoc and not quote and source.startswith("$'", pos):
            # shlex leaves the dollar sign intact. Literal ANSI-C strings
            # have the same delimiter as single quotes without the dollar.
            end = source.find("'", pos + 2)
            if end < 0 or "\\" in source[pos + 2:end]:
                raise ValueError("Cannot decode ANSI-C delimiter escapes")
            buf.append(source[pos + 1:end + 1])
            pos = end + 1
            continue
        if heredoc and not quote and source.startswith('$"', pos):
            raise ValueError("Cannot determine a translated delimiter")
        if char == "\\" and quote != "'":
            pair = source[pos:pos + 2]
            if len(pair) < 2:
                raise ValueError("Incomplete shell escape")
            if heredoc and quote == '"' and pair[1] in "$`":
                raise ValueError("Ambiguous escape in quoted delimiter")
            if pair != "\\\n":
                buf.append(pair)
            pos += 2
            continue
        if target and quote != "'" and source.startswith(("$(", "`"), pos):
            raise ValueError("Cannot inspect command substitution in a redirect")
        # Unquoted $(...) already has a group in the outer token stream.
        if quote == '"' and source.startswith("$(", pos):
            end = substitution_end(source, pos + 2)
            scripts.append(source[pos + 2:end - 1])
            buf.append(source[pos:end])
            pos = end
            continue
        if quote != "'" and char == "`":
            end = source.find("`", pos + 1)
            if end < 0 or "\\" in source[pos + 1:end]:
                raise ValueError("Cannot determine backtick substitution")
            scripts.append(source[pos + 1:end])
            buf.append(source[pos:end + 1])
            pos = end + 1
            continue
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
    raw = "".join(buf)
    return (SubstitutedWord(raw, scripts) if scripts else raw), pos


def read_heredoc(source, pos, raw, strip_tabs):
    """Consume literal lines through the exact, quote-removed delimiter."""
    delimiter, = shlex.split(raw, comments=False)
    quoted = raw != delimiter
    lines = []
    while pos < len(source):
        end = source.find("\n", pos)
        if end < 0:
            end = len(source)
        line = source[pos:end]
        pos = end + 1
        if strip_tabs:
            line = line.lstrip("\t")
        if line == delimiter:
            body = "\n".join(lines)
            # Expansion happens before the receiving shell parses the text.
            # A variable can even change where an inner document terminates.
            if not quoted and re.search(r"\$[\w{\[@*#?$!-]|\\[\\$]", body):
                body = Unresolved(body)
            return body, pos
        # In expanding documents a substitution can run commands, and a
        # continued line can change which line terminates the document.
        if not quoted and ("$(" in line or "`" in line or line.endswith("\\")):
            raise ValueError("Cannot inspect expanding here-document")
        lines.append(line)
    raise ValueError("Missing here-document delimiter")


def group_prefix(words):
    """A group may follow control words, time, or a Bash function header."""
    if len(words) >= 2 and words[-2] == "coproc":
        # Only a compound command can have a coprocess name before it.
        words = words[:-1]
    for args, _, _ in unwrap(words):
        return len(args) == 2 and args[0] == "function"
    return True


class Redirect(NamedTuple):
    fd: str
    operator: str
    value: str
    before_word: int


class Unresolved(str):
    """An expansion with unknown value, distinguishable from a literal dollar sign."""


class QuotedExpansion(Unresolved):
    """Unknown contents, but the shell passes exactly one argument."""


def unresolved_word(raw, word):
    # A constant prefix and a double-quoted value form one word, e.g. -m"$msg".
    # "$@" and array expansions can still supply multiple arguments.
    if (re.fullmatch(r'''[^"'$`\\]*"(?:[^"\\]|\\.)*"''', raw, re.S)
            and not re.search(r"\$@|\$\{[^}]*@", raw)):
        return QuotedExpansion(word)
    return Unresolved(word)


class Function(NamedTuple):
    name: str
    body: list
    aliases: Optional[dict] = None

    def fixed_commands(self, depth, cwd):
        """Retain checks for literal operations in callbacks without invoking them.

        Only report concrete Git commands. A placeholder such as "$@" is not
        a preceding command and must not change the caller's Git target.
        """
        alias_git = any(isinstance(value, str) and "git" in value
                        for value in (self.aliases or {}).values())
        if not alias_git and not any(
                isinstance(part, Function) or "git" in part.command
                or any("git" in redirect.value for redirect in part.redirects)
                for part in self.body):
            return
        commands = segment_commands(self.body, depth + 1, {"0": Stream()}, False, Shell(),
                                    DocumentFiles(cwd), parsed_aliases=self.aliases)
        for args, override in commands:
            if args[0] == "git" and len(args) > 1 and not isinstance(args[1], Unresolved):
                yield args, override


class Segment(NamedTuple):
    words: tuple
    operator: str
    redirects: tuple = ()
    continuation: bool = False

    @property
    def command(self):
        return " ".join(self.words)

    @property
    def detached(self):
        return self.operator in ("|", "|&", "&") or self.words[:1] == ("coproc",)

    @property
    def tests_status(self):
        return ((self.words and self.words[0] in ("!", "if", "elif", "while", "until"))
                or self.operator in ("&&", "||", "|", "|&", "&"))

    def expand_alias(self, aliases):
        """A final blank in the replacement also enables the following word."""
        budget = 64
        result = []
        command = True
        after_time = False
        first = None
        redirects = {r.before_word for r in self.redirects}

        def expand(words, active):
            nonlocal budget, command, after_time, first
            continued = True
            for index, word in enumerate(words):
                # A redirect operand consumes a pending trailing blank,
                # but does not consume the command position itself.
                if not active and index in redirects:
                    continued = False
                # The command position survives assignments and reserved
                # words, even if an alias introduced those words itself.
                if command and (word in COMMAND_PREFIXES or word == "time"
                                or (after_time and word == "-p")
                                or re.match(r"^[a-zA-Z_]\w*=", word)):
                    result.append(word)
                    after_time = word == "time"
                    continue
                if not (command or continued) or word not in aliases or word in active:
                    result.append(word)
                    command = continued = False
                    continue
                value = aliases[word]
                first = first or word
                budget -= 1
                if budget < 0 or not isinstance(value, str) or isinstance(value, Unresolved):
                    raise ValueError("Cannot determine alias")
                replacement, = shell_segments(value)
                if replacement.operator or replacement.redirects or not replacement.words:
                    raise ValueError("Cannot determine compound alias")
                expand(replacement.words, active | {word})
                # A nested alias's trailing blank applies within its caller.
                continued = value.endswith((" ", "\t"))

        expand(self.words, set())
        return self._replace(words=tuple(result)), first

    def argv(self, positional, captured):
        """Forward whole positional words without parsing argument data as code."""
        command = self.command
        if "$" not in command and "`" not in command:
            return shlex.split(command, comments=False)
        expanded = []
        for index, raw in enumerate(self.words):
            if isinstance(raw, SubstitutedWord):
                expanded.append(captured.get(index, unresolved_word(raw, raw)))
                continue
            word, = shlex.split(raw, comments=False)
            if ("$" not in word or re.fullmatch(r"[^\"'$`\\]*'[^']*'", raw)
                    or (word.count("$") == 1 and raw.startswith(("\\$", '"\\$')))):
                expanded.append(word)
                continue
            match = POSITIONAL.fullmatch(word)
            quoted = raw == f'"{word}"'
            if (not match or not (quoted or raw == word)
                    or positional is None or positional is UNKNOWN_ARGS):
                expanded.append(unresolved_word(raw, word))
                continue
            key = match[1] or match[2]
            if key in ("@", "*"):
                values = positional[1:]
            else:
                index = int(key)
                values = positional[index:index + 1] or ([""] if quoted else [])
            # Do not guess field splitting, globbing or a nonstandard IFS.
            if ((key == "*" and quoted and len(values) > 1)
                    or (not quoted and any(isinstance(v, Unresolved) or re.search(r"[\s*?\[]", v)
                                           for v in values))):
                expanded.append(Unresolved(word))
            else:
                expanded.extend(v for v in values if quoted or v)
        return expanded


def shell_segments(source, *, start=0):
    """Keep redirection paths separate from the arguments passed to Git."""
    words = []
    redirects = []
    pending = []
    pos = start
    level = 0
    target = None
    keep_boundary = False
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
            raw, pos = shell_word(source, pos, target=target)
            if target not in ("<<", "<<-"):
                quoted_literal = raw.startswith("'") and raw.count("'") == 2 and raw.endswith("'")
                raw, = shlex.split(raw, comments=False)
                if target == "<<<" and "$" in raw and not quoted_literal:
                    raw = Unresolved(raw)
            fd = descriptor or ("0" if target.startswith("<") else "1")
            redirects.append(Redirect(fd, target, raw, len(words)))
            target = None
            continue
        brace = (char in "{}" and source[pos + 1:pos + 2] in " \t\r\n;&|()<>"
                 and group_prefix(words))
        redirect = REDIRECT.match(source, pos)
        if redirect:
            pos = redirect.end()
            target = redirect.group().lstrip("0123456789")
            descriptor = redirect.group()[:-len(target)]
            if descriptor:
                descriptor = descriptor.lstrip("0") or "0"
        elif char in ";&|()\n" or brace:
            op = source[pos:pos + 2] if source.startswith(("&&", "||", "|&"), pos) else char
            pos += len(op)
            if start and op in ("(", ")"):
                if op == ")" and not level:
                    if pending or any(r.operator in ("<<", "<<-") for r in redirects):
                        raise ValueError("Missing nested document")
                    return pos
                level += 1 if op == "(" else -1
            # Keep a group's trailing pipe, and the newline after a final
            # semicolon: that newline starts a fresh alias expansion scope.
            if words or redirects or op in ("(", ")", "{", "}") or keep_boundary:
                segment = Segment(tuple(words), op, tuple(redirects))
                if pending or any(r.operator in ("<<", "<<-") for r in redirects):
                    pending.append(segment)
                else:
                    yield segment
                words, redirects = [], []
            keep_boundary = op in (")", "}", ";")
            # Even after a semicolon, bodies start only at the next newline,
            # in the order in which their redirections appeared.
            if op == "\n":
                for segment in pending:
                    resolved = []
                    for redirect in segment.redirects:
                        if redirect.operator in ("<<", "<<-"):
                            body, pos = read_heredoc(source, pos, redirect.value, redirect.operator == "<<-")
                            redirect = redirect._replace(value=body)
                        resolved.append(redirect)
                    yield segment._replace(redirects=tuple(resolved))
                pending.clear()
        else:
            word, pos = shell_word(source, pos)
            words.append(word)
    if target or pending or any(r.operator in ("<<", "<<-") for r in redirects):
        raise ValueError("Missing redirection target")
    if words or redirects:
        yield Segment(tuple(words), "", tuple(redirects))


def grouped_segments(source):
    """Move compound-command redirects to the beginning of their scope."""
    segments, starts, controls = [], [], []
    for part in shell_segments(source):
        for word in part.words:
            if word in CONTROL_END:
                controls.append((CONTROL_END[word], len(segments)))
            elif word not in COMMAND_PREFIXES and word != "time":
                break
        if part.command in ("fi", "done", "esac"):
            if controls and controls[-1][0] == part.command:
                _, first = controls.pop()
                # Use the same scope as a brace group. A trailing pipe
                # consumes the output of the entire compound command.
                if part.redirects or part.operator in ("|", "|&") or (
                        first and segments[first - 1].operator in ("|", "|&")):
                    segments.insert(first, Segment((), "{", part.redirects))
                    segments.append(Segment((), "}"))
                    part = Segment((), part.operator)
            elif part.redirects:
                raise ValueError("Cannot place compound command redirection")
        if controls and part.operator == "\n":
            # Keep the alias snapshot, without separating conditional writes
            # from the rest of the enclosing pipeline.
            part = part._replace(continuation=True)
        segments.append(part)
    # Keep the body for invocation, when arguments and standard input are known.
    grouped = []
    for i, part in enumerate(segments):
        if part.operator in ("(", "{"):
            starts.append(len(grouped))
        elif starts and GROUP_START.get(part.operator) == grouped[starts[-1]].operator:
            start = starts.pop()
            opening = grouped[start]
            if i + 1 < len(segments):
                suffix = segments[i + 1]
                if suffix.redirects and not suffix.command:
                    opening = opening._replace(redirects=opening.redirects + suffix.redirects)
                    grouped[start] = opening
                    segments[i + 1] = suffix._replace(redirects=())
                if suffix.operator == "|&" and not suffix.command:
                    # Bash duplicates stdout onto stderr after explicit redirects.
                    opening = opening._replace(redirects=opening.redirects + (Redirect("2", ">&", "1", 0),))
                    grouped[start] = opening
            if part.words or len(grouped) > start + 1:
                header = function_header(grouped, start)
                if header:
                    first, name = header
                    body = grouped[start + 1:] + [part._replace(operator="\n")]
                    if opening.redirects or opening.operator == "(":
                        body = [opening._replace(words=())] + grouped[start + 1:] + [part]
                    grouped[first:] = [Function(name, body)]
                    continue
        grouped.append(part)
    return grouped


def xargs_scripts(words, inputs):
    """Recognize a line used verbatim as the shell's -c argument."""
    # Keep data-only uses (including xargs' default echo) as data. Look
    # past flags and wrappers so an unfamiliar option cannot hide a shell.
    launchers = SHELLS | {"git", "env", "sudo"}
    if not any(os.path.basename(word) in launchers or "$" in word for word in words):
        return None
    marker = None
    if words[:1] == ["-I"]:
        marker, words = words[1], words[2:]
    elif words and words[0].startswith("-I"):
        marker, words = words[0][2:], words[1:]
    elif words and words[0].startswith("--replace="):
        marker, words = words[0].partition("=")[2], words[1:]
    elif words[:1] == ["--replace"]:
        marker, words = "{}", words[1:]
    if words[:1] == ["--"]:
        words = words[1:]
    if not words or os.path.basename(words[0]) in ("echo", "printf"):
        return None
    if (not marker or marker in "-c" or os.path.basename(words[0]) not in SHELLS
            or words[1:] != ["-c", marker]):
        raise ValueError("Cannot determine command built by xargs")
    # xargs removes quotes and escapes before substitution. Never parse
    # those lines as if the shell would see their original spelling.
    if UNKNOWN_OUTPUT in inputs or any(re.search(r"""['"\\]""", body) for body in inputs):
        raise ValueError("Cannot determine xargs quoting")
    return [line for body in inputs for line in body.split("\n") if line.strip()]


def xargs_output(args, inputs):
    # A plain line passed to echo survives word splitting unchanged. Other
    # forms can remove quotes or join lines. Defer refusal until execution.
    if (args[1:] in ([], ["-L1", "echo"], ["-L", "1", "echo"]) and len(inputs) == 1
            and inputs[0] is not UNKNOWN_OUTPUT
            and re.fullmatch(r"[\w./]+(?: [\w./-]+)*", inputs[0], re.ASCII)):
        return inputs
    return [UNKNOWN_OUTPUT]


def descriptor_path(path):
    path = os.path.normpath(path)
    if path in STANDARD_FDS:
        return STANDARD_FDS[path]
    match = re.fullmatch(r"/(?:dev|proc/self)/fd/(\d+)", path)
    return match.group(1) if match else None


def filter_output(args, inputs):
    """Absence of a tracked input does not imply absence of output."""
    if args[0] in (":", "true", "false", "break", "continue", "return", "exit",
                   "read", "readarray", "mapfile", "fi", "done", "esac"):
        return []
    if args[0] == "xargs" and inputs:
        return xargs_output(args, inputs)
    if args[0] in ("tee", "cat"):
        return inputs
    if args[0] in ("echo", "printf"):
        return printed_output(args)
    # A writer can introduce a function, quote or comment before the next
    # document. Carry uncertainty through pipes and files until execution.
    return [UNKNOWN_OUTPUT]


def printed_output(args):
    """Preserve complete literal lines. Never interpret arbitrary format strings."""
    words = args[1:]
    if any(isinstance(word, Unresolved) or "`" in word for word in words):
        return [UNKNOWN_OUTPUT]
    if args[0] == "echo":
        if (words and words[0].startswith("-")) or any("\\" in word for word in words):
            return [UNKNOWN_OUTPUT]
        return [" ".join(words)]
    if words and words[0].startswith("-v"):
        return []
    if words[:1] == ["--"]:
        words = words[1:]
    if not words:
        return []
    fmt, *values = words
    if fmt in ("%s\\n", "%s\n"):
        return ["\n".join(values)]
    if "%" in fmt or re.search(r"\\(?!n)", fmt):
        return [UNKNOWN_OUTPUT]
    output = fmt.replace("\\n", "\n")
    # concatenate() adds a newline between writes. A partial line could
    # instead merge with the next command or comment it out.
    return [output[:-1]] if output.endswith("\n") else [UNKNOWN_OUTPUT]


class ShellOptions(NamedTuple):
    imports: bool = False
    expand_aliases: bool = False


def execution_target(program, args, positional, bash_env):
    """Locate the script, startup file, arguments and child shell options."""
    if args[0] == "eval":
        parts = args[2:] if args[1:2] == ["--"] else args[1:]
        script = " ".join(parts)
        # Joining eval's arguments must not turn an expansion into literal code.
        if any(isinstance(part, Unresolved) for part in parts):
            script = Unresolved(script)
        return script, None, None, positional, ShellOptions()
    if args[0] not in SHELLS and args[0] not in ("source", "."):
        return None, program if "/" in program else None, None, None, ShellOptions()

    inline = stdin = interactive = norc = privileged = posix = False
    aliases = None
    startup = None
    options = iter(args[1:])
    for word in options:
        if word in ("--", "-"):
            word = next(options, None)
            break
        if not word.startswith(("-", "+")):
            break
        if word.startswith("--"):
            if word in ("--rcfile", "--init-file"):
                startup = next(options, None)
            elif word == "--norc":
                norc = True
            elif word == "--posix":
                posix = True
            continue
        # Each o/O in a short option cluster consumes its own argument,
        # including when it appears together with the -c flag.
        for flag in word[1:]:
            if flag in "oO":
                option = next(options, None)
                if option == "posix" and flag == "o":
                    posix = word[0] == "-"
                elif option == "expand_aliases" and flag == "O":
                    aliases = word[0] == "-"
            elif flag == "p":
                privileged = word[0] == "-"
            elif flag == "c":
                inline = True
            elif flag == "i":
                interactive = word[0] == "-"
            elif flag == "s":
                stdin = word[0] == "-"
    else:
        word = None
    if args[0] != "bash" or (interactive and norc):
        startup = None
    elif not interactive:
        startup = None if posix or privileged else bash_env
    if aliases is None:
        aliases = interactive or posix or args[0] == "sh"
    mode = ShellOptions(args[0] in ("bash", "sh") and not privileged, aliases)
    if inline:
        # The first argument following -c's script is $0, not part of "$@".
        return word, None, startup, list(options) or [program], mode
    if args[0] in ("source", "."):
        extra = list(options)
        return None, word, startup, [Unresolved("$0"), *extra] if extra else positional, mode
    if stdin and word is not None:
        return None, None, startup, [program, word, *options], mode
    return None, word, startup, [word or program, *options], mode


def startup_commands(path, files, active):
    """Parse startup code in the same shell as the following script or -c."""
    if path is None:
        return []
    if path is UNKNOWN_OUTPUT:
        raise ValueError("Cannot determine Bash startup file")
    bodies = files.read([path], active)
    if len(bodies) > 1 or UNKNOWN_OUTPUT in bodies:
        raise ValueError("Cannot determine Bash startup commands")
    return grouped_segments(bodies[0]) + [Segment((), "\n")] if bodies else []


def function_header(segments, start):
    """Read a function header before a brace group or subshell, never from data."""
    first = start
    paired = False
    if not segments[start].words:
        i = start - 1
        while i >= 0 and segments[i] in (Segment((), "\n"), Segment((), "\n", continuation=True)):
            i -= 1
        if (i >= 1 and segments[i] == Segment((), ")")
                and isinstance(segments[i - 1], Segment) and segments[i - 1].operator == "("):
            first = i - 1
            paired = True
        elif i >= 0 and isinstance(segments[i], Segment) and segments[i].operator == "\n":
            first = i
    words = list(segments[first].words)
    while words and words[0] in COMMAND_PREFIXES:
        words.pop(0)
    if len(words) == 2 and words[0] == "function":
        return first, words[1]
    if paired and len(words) == 1:
        return first, words[0]


def concatenate(parts):
    """Combine successive writes, never alternative contents of one write.

    Each part is a collection of possible bodies. Only build a script when
    every contributing write is known. Unknown data can still be displayed.
    """
    chunks = [part for part in parts if part]
    if len(chunks) <= 1:
        return list(chunks[0]) if chunks else []
    if any(len(part) != 1 or UNKNOWN_OUTPUT in part for part in chunks):
        return [UNKNOWN_OUTPUT]
    bodies = [part[0] for part in chunks]
    # Document bodies omit the newline immediately before their delimiter.
    if sum(map(len, bodies)) > MAX_JOINED_CHARS:
        return [UNKNOWN_OUTPUT]
    return ["\n".join(bodies)]


class FileRef(NamedTuple):
    """Resolve the name when opened, the contents when read."""
    key: Optional[str]


class MultipleInputs(NamedTuple):
    """One descriptor redirected repeatedly in a single command."""
    sources: tuple


class Destination:
    """Copies of an open descriptor share the same write position."""

    def __init__(self, path, append=False):
        self.path = path
        self.append = append

    def write(self, files, bodies):
        files.write(self.path, bodies, self.append)
        self.append = True


class Stream(NamedTuple):
    """Input sources are literal bodies, unknown data or live file references."""
    inputs: tuple = ()
    destinations: tuple = ()

    def combine(self, other, *, sequential=False):
        destinations = tuple(dict.fromkeys(self.destinations + other.destinations))
        if not sequential or not self.inputs or not other.inputs:
            return Stream(tuple(dict.fromkeys(self.inputs + other.inputs)), destinations)
        # Keep repeated redirects ordered, even when the same body occurs twice.
        # Do not expand a product of alternatives from different branches.
        if len(self.inputs) != 1 or len(other.inputs) != 1 or isinstance(other.inputs[0], MultipleInputs):
            return Stream((UNKNOWN_OUTPUT,), destinations)
        first, = self.inputs
        sources = first.sources if isinstance(first, MultipleInputs) else self.inputs
        return Stream((MultipleInputs(sources + other.inputs),), destinations)

    def forward(self, files, bodies, operator):
        """Write to open destinations and return what reaches the next command."""
        for destination in self.destinations:
            if destination is not CAPTURE:
                destination.write(files, bodies)
        # zsh can tee an explicit redirect to a direct pipe as well.
        if CAPTURE in self.destinations or operator in ("|", "|&", "(", "{"):
            return bodies
        return []


# A copy of stdout still feeds the surrounding pipe. A copy of an
# unrelated descriptor (including stderr) does not, even without a file.
CAPTURE = object()
STDOUT = Stream(destinations=(CAPTURE,))


class DocumentFiles:
    """Track possible contents within one event, without opening any files."""

    def __init__(self, cwd):
        self.cwd = cwd
        self.changed_directory = False
        self.contents = {}
        self.variables = set()

    def expands_document(self, word):
        """Only an expansion can carry a captured document, not a quoted example."""
        return (bool(self.variables) and isinstance(word, Unresolved)
                and any(name in self.variables for name in re.findall(r"\$\{?(\w+)", word)))

    def assignments(self, words, *, captured=False):
        # Remember names, never values. The shell may split or transform input.
        declaration = words and words[0] in ("local", "declare", "typeset", "export", "readonly")
        for word in words:
            name, sep, value = word.partition("=")
            if not sep or not name.isidentifier():
                if declaration:
                    continue
                break
            substitution = "$(" in value or "`" in value
            if (captured or self.expands_document(word)
                    or (substitution and ("<<" in value or self.contents))):
                self.variables.add(name)

    def key(self, path):
        # Never expand user variables or follow links. An uncertain name
        # may refer to any document written in this event.
        if (self.changed_directory and not os.path.isabs(path)) or any(c in path for c in "$~*?[`"):
            return None
        return os.path.normpath(os.path.join(self.cwd, path))

    def write(self, path, bodies, append=False):
        if not bodies or path == os.devnull:
            return
        key = self.key(path)
        possible = self.contents.get(key, ())
        if append and possible:
            self.contents[key] = concatenate((possible, bodies)) if key is not None else [UNKNOWN_OUTPUT]
        else:
            # A later overwrite might be conditional.
            self.contents[key] = list(dict.fromkeys([*possible, *bodies]))

    def sources(self, path, descriptors):
        if path == os.devnull:
            return ()
        fd = descriptor_path(path) if descriptors else None
        if fd is not None:
            return descriptors.get(fd, Stream()).inputs
        return (FileRef(self.key(path)),)

    def resolve(self, sources):
        bodies = []
        for source in sources:
            if isinstance(source, MultipleInputs):
                parts = [self.resolve((item,)) for item in source.sources]
                # Bash uses the last input. zsh MULTIOS can read all of them.
                bodies.extend(parts[-1])
                bodies.extend(concatenate(parts))
            elif not isinstance(source, FileRef):
                bodies.append(source)
            elif source.key is None:
                for possible in self.contents.values():
                    bodies.extend(possible)
            else:
                bodies.extend(self.contents.get(source.key, ()))
                bodies.extend(self.contents.get(None, ()))
        return list(dict.fromkeys(bodies))

    def read(self, paths, descriptors=None):
        if not self.contents and not descriptors:
            return []
        return self.resolve(source for path in paths for source in self.sources(path, descriptors))

    def track_command(self, args, inputs, active):
        """Track data saved by a command before checking what it can execute."""
        # A read can supply a later command name even after stdin is gone.
        # Do not execute expansions or treat a variable used as data as code.
        if args[0] in ("read", "readarray", "mapfile") and any(
                self.resolve(stream.inputs) for stream in active.values()):
            names = {word for word in args[1:] if word.isidentifier()}
            self.variables.update(names or {"REPLY" if args[0] == "read" else "MAPFILE"})
        if args[0] == "printf" and len(args) > 2 and args[1].startswith("-v"):
            # Bash can assign formatted output without writing to stdout.
            name = args[1][2:] or args[2]
            self.variables.add(name.partition("[")[0])
        if args[0] in ("cat", "tee") and not inputs and active["0"].inputs:
            # An untracked input file is not an empty prefix.
            inputs = [UNKNOWN_OUTPUT]
        if args[0] in ("cd", "pushd", "popd"):
            self.changed_directory = True
        elif args[0] in ("cp", "gcp", "mv", "ln", "install"):
            self.copy(args[1:], active)
        elif args[0] in ("sed", "gsed", "perl", "ruby", "awk", "gawk"):
            self.edit(args[1:], active)
        elif args[0] == "cat":
            inputs = self.cat(args[1:], inputs, active)
        elif args[0] == "tee":
            for path in args[1:]:
                if not path.startswith("-"):
                    self.write(path, inputs, "-a" in args or "--append" in args)
        return inputs

    def script_inputs(self, args, filename, inputs, active, prefix):
        """Resolve possible scripts and the stdin left for them. None means data."""
        scripts = self.read([filename], active) if filename is not None else []
        if prefix and not scripts and not inputs:
            scripts = [""]
        if scripts:
            # A separate script file leaves stdin available to the script.
            if filename is not None and descriptor_path(filename) != "0":
                return scripts, active["0"]
            return scripts, Stream()
        if inputs and args[0] == "xargs":
            return xargs_scripts(args[1:], inputs), Stream()
        if inputs and args[0] in SHELLS:
            return inputs, Stream()
        return None, Stream()

    def cat(self, args, stdin, descriptors):
        # File operands and explicit '-' contribute in the order requested.
        if args[:1] == ["--"]:
            args = args[1:]
        elif any(arg.startswith("-") and arg != "-" for arg in args):
            return [UNKNOWN_OUTPUT]
        if not args:
            return stdin
        parts = []
        for path in args:
            if path == "-":
                parts.append(stdin)
            elif path != os.devnull:
                # Do not open unrelated files or assume their content is empty.
                parts.append(self.read([path], descriptors) or [UNKNOWN_OUTPUT])
        return concatenate(parts)

    def copy(self, args, descriptors):
        """Follow file operands without opening paths or assuming a directory exists."""
        sources = []
        directory = None
        options = iter(args)
        for word in options:
            if word == "--":
                sources.extend(options)
                break
            if word in ("-t", "--target-directory"):
                directory = next(options, None)
            elif word.startswith("--target-directory="):
                directory = word.partition("=")[2]
            elif word.startswith("-t"):
                directory = word[2:]
            elif not word.startswith("-") or word == "-":
                sources.append(word)
        if not sources:
            return
        target = directory if directory is not None else sources.pop()
        if target == os.devnull:
            return
        for source in sources:
            bodies = self.read([source], descriptors)
            if not bodies:
                continue
            # The final pair may be file operands even if an earlier word
            # looks like a source (e.g. the mode in install -m 600 a b).
            if directory is None and source == sources[-1]:
                self.write(target, bodies)
            self.write(os.path.join(target, os.path.basename(source)), bodies)

    def edit(self, args, descriptors):
        """An in-place filter can change quoting and even the command structure."""
        if not self.contents:
            return
        options = args[:args.index("--")] if "--" in args else args
        if not any(re.match(r"^-(?:[nErsuzp]*[iI]|-in-place(?:=|$))", word) for word in options):
            return
        # Invalidate only previously tracked files. Printing or copying them
        # is still fine; executing unknown text is handled by the reader.
        targets = {ref.key for path in args for ref in self.sources(path, descriptors)
                   if isinstance(ref, FileRef)}
        for key in self.contents:
            if key is None or None in targets or key in targets:
                self.contents[key] = [UNKNOWN_OUTPUT]


def apply_redirects(redirects, active, files, pipeline):
    """Read and write redirects share a single left-to-right descriptor order."""
    changed = {}
    for fd, op, value, _ in redirects:
        if op in ("<<", "<<-", "<<<"):
            stream = Stream((UNKNOWN_OUTPUT if isinstance(value, Unresolved) else value,))
        elif op in ("<", "<>"):
            stream = Stream(files.sources(value, active),
                            (Destination(value),) if op == "<>" else ())
        elif op == "<&" or (op == ">&" and re.fullmatch(r"\d+-?|-", value)):
            if value == "-":
                stream = Stream()
            elif re.fullmatch(r"\d+-?", value):
                source = value.rstrip("-").lstrip("0") or "0"
                stream = active.get(source, Stream())
                if value.endswith("-"):
                    changed[source] = active[source] = Stream()
            else:
                # A variable can select any open descriptor.
                stream = Stream()
                for candidate in active.values():
                    stream = stream.combine(candidate)
        else:
            target = descriptor_path(value)
            if target is not None:
                stream = active.get(target, Stream())
            else:
                stream = Stream((), (Destination(value, op in (">>", "&>>")),))
        # zsh MULTIOS may concatenate repeated inputs, including a pipe.
        # Keep each candidate until an explicit close resets this descriptor.
        prior = changed.get(fd, Stream(tuple(pipeline)) if fd == "0" and pipeline else None)
        if prior and not (op in ("<&", ">&") and value == "-"):
            stream = prior.combine(stream, sequential=True)
        changed[fd] = active[fd] = stream
        if op in ("&>", "&>>"):
            changed["2"] = active["2"] = stream
    return changed


def commands(source, depth=0, *, stdin=(), inherited=False, files=None):
    """Yield invocations and return documents or unknown output reaching stdout."""
    if files is None:
        files = DocumentFiles(".")
    descriptors = {"0": Stream(tuple(stdin))}
    return (yield from segment_commands(grouped_segments(source), depth, descriptors, inherited, Shell(), files))


class Output:
    """Each command contributes one ordered part, with possible alternatives."""

    def __init__(self):
        self.parts = []
        self.conditional = False

    def add(self, candidates):
        if candidates:
            self.parts.append(candidates)

    def result(self):
        if self.conditional and len(self.parts) > 1:
            # A branch can skip a write. Joining both arms could hide a
            # command behind a definition that never reached the pipe.
            return [UNKNOWN_OUTPUT]
        return concatenate(self.parts)


def changes_positional(args):
    """Invalidate forwarding after an argument change, but not set -euo pipefail."""
    if args[0] != "set":
        return args[0] == "shift"
    flags = iter(args[1:])
    for flag in flags:
        if flag == "--" or not flag.startswith(("-", "+")):
            return True
        if flag.endswith("o"):
            next(flags, None)
    return False


class Shell:
    """Execution state shared by functions, eval and sourced documents."""

    def __init__(self, bash_env=None):
        self.functions = {}
        self.exported_functions = set()
        self.aliases = {}
        self.expand_aliases = False
        self.traps = {}
        self.handling = False
        self.bash_env = bash_env
        self.exported = bash_env is not None
        self.allexport = False

    def adopt(self, child):
        self.functions = child.functions
        self.exported_functions = child.exported_functions
        self.aliases = child.aliases
        self.expand_aliases = child.expand_aliases
        self.traps = child.traps
        self.bash_env = child.bash_env
        self.exported = child.exported
        self.allexport = child.allexport

    def fork(self, *, subshell=False):
        child = Shell()
        child.adopt(self)
        child.traps = {} if subshell else self.traps.copy()
        child.handling = self.handling and not subshell
        child.functions = self.functions.copy()
        child.exported_functions = self.exported_functions.copy()
        return child

    def define(self, part, conditional):
        # A conditional definition may not replace the previous one.
        choices = self.functions.get(part.name, (None,)) if conditional else ()
        if part not in choices:
            self.functions[part.name] = (*choices, part)
        if self.allexport:
            self.exported_functions.add(part.name)

    def trap(self, args, conditional):
        """Track each handler separately, without the trap command's redirects."""
        if args[:1] == ["--"]:
            args = args[1:]
        if not args or args[0] in ("-p", "-l"):
            return
        action, signals = ("-", args) if args[0].isdigit() else (args[0], args[1:])
        for signal in signals:
            name = "EXIT" if signal == "0" else signal.upper()
            if not conditional:
                self.traps.pop(name, None)
            previous = self.traps.get(name, ())
            if action not in ("-", "") and action not in previous:
                self.traps[name] = (*previous, action)

    def may_trigger_error(self, args):
        # Don't invent a failure for a plain display or a shell control word.
        simple = (args[0] in (":", "true", "trap", "echo", "exit", "fi", "done", "esac")
                  or args in (["cat"], ["cat", "-"], ["exec"])
                  or (args[0] == "printf" and len(args) > 1 and "%" not in args[1]))
        return not simple or args[0] in self.functions

    def handlers(self, events, depth, descriptors, inherited, files, positional, redirected,
                 *, conditional=False):
        """A trap runs in this shell. Only its command-local redirects expire."""
        if self.handling:
            return []
        emitted = []
        # Freeze the dispatch list: an action can unregister itself or set
        # another trap. Suppress recursive callbacks while inspecting it.
        actions = dict.fromkeys(action for name in events for action in self.traps.get(name, ()))
        for action in actions:
            active = descriptors | redirected
            if isinstance(action, Unresolved):
                if ("git" in action or files.contents or files.expands_document(action)
                        or any(files.resolve(s.inputs) for s in active.values())):
                    raise ValueError("Cannot determine trap handler")
                continue
            changes = {}
            self.handling = True
            try:
                emitted.extend((yield from segment_commands(
                    grouped_segments(action), depth + 1, active, inherited, self, files,
                    positional=positional, persist=changes, conditional=conditional or len(actions) > 1)))
            finally:
                self.handling = False
            redirected.update(changes)
        return list(dict.fromkeys(emitted))

    def child(self, bash_env, inherit, mode):
        child = Shell(bash_env)
        child.expand_aliases = mode.expand_aliases
        if inherit and mode.imports:
            for name in self.exported_functions:
                choices = self.functions[name]
                # Import support depends on both shells. Keep the external
                # executable as a candidate when the function is not imported.
                child.functions[name] = choices if None in choices else (*choices, None)
                child.exported_functions.add(name)
        return child

    def apply_builtin(self, args, conditional):
        """Apply changes to names and options in the current shell."""
        if args[0] in ("unset", "unfunction"):
            self.unset(args, conditional)
        elif args[0] in ("alias", "unalias", "shopt"):
            self.update_aliases(args, conditional)
        elif args[0] in ("export", "declare", "typeset", "local"):
            self.export(args, conditional)
        elif args[0] == "set":
            self.set_flags(args[1:], conditional)

    def export(self, args, conditional):
        flags = ""
        i = 1
        while i < len(args) and args[i].startswith(("-", "+")):
            flag = args[i]
            i += 1
            if flag == "--":
                break
            flags += flag
        if args[0] != "export" and "x" not in flags:
            return
        enable = "n" not in flags and "+" not in flags
        if "f" not in flags:
            self.assign(args[i:], conditional, export=enable)
            return
        for name in args[i:]:
            if isinstance(name, Unresolved):
                if enable:
                    self.exported_functions.update(self.functions)
            elif enable and name in self.functions:
                self.exported_functions.add(name)
            elif not enable and not conditional:
                self.exported_functions.discard(name)

    def set_flags(self, words, conditional):
        options = iter(words)
        for option in options:
            if not option.startswith(("-", "+")) or option == "--":
                break
            long_name = next(options, None) if option.endswith("o") else None
            if long_name == "posix" and option[0] == "-":
                self.expand_aliases = True
            if "a" in option or long_name == "allexport":
                self.allexport = option[0] == "-" or (conditional and self.allexport)

    def update_aliases(self, args, conditional):
        # Bash reads a complete command before executing alias definitions.
        # Copy on write so the current line keeps its previous bindings.
        if args[0] == "shopt":
            if "expand_aliases" in args:
                flags = "".join(arg for arg in args[1:] if arg.startswith("-"))
                if "s" in flags:
                    self.expand_aliases = True
                elif "u" in flags and not conditional:
                    self.expand_aliases = False
            return
        self.aliases = self.aliases.copy()
        for arg in args[1:]:
            if args[0] == "unalias":
                if not conditional:
                    if arg == "-a":
                        self.aliases.clear()
                    else:
                        self.aliases.pop(arg, None)
                continue
            name, sep, value = arg.partition("=")
            if sep:
                uncertain = conditional and name in self.aliases and self.aliases[name] != value
                self.aliases[name] = UNKNOWN_OUTPUT if uncertain or isinstance(arg, Unresolved) else value

    def assign(self, words, conditional, export=None):
        for word in words:
            key, sep, value = word.partition("=")
            if key != "BASH_ENV":
                continue
            if sep:
                self.bash_env = UNKNOWN_OUTPUT if conditional and self.bash_env != value else value
                self.exported |= self.allexport
            if export is not None:
                self.exported = export or (conditional and self.exported)

    def environment(self, prefix):
        """Apply command-local assignments and env options without persisting them."""
        path = self.bash_env if self.exported else None
        inherit = True
        wrapper = None
        for i, word in enumerate(prefix):
            if os.path.basename(word) in WRAPPERS:
                wrapper = os.path.basename(word)
            if word.startswith("BASH_ENV="):
                path = word.partition("=")[2]
            elif ((wrapper == "env" and word in ("-", "-i", "--ignore-environment"))
                  or (wrapper == "exec" and word == "-c")):
                inherit = False
                path = None
            elif (word in ("-uBASH_ENV", "--unset=BASH_ENV")
                  or (i and word == "BASH_ENV" and prefix[i - 1] in ("-u", "--unset"))):
                path = None
        return path, inherit

    def unset(self, args, conditional):
        """An ambiguous removal may leave either the function or its executable."""
        function = args[0] == "unfunction"
        variable = False
        for word in args[1:]:
            if word.startswith("-"):
                function |= "f" in word
                variable |= "v" in word
                conditional |= "m" in word
                continue
            dynamic = isinstance(word, Unresolved) or any(c in word for c in "*?[")
            if not function and (word == "BASH_ENV" or dynamic):
                self.assign(["BASH_ENV="], conditional or dynamic, export=False)
            if variable:
                continue
            for name in tuple(self.functions) if dynamic else (word,):
                if name not in self.functions:
                    continue
                if function and not conditional and not dynamic:
                    del self.functions[name]
                    self.exported_functions.discard(name)
                elif None not in self.functions[name]:
                    self.functions[name] += (None,)


class Group(NamedTuple):
    descriptors: dict
    outputs: Output
    redirected: dict
    shell: Shell
    start: int
    substitution: bool


def substitution_arguments(words, depth, descriptors, inherited, shell, files, positional):
    """Inspect every embedded command, including those in data arguments.

    Run only the parser. A subshell inherits input before the enclosing
    command's redirects and captures stdout independently of its caller.
    """
    captured = {}
    for index, word in enumerate(words):
        if not isinstance(word, SubstitutedWord):
            continue
        for inner in word.scripts:
            nested = segment_commands(grouped_segments(inner), depth + 1,
                                      descriptors | {"1": STDOUT}, inherited,
                                      shell.fork(subshell=True), files, positional=positional)
            prior = False
            try:
                while True:
                    args, override = next(nested)
                    if args[0] == "git":
                        yield args, prior or override
                    # A cd inside the substitution affects this invocation
                    # only. It must not invalidate an outer commit message.
                    prior = True
            except StopIteration as end:
                output = end.value
            # Field splitting or surrounding text can change argv. Only a
            # single, quoted substitution with known output is one word.
            if (word in (f'"$({inner})"', f'"`{inner}`"')
                    and len(output) == 1 and output[0] is not UNKNOWN_OUTPUT):
                captured[index] = output[0].rstrip("\n")
    return captured


def segment_commands(segments, depth, descriptors, inherited, shell, files, *,
                     conditional=False, persist=None, positional=None, parsed_aliases=None,
                     suppress_err=False):
    if depth > 4:
        raise ValueError("Too many shell wrappers")
    descriptors.setdefault("1", STDOUT)
    inputs = None
    outputs = Output()
    redirected = {}
    groups = []
    pending = {}
    # A function may not inherit ERR, DEBUG or RETURN (Bash tracing options).
    # Keep the caller's handlers and the alternative in which they did not run.
    inherited_traps = {}
    if parsed_aliases is not None:
        inherited_traps = {name: shell.traps[name] for name in ("ERR", "DEBUG", "RETURN")
                           if name in shell.traps}
    # Bash expands aliases when it reads a function, even if its invocation
    # happens much later. eval and source parse new code at execution time.
    aliases = parsed_aliases
    if aliases is None:
        aliases = shell.aliases if shell.expand_aliases else {}
    for index, part in enumerate(segments):
        if isinstance(part, Function):
            part = part._replace(aliases=aliases)
            pending[id(part.body)] = part
            shell.define(part, conditional)
            continue
        segment, op = part.command, part.operator
        # Once control flow branches, textual order alone cannot prove
        # that an earlier function definition was replaced.
        keyword = segment.partition(" ")[0]
        if keyword in CONTROL_END or keyword in {"then", "elif", "else", "do"}:
            outputs.conditional = True
            conditional = True
        # DEBUG runs before function lookup and before even this command's
        # redirects. Signal delivery is possible but not guaranteed.
        if shell.traps and segment and not shell.handling:
            events = [name for name in shell.traps if name not in ("ERR", "EXIT", "RETURN")]
            callback = yield from shell.handlers(
                events, depth, descriptors, inherited, files, positional, redirected,
                conditional=conditional or events != ["DEBUG"] or "DEBUG" in inherited_traps)
            if callback:
                outputs.conditional = True
                outputs.add(callback)
        functions = shell.functions
        # A pipeline supplies fd 0 before command-local redirects are applied.
        active = descriptors | redirected
        if op in ("|", "|&") and part.words:
            active["1"] = STDOUT
        if inputs is not None:
            active["0"] = Stream(tuple(inputs))
        elif not segment and not part.redirects and op not in ("(", "{"):
            active["0"] = Stream()
        previous = active.copy()
        changed = apply_redirects(part.redirects, active, files, inputs)
        inputs = files.resolve(active["0"].inputs)
        if aliases:
            original = part
            part, name = original.expand_alias(aliases)
            if name and (name in functions or name in SHELLS or name in WRAPPERS
                         or name in ("git", "eval", "source", ".")):
                # A shell without alias expansion may still run the original.
                fallback = shell.fork(subshell=True)
                fallback.expand_aliases = False
                yield from segment_commands([Segment(original.words, "")], depth + 1,
                                            active, inherited, fallback, files, positional=positional)
        captured = yield from substitution_arguments(
            part.words, depth, previous, inherited, shell, files, positional)
        words = part.argv(positional, captured)
        if "=" in segment:
            files.assignments(words)
        command_substitution = False
        # A nested shell writes to inherited destinations itself. Only calls
        # running in this shell can leave descriptor changes behind.
        direct_output = True
        call_changes = {}
        # Functions, eval and source share definitions with the calling shell.
        # A pipeline producer or background job has its own copy.
        caller = shell.fork(subshell=True) if part.detached else shell
        if "BASH_ENV=" in segment and all(re.match(r"^[a-zA-Z_]\w*=", word) for word in words):
            caller.assign(words, conditional)
        temporary = None
        # Testing a function's status suppresses ERR inside that call too.
        tested = suppress_err or part.tests_status
        definite_error = None
        for args, override, allow_function in unwrap(words, functions):
            command_substitution = (op == "(" and args[-1].endswith("$")
                                    and (len(args) == 1 or args[0] == "eval"))
            if command_substitution:
                # The group below collects the output used as command text.
                yield args, override or inherited
                continue
            program = words[-len(args)]
            if not tested and "ERR" in caller.traps and caller.may_trigger_error(args):
                definite_error = (args[0] == "false" and args[0] not in functions
                                  and "ERR" not in inherited_traps)
            if isinstance(program, Unresolved) or program.startswith("`"):
                # Unknown executables can read scripts even outside a function.
                if (positional is UNKNOWN_ARGS or inputs or files.expands_document(program)
                        or "$(" in program or "`" in program
                        or files.read(args[1:], active)):
                    raise ValueError("Cannot determine the function or document reader")
            if positional is not None and changes_positional(args):
                positional = UNKNOWN_ARGS
            if args == ["exec"]:
                # Without a command, exec changes this shell's input. It
                # does not copy that input to the next pipeline stage.
                if not part.detached:
                    for fd, values in changed.items():
                        if conditional:
                            prior = redirected.get(fd, descriptors.get(fd, Stream()))
                            values = prior.combine(values)
                        redirected[fd] = values
                inputs = []
                continue
            override |= inherited
            prefix_words = words[:-len(args)]
            if prefix_words[:1] == ["exec"] and not conditional:
                # A command replaces this process. A bare exec above only
                # changes descriptors and leaves the handler in place.
                caller.traps.clear()
            bash_env, inherit = caller.environment(prefix_words)
            if any(word.startswith("BASH_ENV=") for word in prefix_words):
                # A prefix assignment is also visible to Bash launched inside
                # a function, but expires when that call returns.
                temporary = caller.bash_env, caller.exported
                caller.bash_env, caller.exported = bash_env, True
            if allow_function and args[0] in functions and op != "(":
                direct_output = False
                emitted = []
                choices = functions[args[0]]
                for definition in choices:
                    if definition is None:
                        # The conditional definition could have been skipped.
                        # Keep the original executable and arguments too.
                        body = [Segment(tuple(map(shlex.quote, ["command", *args])), "")]
                        definition = Function(args[0], body, {})
                    pending.pop(id(definition.body), None)
                    emitted.extend((yield from segment_commands(
                        definition.body, depth + 1, active, override, caller, files,
                        conditional=conditional or len(choices) > 1,
                        parsed_aliases=definition.aliases, suppress_err=tested,
                        persist=call_changes, positional=[Unresolved("$0"), *args[1:]])))
                inputs = list(dict.fromkeys(emitted))
                continue
            # unwrap normalizes the executable name. Keep the original path
            # for direct invocations such as ./script.sh.
            script, filename, startup, script_args, mode = execution_target(program, args, positional, bash_env)
            prefix = startup_commands(startup, files, active)
            if script is not None:
                direct_output = False
                if isinstance(script, Unresolved) or (op == "(" and script.endswith("$")):
                    raise ValueError("Cannot determine expanded shell script")
                # eval runs in this shell. A separate shell's -c starts fresh.
                same_shell = args[0] == "eval"
                inputs = yield from segment_commands(
                    prefix + grouped_segments(script), depth + 1, active, override,
                    caller if same_shell else caller.child(bash_env, inherit, mode), files,
                    conditional=same_shell and (conditional or bool(groups)),
                    suppress_err=same_shell and tested,
                    positional=script_args,
                    persist=call_changes if same_shell else None)
                continue
            yield args, override
            if program == args[0] and (allow_function or "builtin" in prefix_words or "command" in prefix_words):
                if args[0] == "trap":
                    caller.trap(args[1:], conditional)
                    inputs = []
                    continue
                caller.apply_builtin(args, conditional)
                if args[0] == "exit" and "EXIT" in caller.traps:
                    # Exit unwinds temporary redirects on calls and groups.
                    # A later cancellation cannot rule out the current trap.
                    conditional = True
            if args[0] == "return" and persist is not None and not part.detached:
                # Keep scanning, but do not export definitions past a plain
                # return. A conditional return leaves both outcomes possible.
                if groups or words[0] not in ("return", "builtin", "command"):
                    conditional = True
                elif not conditional:
                    shell = shell.fork()
            inputs = files.track_command(args, inputs, active)
            # A plain foreground cat drains a literal stdin before EXIT.
            # Keep other possibilities for branches, files and redirects.
            if (args in (["cat"], ["cat", "-"]) and not (changed or conditional or part.detached)
                    and inputs and all(isinstance(item, str) for item in active["0"].inputs)):
                redirected["0"] = Stream()
            scripts, script_stdin = files.script_inputs(args, filename, inputs, active, prefix)
            if scripts is None:
                inputs = filter_output(args, inputs)
                continue
            # A script can itself print a document for another shell.
            direct_output = False
            same_shell = args[0] in ("source", ".")
            emitted = []
            for body in scripts:
                if body is UNKNOWN_OUTPUT:
                    raise ValueError("Cannot determine transformed shell input")
                emitted.append((yield from segment_commands(
                    prefix + grouped_segments(body), depth + 1, active | {"0": script_stdin},
                    override, caller if same_shell else caller.child(bash_env, inherit, mode), files,
                    conditional=same_shell and (conditional or bool(groups) or len(scripts) > 1),
                    suppress_err=same_shell and tested,
                    positional=script_args,
                    persist=call_changes if same_shell else None)))
            # xargs runs its records in sequence. Other scripts here
            # are alternative contents of the same input.
            inputs = (concatenate(emitted) if args[0] == "xargs" else
                      list(dict.fromkeys(body for choice in emitted for body in choice)))
        if temporary is not None:
            caller.bash_env, caller.exported = temporary
        if not part.detached:
            # A redirection on the call itself is restored when it returns.
            for fd in call_changes.keys() - changed.keys():
                redirected[fd] = call_changes[fd]
        if definite_error is not None:
            callback = yield from caller.handlers(
                ("ERR",), depth, descriptors, inherited, files, positional, redirected,
                conditional=conditional or not definite_error)
            if callback:
                outputs.conditional = True
                outputs.add(callback)
        if op == "\n" and not (groups or part.continuation) and parsed_aliases is None:
            aliases = shell.aliases if shell.expand_aliases else {}
        # In 'f && g', f has already run when the shell chooses whether to run g.
        if op in ("&&", "||", "&"):
            outputs.conditional = True
            conditional = True
        elif op in ("|", "|&"):
            conditional = True
        if direct_output and words and inputs:
            inputs = active["1"].forward(files, inputs, op)
        if op in ("(", "{"):
            groups.append(Group(descriptors, outputs, redirected, shell, index, command_substitution))
            shell = shell.fork(subshell=op == "(")
            descriptors, outputs, redirected, inputs = active, Output(), {}, None
        elif groups and GROUP_START.get(op) == segments[groups[-1].start].operator:
            # All commands inside the group share its stdout.
            outputs.add(inputs)
            if op == ")" and "EXIT" in shell.traps:
                outputs.add((yield from shell.handlers(
                    ("EXIT",), depth, descriptors, inherited, files, positional, redirected)))
            inputs = outputs.result()
            inner_redirects, inner_shell = redirected, shell
            descriptors, outputs, redirected, shell, start, command_substitution = groups.pop()
            # A document expanded in command position can supply several
            # arguments or just part of a command continued after ')'.
            if command_substitution and inputs:
                raise ValueError("Cannot determine a command from substituted output")
            if inputs and op == ")" and segments[start].command.endswith("$"):
                files.assignments(segments[start].words, captured=True)
            # A trailing pipe or '&' applies to the entire brace group.
            suffix = segments[index + 1] if index + 1 < len(segments) else None
            if (op == "}" and not segments[start].detached
                    and not (isinstance(suffix, Segment) and suffix.detached)):
                shell.adopt(inner_shell)
                redirected.update(inner_redirects)
        elif op not in ("|", "|&"):
            outputs.add(inputs)
            inputs = None
    if groups:
        raise ValueError("Unclosed command group")
    # A callback may be invoked indirectly. Check its fixed operations
    # separately so they cannot change the order of the observed calls.
    for declaration in pending.values():
        yield from declaration.fixed_commands(depth, files.cwd)
    outputs.add(inputs)
    # A returning function or sourced file can have a different input
    # from the enclosing shell when it eventually exits.
    event = "EXIT" if persist is None else "RETURN"
    if event in shell.traps:
        outputs.add((yield from shell.handlers(
            (event,), depth, descriptors, inherited, files, positional, redirected,
            conditional=conditional or event in inherited_traps)))
    for name, previous in inherited_traps.items():
        shell.traps[name] = tuple(dict.fromkeys((*previous, *shell.traps.get(name, ()))))
    if persist is not None:
        # Include persistent descriptor changes made by the RETURN handler.
        for fd, value in redirected.items():
            persist[fd] = persist[fd].combine(value) if fd in persist else value
    return outputs.result()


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
        if name in TIMEOUTS:
            if arg in ("--foreground", "--preserve-status", "--verbose") or re.fullmatch("-[fpv]+", arg):
                continue
            if arg in ("--signal", "--kill-after") or re.fullmatch("-[fpv]*[ks]", arg):
                i += 1
            elif not re.fullmatch(r"(?:-[fpv]*[ks]|--(?:signal|kill-after)=).+", arg):
                raise ValueError("Cannot determine timeout options")
        elif name in BUFFERS:
            if arg in ("-i", "-o", "-e", "--input", "--output", "--error"):
                i += 1
            elif not re.fullmatch(r"(?:-[ioe]|--(?:input|output|error)=).+", arg):
                raise ValueError("Cannot determine stdbuf options")
        elif name == "nice" and arg in ("-n", "--adjustment"):
            i += 1
        elif name == "nice" and re.fullmatch(r"(?:-n?|--adjustment=)[+-]?\d+", arg):
            continue
        elif name == "setsid" and arg in ("-c", "-f", "-w", "--ctty", "--fork", "--wait"):
            continue
        elif name == "env" and arg in ("-", "-i", "--ignore-environment"):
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
        elif name in ("command", "time") and arg == "-p":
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
    if name in TIMEOUTS:
        if i >= len(words) or isinstance(words[i], Unresolved):
            raise ValueError("Cannot determine timeout duration")
        i += 1
    return i, changed


def unwrap(words, functions=()):
    override = False
    allow_function = True
    i = 0
    while i < len(words):
        word = words[i]
        i += 1
        if re.match(r"^[a-zA-Z_]\w*=", word):
            override |= changes_target(word.partition("=")[0])
            continue
        name = word if word.startswith("`") else os.path.basename(word)
        if name in WRAPPERS and not (allow_function and word in functions and word != "time"):
            # Only the shell keyword time preserves normal function lookup.
            allow_function &= word == "time"
            i, changed = wrapper_options(name, words, i)
            override |= changed
            if name == "exec" and i == len(words):
                yield [name], override, False
                return
            continue
        if word in COMMAND_PREFIXES:
            continue
        yield [name, *words[i:]], override, allow_function and name == word
        return


def git_args(words, cwd, override):
    i = 1
    while i < len(words) and words[i].startswith("-"):
        flag = words[i]
        if isinstance(flag, Unresolved):
            break  # Retain an unknown global option for the caller to reject.
        i += 1
        if flag in ("-C", "--git-dir", "--work-tree", "--namespace", "-c", "--config-env"):
            value = words[i]
            if isinstance(value, Unresolved) and not isinstance(value, QuotedExpansion):
                break  # Field splitting can change the subcommand.
            i += 1
            if flag == "-C" and not isinstance(value, Unresolved):
                cwd = cwd / value
            else:
                override = True
        elif flag.startswith("-C"):
            cwd = cwd / flag[2:]
        elif flag not in ("--no-pager", "--no-optional-locks", "-P", "-p", "--paginate"):
            override = True
    return words[i:], cwd, override


def unresolved_git_options(command, args):
    """Allow unknown data only where its position and argument count are fixed."""
    if not any(isinstance(arg, Unresolved) for arg in args):
        return False
    commit_data = ("--message", "--file", "--author", "--date", "--trailer")
    # After an unfamiliar option, even -- or -m might be its operand. Only
    # trust a new data boundary after a known switch or a complete argument.
    boundary = True
    it = iter(args)
    for arg in it:
        if boundary and arg == "--":
            # Push still takes destinations after --. Path checks run as usual.
            return command == "push" and any(isinstance(a, Unresolved) for a in it)
        takes_data = ((command == "commit" and (arg in commit_data or re.fullmatch(r"-[sqvn]*[mF]", arg)))
                      or (command == "push" and arg in ("-o", "--push-option")))
        if boundary and takes_data:
            value = next(it, None)
            if isinstance(value, Unresolved) and not isinstance(value, QuotedExpansion):
                return True
            continue
        attached = command == "commit" and (arg.partition("=")[0] in commit_data
                                             or re.match(r"-[sqvn]*[mF].", arg, re.S))
        if isinstance(arg, Unresolved) and not (attached and isinstance(arg, QuotedExpansion)):
            return True
        boundary = (attached or not arg.startswith("-") or "=" in arg or re.fullmatch(r"-[Ssqvnu]+", arg)
                    or arg in ("--amend", "--signoff", "--no-verify", "--allow-empty", "--staged",
                               "--dry-run", "--set-upstream", "--tags", "--list"))
    return False


def valid_transport_setting(command, section, scope, name, value):
    """Recognize a narrow subset of inherited settings, never execute a helper."""
    if not HTTPS_SCOPE.fullmatch(scope.lower()):
        return False
    if section == "credential":
        if name == "helper":
            # An empty entry clears previous helpers before Codex supplies its own.
            if value == "":
                return True
            match = CODEX_HELPER.fullmatch(value)
            if not match:
                return False
            if command == "commit":
                return True
            # A push can invoke the helper. Match the installed command or its
            # resolved target without running it or resolving a supplied path.
            codex = shutil.which("codex")
            return bool(codex and os.path.isabs(codex)
                        and match["path"] in (codex, os.path.realpath(codex)))
        return name == "usehttppath" and value == "true"
    if section == "http":
        if name == "proactiveauth":
            return value in ("basic", "auto", "none")
        return name == "followredirects" and value == "false"
    return False


def inherited_config_error(command):
    """Check every active pair before read_git drops the command-scope settings."""
    count = os.environ.get("GIT_CONFIG_COUNT", "")
    if count in ("", "0"):
        return
    # Bound decimal conversion. Each pair requires two environment variables.
    if not re.fullmatch(r"[1-9][0-9]{0,9}", count) or int(count) > len(os.environ) // 2:
        return "Git の追加設定の件数（GIT_CONFIG_COUNT）が不正です。"
    push_scopes = {}
    push_helper = None
    for i in range(int(count)):
        # Even the key can contain credentials. Only report the variable's index.
        location = f"Git の追加設定（GIT_CONFIG_KEY_{i}）"
        key = os.environ.get(f"GIT_CONFIG_KEY_{i}")
        value = os.environ.get(f"GIT_CONFIG_VALUE_{i}")
        if not key or not key.isascii():
            return location + "のキーが未指定または不正です。"
        if value is None:
            return location + f"に対応する GIT_CONFIG_VALUE_{i} がありません。"
        section, _, option = key.partition(".")
        section = section.lower()
        if key.lower() == "color.ui":
            if value.lower() not in COLOR_MODES:
                return location + "の表示色の指定が不正です。"
            continue
        if section not in ("credential", "http"):
            return location + f"は未対応です。{command} の対象や送信先への影響を判定できません。"
        if command not in ("commit", "push"):
            return location + f"に認証・HTTP 設定があるため、{command} を停止しました。"
        # Preserve the case of the URL path when grouping settings.
        scope, _, name = option.rpartition(".")
        name = name.lower()
        if not valid_transport_setting(command, section, scope, name, value):
            return location + "の認証・HTTP 設定の種類、適用範囲または値を確認できません。"
        if command != "push":
            continue

        # Git accumulates helpers. Require a reset before the single Codex
        # helper, and the same helper for every HTTPS scope.
        _, seen = push_scopes.setdefault(scope, (location, set()))
        if name == "helper" and not value:
            name = "helper-reset"
        if name in seen:
            return location + "の認証・HTTP 設定が重複しているため、push を停止しました。"
        if name == "helper":
            if "helper-reset" not in seen or push_helper not in (None, value):
                return location + "の認証・HTTP 設定の組み合わせを確認できないため、push を停止しました。"
            push_helper = value
        seen.add(name)
    for location, seen in push_scopes.values():
        if seen != PUSH_TRANSPORT_SETTINGS:
            return location + "と同じ適用先の認証・HTTP 設定が不足しているため、push を停止しました。"


def inspect_event(event, guard):
    if event.get("hook_event_name") != "PreToolUse" or event.get("tool_name") != "Bash":
        return
    source = event["tool_input"]["command"]
    if "git" not in source:
        return
    cwd = Path(event["cwd"])
    for index, (words, override) in enumerate(commands(source, files=DocumentFiles(cwd))):
        if words[0] != "git":
            continue
        args, directory, override = git_args(words, cwd, override)
        if not args:
            continue
        if isinstance(args[0], Unresolved):
            return EXPANSION
        if args[0] not in guard.COMMANDS:
            continue
        if unresolved_git_options(args[0], args[1:]):
            return EXPANSION
        if args[0] in ("commit", "push", "checkout"):
            if index or override:
                return UNCERTAIN
            overrides = TARGET_ENV.intersection(os.environ)
            if overrides:
                return f"環境変数 {min(overrides)} により Git の検査対象や設定が変わる可能性があります。"
            reason = inherited_config_error(args[0])
            if reason:
                return reason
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
