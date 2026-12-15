"""Local environment regression tests. No DB, real env file or secret is used."""

from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("local_env", ROOT / "scripts/local_env.py")
local = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)


def load_script(name):
    module_spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


with patch.dict(sys.modules, {"local_env": local}):
    app_db = sys.modules["app_db"] = load_script("app_db")
    account = sys.modules["account"] = load_script("account")
    auth = sys.modules["verify_auth"] = load_script("verify_auth")
    verify_db = sys.modules["verify_db"] = load_script("verify_db")
    recipes = load_script("verify_recipes")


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
            "APP_ORIGIN": self.dev.settings["APP_ORIGIN"],
            "API_PASSWORD_FILE": self.dev.settings["API_PASSWORD_FILE"],
            "MIGRATE_PASSWORD_FILE": self.dev.settings["MIGRATE_PASSWORD_FILE"],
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
                patch.object(Path, "is_file", return_value=True), patch.object(Path, "is_symlink", return_value=False), \
                patch.object(Path, "stat", return_value=Mock(st_nlink=1)), \
                patch.object(Path, "read_text", return_value=settings_text(self.dev.settings)), \
                patch.object(local, "create") as create, patch.object(local, "run") as generate:
            self.dev.init()
            create.assert_not_called()
            generate.assert_not_called()

    def test_compose_files_and_isolation(self):
        # Render the actual YAML with dummy paths. No daemon, containers or local env files.
        with patch.object(local.Environment, "env_file", Path(os.devnull)):
            self.dev.check_compose()
            self.test.check_compose()
            config = json.loads(self.test.compose("--profile", "tools", "config", "--format", "json", label="test"))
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

    def test_memory_limits_are_isolated_to_test_databases(self):
        with patch.object(local.Environment, "env_file", Path(os.devnull)):
            dev, test = [json.loads(env.compose("config", "--format", "json", label="test"))["services"]["db"]
                         for env in (self.dev, self.test)]
        self.assertNotIn("mem_limit", dev)
        self.assertEqual(int(test["mem_limit"]), 512 * 1024 * 1024)
        self.assertTrue(set(dev["command"]).issubset(test["command"]))
        for option in ("--innodb-buffer-pool-size=32M", "--innodb-log-buffer-size=8M",
                       "--innodb-redo-log-capacity=16M"):
            self.assertIn(option, test["command"])
            self.assertNotIn(option, dev["command"])

    def test_account_input_is_sent_by_pipe(self):
        with patch.object(local.Environment, "compose", return_value=b"") as compose:
            account.manage(self.test, "create", " 試験 ", " 仮入力 ")
            args, kwargs = compose.call_args
            self.assertEqual(args, ("run", "--rm", "--no-deps", "-T", "account", "create"))
            self.assertEqual(json.loads(kwargs["data"]), {"loginId": " 試験 ", "password": " 仮入力 "})
            compose.reset_mock()
            for action, login, password in [("revoke-all", "", ""), ("create", "x" * 65, "x"),
                                            ("create", "x", ""), ("unknown", "x", "")]:
                with self.assertRaises(local.SetupError):
                    account.manage(self.test, action, login, password)
            compose.assert_not_called()

    def test_auth_checks_require_a_fresh_test_database(self):
        with patch.object(local.Environment, "identify") as identify, patch.object(local.Environment, "compose") as compose:
            with self.assertRaises(local.SetupError):
                auth.check_auth(self.dev)
            identify.assert_not_called()
            with patch.object(local.Environment, "sql", return_value="1"):
                with self.assertRaises(local.SetupError):
                    auth.check_auth(self.test)
            compose.assert_not_called()

    def test_auth_run_reports_development_db_interruption(self):
        test = Mock()
        test.name = "test"
        test.compose.return_value = b""
        test.identify.return_value = test.start.return_value
        for after in (None, ("dev", b"later")):
            with patch.object(auth, "environments", return_value=(self.dev, test)), \
                    patch.object(auth, "dev_db_state", side_effect=[("dev", b"earlier"), after]), \
                    patch.multiple(auth, initialize=Mock(), verify_initial=Mock(), check_privileges=Mock(),
                                   start_app=Mock(), check_auth=Mock()), redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(local.SetupError, "開発DBの停止"):
                    auth.main()

    def test_auth_grants_require_expected_tables_version_and_role(self):
        env = Mock(settings=self.test.settings)
        fresh = app_db.TABLES | {"schema_migrations"}
        for tables, version, role in [(set(), "2\t0", "1"), (fresh, "2\t1", "1"), (fresh, "2\t0", "0")]:
            env.sql.reset_mock()
            env.sql.return_value = role
            with patch.object(app_db, "tables", return_value=tables), patch.object(app_db, "version", return_value=version):
                with self.assertRaises(local.SetupError):
                    app_db.enable_auth(env)
            self.assertTrue(all("GRANT" not in call.args[0] for call in env.sql.call_args_list))
        env.sql.return_value = "1"
        with patch.object(app_db, "tables", return_value=fresh), patch.object(app_db, "version", return_value="2\t0"), \
                redirect_stdout(io.StringIO()):
            app_db.enable_auth(env)
        self.assertEqual(env.sql.call_args.args[0], "GRANT SELECT ON `mhw_test`.`users` TO 'mhw_test_api'@'%'; "
                         "GRANT SELECT, INSERT, DELETE ON `mhw_test`.`sessions` TO 'mhw_test_api'@'%';")

    def test_recipe_checks_reject_development_or_existing_environment(self):
        with self.assertRaises(local.SetupError):
            recipes.TestClient(self.dev)
        with self.assertRaises(local.SetupError):
            verify_db.restart_test_api(self.dev)
        for name in ("test", "development"):
            test = Mock()
            test.name = name
            test.compose.return_value = b"existing"
            with patch.object(recipes, "environments", return_value=(self.dev, test)), patch.object(sys, "argv", ["test"]):
                with self.assertRaisesRegex(local.SetupError, "新規の試験環境"):
                    recipes.main()
                test.start.assert_not_called()

    def test_recipe_memory_and_development_db_guards(self):
        test = Mock()
        test.name = "test"
        test.compose.side_effect = [b"", b'{"services":{"db":{"image":"local-db"}}}']
        with patch.object(recipes, "environments", return_value=(self.dev, test)), \
                patch.object(recipes, "dev_db_state", side_effect=[("dev", b"earlier"), ("dev", b"later")]), \
                patch.object(recipes, "run", return_value=b"MemAvailable: 1500000 kB"), \
                patch.object(sys, "argv", ["test"]), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(local.SetupError, "開発DBの稼働状態") as result:
                recipes.main()
            self.assertIn("空きメモリ", str(result.exception.__context__))
            test.start.assert_not_called()

    def test_recipe_rights_are_table_specific_and_only_on_clean_v2(self):
        env = Mock(settings=self.test.settings)
        env.sql.return_value = "1"
        with patch.object(app_db, "tables", return_value=app_db.TABLES | {"schema_migrations"}), \
                patch.object(app_db, "version", return_value="2\t1") as version, redirect_stdout(io.StringIO()):
            with self.assertRaises(local.SetupError):
                app_db.enable_recipes(env)
            env.sql.assert_not_called()
            version.return_value = "2\t0"
            app_db.enable_recipes(env)
        sql = env.sql.call_args.args[0]
        self.assertEqual(sql.count("GRANT "), 6)
        self.assertIn("GRANT SELECT, INSERT, UPDATE, DELETE ON `mhw_test`.`material_sources`", sql)
        self.assertIn("GRANT SELECT, INSERT, DELETE ON `mhw_test`.`materials`", sql)
        self.assertNotIn(".*", sql)
        self.assertNotIn("mhw_dev", sql)

    def test_only_complete_stage_one_settings_can_be_upgraded(self):
        settings = self.dev.settings
        legacy = {k: v for k, v in settings.items() if k not in local.APP_FIELDS}
        self.assertTrue(self.dev.validate_settings(settings_text(legacy), allow_legacy=True))
        self.assertFalse(self.dev.validate_settings(settings_text(settings), allow_legacy=True))
        for key in local.APP_FIELDS:
            partial = {**legacy, key: settings[key]}
            with self.subTest(key=key), self.assertRaises(local.SetupError):
                self.dev.validate_settings(settings_text(partial), allow_legacy=True)
        with self.assertRaises(local.SetupError):
            self.dev.validate_settings(settings_text(legacy))

    def test_application_boundaries(self):
        with patch.object(local.Environment, "env_file", Path(os.devnull)):
            cfg = json.loads(self.test.compose("--profile", "tools", "config", "--format", "json", label="test"))
        services = cfg["services"]
        for name, change in (
            ("frontend", {"environment": {"DB_NAME": "unexpected"}}),
            ("frontend", {"networks": {"web": {}, "database": {}}}),
            ("api", {"secrets": services["migrate"]["secrets"]}),
            ("api", {"ports": [{"published": "8080"}]}),
            ("migrate", {"environment": services["api"]["environment"]}),
            ("account", {"environment": services["api"]["environment"]}),
            ("account", {"networks": {"web": {}, "database": {}}}),
            ("account", {"profiles": []}),
            ("account", {"build": services["migrate"]["build"]}),
            ("nginx", {"ports": [{"published": "8443"}]}),
            ("nginx", {"secrets": services["db"]["secrets"]}),
        ):
            with self.subTest(service=name, fields=list(change)), patch.dict(services[name], change):
                with self.assertRaises(local.SetupError):
                    self.test.check_app(cfg)

    def test_no_cross_role_secret_reuse(self):
        with patch.object(local.Environment, "validate",
                          side_effect=[({b"a", b"b", b"c"}, b"x"), ({b"d", b"a", b"e"}, b"y")]):
            with self.assertRaisesRegex(local.SetupError, "共有"):
                local.check(self.dev, self.test)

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
