import logging
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

'''
From root folder run in terminal: 
    python -m unittest discover -v

main.py runs the ETL under "if __name__ == '__main__'", so it is executed with runpy.
extract, transform and load are mocked. The tests check the exit code, which is what a
scheduler reads, and that the error ends up in the log file.
'''

MAIN = Path(__file__).resolve().parents[1] / "src" / "main.py"


class TestMain(unittest.TestCase):

    def setUp(self):
        # main.py calls logging.basicConfig(), which does nothing if the root logger already
        # has handlers (for example from earlier tests). Start from a clean root logger.
        root = logging.getLogger()
        old_handlers, old_level = list(root.handlers), root.level
        for handler in old_handlers:
            root.removeHandler(handler)
        self.addCleanup(self._restore_logging, old_handlers, old_level)

        # main.py writes logs/file.log in the current folder: use a temporary folder
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        old_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, old_cwd)

    @staticmethod
    def _restore_logging(old_handlers, old_level):
        root = logging.getLogger()
        for handler in list(root.handlers):
            handler.close()
            root.removeHandler(handler)
        for handler in old_handlers:
            root.addHandler(handler)
        root.setLevel(old_level)

    @staticmethod
    def _log_text():
        for handler in logging.getLogger().handlers:
            handler.flush()
        return (Path("logs") / "file.log").read_text(encoding="utf-8")

    @patch("load.load.load_db")
    @patch("transform.transform.transform")
    @patch("extract.extract.get_raw_data")
    def test_success_runs_all_steps_and_does_not_exit_with_error(self, mock_extract, mock_transform, mock_load):
        mock_extract.return_value = (["stations"], ["observations"])
        mock_transform.return_value = {"stations": 1, "observations": 2}

        runpy.run_path(str(MAIN), run_name="__main__")     # no SystemExit means exit code 0

        mock_transform.assert_called_once_with(["stations"], ["observations"])
        mock_load.assert_called_once_with({"stations": 1, "observations": 2})
        self.assertIn("ETL process finished", self._log_text())

    @patch("load.load.load_db")
    @patch("transform.transform.transform")
    @patch("extract.extract.get_raw_data")
    def test_extract_failure_exits_with_1_and_skips_transform_and_load(self, mock_extract, mock_transform, mock_load):
        mock_extract.side_effect = RuntimeError("api down")

        with self.assertRaises(SystemExit) as ctx:
            runpy.run_path(str(MAIN), run_name="__main__")

        self.assertEqual(ctx.exception.code, 1)
        mock_transform.assert_not_called()
        mock_load.assert_not_called()

    @patch("load.load.load_db")
    @patch("transform.transform.transform")
    @patch("extract.extract.get_raw_data")
    def test_load_failure_exits_with_1_and_logs_error_and_traceback(self, mock_extract, mock_transform, mock_load):
        mock_extract.return_value = ([], [])
        mock_load.side_effect = RuntimeError("database down")

        with self.assertRaises(SystemExit) as ctx:
            runpy.run_path(str(MAIN), run_name="__main__")

        self.assertEqual(ctx.exception.code, 1)
        log_text = self._log_text()
        self.assertIn("ETL failed", log_text)
        self.assertIn("Traceback", log_text)
        self.assertIn("database down", log_text)

    @patch("load.load.load_db")
    @patch("transform.transform.transform")
    @patch("extract.extract.get_raw_data")
    def test_log_file_is_appended_not_overwritten(self, mock_extract, mock_transform, mock_load):
        mock_extract.return_value = ([], [])
        Path("logs").mkdir()
        (Path("logs") / "file.log").write_text("previous run\n", encoding="utf-8")

        runpy.run_path(str(MAIN), run_name="__main__")

        log_text = self._log_text()
        self.assertTrue(log_text.startswith("previous run"))
        self.assertIn("Starting ETL", log_text)


if __name__ == "__main__":
    unittest.main()