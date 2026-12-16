"""Local price boundary and secret handoff tests. No credentials or AWS calls."""
from decimal import Decimal
import os
from pathlib import Path
import runpy
import secrets
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
pricing = runpy.run_path(str(ROOT / "scripts/estimate_demo.py"))
fetch = runpy.run_path(str(ROOT / "infra/release/fetch_api.py"))["main"]


class DemoTests(unittest.TestCase):
    def test_budget(self):
        decision = pricing["decision"]
        self.assertLess(sum(pricing["estimate"]().values()), 1)
        self.assertEqual(decision(None, 0, 1), "検証保留")
        self.assertEqual(decision(0, None, 1), "検証保留")
        self.assertEqual(decision(8, 1, 1), "費用条件内・構築は別途確認")
        self.assertEqual(decision(8, Decimal("1.01"), 1), "構築見送り")
        self.assertEqual(decision(0, 0, 2), "1回の目標超過・再見積もり")

    @patch("subprocess.run")
    def test_api_secret(self, command):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"APP_ENV": "test"}, clear=True):
            self.assertFalse(fetch())
            command.assert_not_called()
            os.environ.update(APP_ENV="production", DB_INSTANCE_ID="mhw-abc123")
            result = command.return_value
            result.returncode, result.stdout = 0, b"malformed"
            self.assertFalse(fetch())
            result.stdout = secrets.token_hex(32).encode() + b"\n"
            result.returncode = 1
            self.assertFalse(fetch())
            result.returncode = 0
            target = Path(folder) / "secret"
            with patch.dict(fetch.__globals__, {"Path": lambda _: target}):
                self.assertTrue(fetch())
                with self.assertRaises(FileExistsError):
                    fetch()
            self.assertIn("mhw-abc123/api", command.call_args.args[0])
            self.assertTrue(target.read_bytes() == result.stdout[:-1])
            self.assertEqual(target.stat().st_mode & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
