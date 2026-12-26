import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from database.connection import connection_string

'''
From root folder run in terminal: 
    python -m unittest discover -v

'''

CONFIG_TEXT = (
    "db_config:\n"
    "  name: dmi_db\n"
    "  user: postgres\n"
    "  password: secret\n"
    "  host: localhost\n"
    "  port: 5433\n"
)


class TestConnectionString(unittest.TestCase):

    def run_with_config(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.yaml"
            config.write_text(text, encoding="utf-8")
            with patch("database.connection.CONFIG_PATH", config):
                return connection_string()

    def test_reads_db_config_from_yaml(self):
        self.assertEqual(
            self.run_with_config(CONFIG_TEXT),
            "dbname=dmi_db user=postgres password=secret host=localhost port=5433",
        )

    def test_numeric_values_in_yaml_are_written_as_text(self):
        text = CONFIG_TEXT.replace("password: secret", "password: 1234")

        self.assertIn("password=1234 ", self.run_with_config(text))

    def test_missing_config_file_raises(self):
        with patch("database.connection.CONFIG_PATH", Path("does-not-exist.yaml")):
            with self.assertRaises(FileNotFoundError):
                connection_string()

    def test_missing_db_config_key_raises(self):
        with self.assertRaises(KeyError):
            self.run_with_config("other: 1\n")


if __name__ == "__main__":
    unittest.main()