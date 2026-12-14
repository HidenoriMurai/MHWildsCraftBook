"""Validate repository configuration and exercise the installed Codex hooks."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / ".codex/hooks/codex-agent-template"
CONFIG = ROOT / ".codex/hooks.json"


class ConfigurationTests(unittest.TestCase):
    def test_hook_registration(self):
        events = json.loads(CONFIG.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        commands = [
            hook["command"]
            for event in events if re.fullmatch(event["matcher"], "Bash")
            for hook in event["hooks"] if hook["type"] == "command"
        ]
        for guard in ("git", "secret"):
            with self.subTest(guard=guard):
                pattern = rf"""codex-agent-template/runner\.py["']?\s+{guard}\b"""
                self.assertEqual(sum(len(re.findall(pattern, cmd)) for cmd in commands), 1)

    def test_yaml_syntax(self):
        # Parse the complete stream without constructing objects from YAML tags.
        for directory in (ROOT / ".github/workflows", ROOT / ".codex/skills"):
            paths = sorted(p for p in directory.rglob("*") if p.suffix in {".yml", ".yaml"})
            self.assertTrue(paths, directory)
            for path in paths:
                with self.subTest(path=path.relative_to(ROOT)):
                    subprocess.run(
                        ["ruby", "-ryaml", "-e", "YAML.parse_stream(STDIN.read)"],
                        input=path.read_bytes(), check=True,
                    )

    def test_python_syntax(self):
        for directory in (ROOT / ".codex/hooks", ROOT / "ci"):
            paths = sorted(directory.rglob("*.py"))
            self.assertTrue(paths, directory)
            for path in paths:
                with self.subTest(path=path.relative_to(ROOT)):
                    compile(path.read_bytes(), str(path), "exec")


class HookTests(unittest.TestCase):
    def test_git_guard(self):
        # Only runner.py receives the command text. No shell executes it.
        cases = (("git branch --list", False), ("git switch --discard-changes sample", True))
        for command, denied in cases:
            with self.subTest(command=command):
                event = {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "tool_input": {"command": command},
                    "cwd": str(ROOT),
                }
                result = subprocess.run(
                    [sys.executable, "-I", "-B", "-S", HOOKS / "runner.py", "git"],
                    input=json.dumps(event), capture_output=True, text=True,
                    check=True, timeout=12, cwd=ROOT,
                )
                if denied:
                    decision = json.loads(result.stdout)["hookSpecificOutput"]
                    self.assertEqual(decision["permissionDecision"], "deny")
                    guard = runpy.run_path(str(HOOKS / "git_guard.py"))
                    self.assertEqual(decision["permissionDecisionReason"], guard["DISCARD"])
                else:
                    self.assertEqual(result.stdout, "")

    def test_secret_guard(self):
        # Test path classification without reading any environment file or Git index.
        protected = runpy.run_path(str(HOOKS / "secret_guard.py"))["protected"]
        self.assertTrue(protected(b".env"))
        self.assertFalse(protected(b".env.example"))
        self.assertTrue(protected(b"docs/workLog/current.md"))
        self.assertFalse(protected(b"docs/workLog/README.md"))


if __name__ == "__main__":
    unittest.main()
