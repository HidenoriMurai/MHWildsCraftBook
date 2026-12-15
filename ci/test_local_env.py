"""Local environment regression tests. No DB, real env file or secret is used."""

from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("local_env", ROOT / "scripts/local_env.py")
local = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)


def settings_text(values):
    return "".join(f"{key}={value}\n" for key, value in values.items())


class LocalEnvironmentTests(unittest.TestCase):
    def setUp(self):
        # Keep the Docker CLI usable, but isolate tests from the developer's shell settings.
        shell = {k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR") if k in os.environ}
        for change in (patch.dict(os.environ, shell, clear=True),
                       patch.object(local, "PRIVATE", ROOT.parent / "mhw-example")):
            change.start()
            self.addCleanup(change.stop)
        self.dev = local.Environment("development", "mhw-dev")
        self.test = local.Environment("test", "mhw-test-0123456789ab")

    def test_example_and_generated_settings(self):
        fields = [s for s in (ROOT / ".env.example").read_text().splitlines()
                  if s and not s.startswith("#")]
        for env in (self.dev, self.test):
            self.assertCountEqual(fields, [f"{name}=" for name in env.settings])
            env.validate_settings(settings_text(env.settings))
        self.assertNotEqual(self.dev.directory, self.test.directory)
        self.assertEqual((self.dev.hostname, self.test.hostname), ("localhost", "nginx"))

    def test_file_mismatch_and_shell_override_are_rejected(self):
        settings = self.test.settings
        for key, bad in {
            "APP_ENV": "development", "DB_HOST": "wrong.invalid", "DB_PORT": "3307",
            "DB_NAME": self.dev.settings["DB_NAME"],
            "MYSQL_ROOT_SECRET_FILE": self.dev.settings["MYSQL_ROOT_SECRET_FILE"],
            "TLS_CERT_FILE": self.dev.settings["TLS_CERT_FILE"],
            "TLS_KEY_FILE": self.dev.settings["TLS_KEY_FILE"],
        }.items():
            with self.subTest(field=key):
                changed = {**settings, key: bad}
                with self.assertRaisesRegex(local.SetupError, key) as error:
                    self.test.validate_settings(settings_text(changed))
                self.assertNotIn(bad, str(error.exception))
                with patch.dict(os.environ, {key: bad}), self.assertRaisesRegex(local.SetupError, key):
                    self.test.validate_settings(settings_text(settings))

    def test_incomplete_duplicate_and_unknown_settings(self):
        valid = settings_text(self.dev.settings)
        for text in (valid.split("\n", 1)[1], valid + valid, valid + "UNKNOWN=example\n"):
            with self.subTest(), self.assertRaises(local.SetupError):
                self.dev.validate_settings(text)

    def test_wrong_project_and_shell_routing_fail_before_docker(self):
        with patch.object(local, "run") as command:
            with self.assertRaises(local.SetupError):
                local.check(self.dev, local.Environment("test", self.dev.project))
            for key in ("DOCKER_HOST", "COMPOSE_FILE", "COMPOSE_PROJECT_NAME", "COMPOSE_ENV_FILES",
                        "COMPOSE_REMOVE_ORPHANS", "MYSQL_DATABASE", "DATABASE_URL", "DB_PASSWORD_FILE"):
                with self.subTest(field=key), patch.dict(os.environ, {key: "wrong"}):
                    with self.assertRaisesRegex(local.SetupError, key):
                        local.check(self.dev, self.test)
            command.assert_not_called()

    def test_shared_credentials_or_remote_context_are_rejected(self):
        for pair in [(b"a", b"y"), (b"b", b"x")]:
            with patch.object(local.Environment, "validate", side_effect=[(b"a", b"x"), pair]):
                with self.assertRaisesRegex(local.SetupError, "共有"):
                    local.check(self.dev, self.test)
        with patch.object(local.Environment, "validate", side_effect=[(b"a", b"x"), (b"b", b"y")]), \
                patch.object(local, "run", return_value=b"non-local"):
            with self.assertRaisesRegex(local.SetupError, "Docker"):
                local.check(self.dev, self.test)

    def test_init_preserves_existing_configuration(self):
        with patch.object(Path, "mkdir"), patch.object(Path, "exists", return_value=True), \
                patch.object(local, "create") as create, patch.object(local, "run") as generate:
            self.dev.init()
            create.assert_not_called()
            generate.assert_not_called()

    def test_compose_files_and_isolation(self):
        # Render the actual YAML with dummy paths. No daemon, containers or local env files.
        with patch.object(local.Environment, "env_file", Path(os.devnull)):
            self.dev.check_compose()
            self.test.check_compose()
            config = json.loads(self.test.compose("config", "--format", "json", label="test"))
        db = config["services"]["db"]
        for change in (
            {"ports": [{"published": "3306"}]}, {"image": "mysql:latest"},
            {"volumes": [{"type": "volume", "target": "/var/lib/mysql", "source": "mysql_data"}]},
            {"secrets": [{"source": "other"}]},
        ):
            with self.subTest(fields=list(change)), patch.dict(db, change):
                with patch.object(local.Environment, "compose", return_value=json.dumps(config)):
                    with self.assertRaises(local.SetupError):
                        self.test.check_compose()

    def test_docker_diagnostics_are_not_disclosed(self):
        result = subprocess.CompletedProcess([], 1, stdout=b"private-output", stderr=b"private-error")
        with patch.object(subprocess, "run", return_value=result):
            with self.assertRaises(local.SetupError) as error:
                local.run(["docker"], "検査")
        self.assertNotIn("private", str(error.exception))

    def test_existing_container_must_match_before_sql(self):
        valid = ["mhw-dev", str(ROOT), "expected", "mhw-dev_database", "", "volume:mhw-dev_mysql_data"]
        for index, wrong in enumerate(("other", "elsewhere", "older", "shared", "published", "tmpfs:")):
            fields = valid.copy()
            fields[index] = wrong
            with self.subTest(index=index), patch.object(local, "run", return_value="|".join(fields).encode()), \
                    patch.object(local.Environment, "compose", side_effect=[b"a" * 12, b"expected"]), \
                    patch.object(local.Environment, "sql") as sql:
                with self.assertRaises(local.SetupError):
                    self.dev.identify()
                sql.assert_not_called()

    def test_smoke_refuses_shared_server_before_write(self):
        dev, test = Mock(), Mock()
        dev.identify.return_value = test.start.return_value = "same-server"
        with redirect_stdout(io.StringIO()), self.assertRaises(local.SetupError):
            local.smoke(dev, test)
        test.sql.assert_not_called()
        dev.sql.assert_not_called()

    def test_smoke_detects_leak_and_never_writes_to_development(self):
        dev, test = Mock(), Mock()
        dev.sql.return_value = "1"
        test.sql.return_value = "1"
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(local.SetupError, "分離"):
            local.smoke(dev, test)
        self.assertEqual(dev.sql.call_count, 1)
        self.assertTrue(dev.sql.call_args.args[0].startswith("SELECT COUNT(*)"))


if __name__ == "__main__":
    unittest.main()
