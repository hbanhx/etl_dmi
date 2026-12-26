import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from database import setup_database

'''
From root folder run in terminal: 
    python -m unittest discover -v

The database is mocked, so no PostgreSQL is needed to run these tests.
'''


class TestSetupDatabase(unittest.TestCase):

    @patch("database.setup_database.connection_string", return_value="fake-connection")
    @patch("database.setup_database.psycopg.connect")
    def test_create_db_schema_runs_schema_script_and_commits(self, mock_connect, _):
        conn = mock_connect.return_value.__enter__.return_value
        cur = conn.cursor.return_value.__enter__.return_value

        setup_database.create_db_schema()

        mock_connect.assert_called_once_with("fake-connection")
        cur.execute.assert_called_once()
        sql = cur.execute.call_args.args[0]
        self.assertIn("CREATE SCHEMA IF NOT EXISTS dmi", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS dmi.stations", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS dmi.observations", sql)
        self.assertIn("REFERENCES dmi.stations(station_id)", sql)
        self.assertIn("feature_id VARCHAR(100) UNIQUE", sql)
        conn.commit.assert_called_once()

    @patch("database.setup_database.psycopg.connect")
    def test_importing_the_module_does_not_touch_the_database(self, mock_connect):
        import importlib
        importlib.reload(setup_database)

        mock_connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()