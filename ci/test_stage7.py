"""Check the stage 7 decision rules without a browser or a Docker daemon."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from local_env import SetupError
from stage7_performance import restore_fixture, seed, summarize
import verify_stage7


class MeasurementTests(unittest.TestCase):
    def test_inclusive_deadlines_and_minimum_hits(self):
        for n in range(1, 11):
            limit = 1000 if n <= 5 else 2000
            with self.subTest(n=n), redirect_stdout(StringIO()):
                self.assertTrue(summarize(n, [limit] * 19 + [limit + 0.01]))
                self.assertFalse(summarize(n, [limit] * 18 + [limit + 0.01] * 2))

    def test_failures_stay_in_denominator(self):
        with redirect_stdout(StringIO()) as output:
            self.assertTrue(summarize(1, [10] * 19 + ["timeout"]))
            self.assertFalse(summarize(1, [10] * 18 + ["error", "timeout"]))
            self.assertFalse(summarize(1, ["error"] * 20))
        self.assertIn("19/20 (95%)", output.getvalue())
        self.assertIn("18/20 (90%) 中央値 10.00 ms 最大 10.00 ms エラー 1 時間切れ 1", output.getvalue())

    def test_invalid_measurements_do_not_pass_as_slow_samples(self):
        for extra in ([], [1, 1], [True], [-1], [0], [float("inf")], [float("nan")], ["bad"]):
            with self.subTest(extra=extra), self.assertRaises(SetupError):
                summarize(1, [50] * 19 + extra)


class IsolationTests(unittest.TestCase):
    def test_no_development_writes(self):
        dev = Mock()
        dev.name = "development"
        with self.assertRaises(SetupError):
            seed(dev)
        with self.assertRaises(SetupError):
            restore_fixture(dev, 1, 2)
        with patch.object(verify_stage7, "environments", return_value=(dev, dev)):
            with self.assertRaises(SetupError), verify_stage7.isolated("検査"):
                self.fail("開発用の環境を受け入れました。")
        dev.compose.assert_not_called()
        dev.sql.assert_not_called()

    def test_existing_project_is_not_cleaned(self):
        test = Mock(project="mhw-test-123456789abc")
        test.name = "test"
        test.compose.return_value = b"existing"
        with patch.object(verify_stage7, "environments", return_value=(Mock(), test)):
            with self.assertRaises(SetupError), verify_stage7.isolated("検査"):
                self.fail("既存の環境を受け入れました。")
        self.assertEqual(test.compose.call_count, 1)
        self.assertEqual(test.compose.call_args.args[0], "ps")

    def test_only_exact_project_tags(self):
        project = "mhw-test-123456789abc"
        tags = [f"{project}-api:latest", "mhw-dev-api:latest", "mhw-recipe-browser:local",
                f"{project}-api:previous", f"{project}d-api:latest", f"{project}-foreign:latest"]
        with patch.object(verify_stage7, "run", return_value="\n".join(tags).encode()):
            self.assertEqual(verify_stage7.local_images(project), [tags[0]])


if __name__ == "__main__":
    unittest.main()
