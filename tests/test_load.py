import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from load.load import load_db

'''
From root folder run in terminal: 
    python -m unittest discover -v

The database is mocked, so no PostgreSQL is needed to run these tests.
'''

CONNECT = "load.load.psycopg.connect"
CONNECTION_STRING = "load.load.connection_string"


def cleaned_dfs():
    return {
        "stations": pd.DataFrame({
            "id": ["f1", "f2"],
            "stationId": ["06070", "06108"],
            "name": ["Århus Lufthavn", "Station B"],
            "validTo": [None, None],
        }),
        "observations": pd.DataFrame({
            "id": ["o1", "o2", "o3"],
            "parameterId": ["temp_dry", "temp_dry", "humidity"],
            "stationId": ["06070", "06070", "06108"],
            "value": [12.3, 12.4, 80.0],
            "observed": ["2026-10-16T10:00:00Z", "2026-10-16T10:10:00Z", "2026-10-16T10:00:00Z"],
        }),
    }


def mock_database(mock_connect, rowcounts):
    """Wire up connect() -> conn -> cursor() and let each executemany set rowcount from the list."""
    conn = mock_connect.return_value.__enter__.return_value
    cur = conn.cursor.return_value.__enter__.return_value
    counts = iter(rowcounts)
    cur.executemany.side_effect = lambda sql, rows: setattr(cur, "rowcount", next(counts))
    mock_connect.return_value.__exit__.return_value = False   # do not swallow exceptions
    return cur


@patch(CONNECTION_STRING, return_value="fake-connection")
@patch(CONNECT)
class TestLoadDb(unittest.TestCase):

    def test_inserts_stations_then_observations_in_column_order(self, mock_connect, _):
        cur = mock_database(mock_connect, [2, 3])

        load_db(cleaned_dfs())

        station_call, observation_call = cur.executemany.call_args_list
        station_sql, station_rows = station_call.args
        observation_sql, observation_rows = observation_call.args

        self.assertIn("INSERT INTO dmi.stations (station_id, name, feature_id)", station_sql)
        self.assertIn("ON CONFLICT (feature_id) DO NOTHING", station_sql)
        self.assertEqual(station_rows, [
            ("06070", "Århus Lufthavn", "f1"),
            ("06108", "Station B", "f2"),
        ])

        self.assertIn("INSERT INTO dmi.observations (station_id, feature_id, parameter_id, observed, value)", observation_sql)
        self.assertIn("ON CONFLICT (feature_id) DO NOTHING", observation_sql)
        self.assertEqual(observation_rows, [
            ("06070", "o1", "temp_dry", "2026-10-16T10:00:00Z", 12.3),
            ("06070", "o2", "temp_dry", "2026-10-16T10:10:00Z", 12.4),
            ("06108", "o3", "humidity", "2026-10-16T10:00:00Z", 80.0),
        ])

    def test_uses_one_connection_and_leaves_the_with_block_without_error(self, mock_connect, _):
        mock_database(mock_connect, [2, 3])

        load_db(cleaned_dfs())

        mock_connect.assert_called_once_with("fake-connection")
        # No error: the with-block is left with (None, None, None), so psycopg commits and closes.
        mock_connect.return_value.__exit__.assert_called_once_with(None, None, None)

    def test_logs_inserted_and_skipped(self, mock_connect, _):
        mock_database(mock_connect, [1, 2])     # 1 of 2 stations and 2 of 3 observations are new

        with self.assertLogs(level="INFO") as logs:
            load_db(cleaned_dfs())

        self.assertIn("INFO:root:Stations: inserted=1, skipped=1", logs.output)
        self.assertIn("INFO:root:Observations: inserted=2, skipped=1", logs.output)

    def test_database_error_is_raised_and_the_with_block_sees_it(self, mock_connect, _):
        cur = mock_database(mock_connect, [2, 3])
        cur.executemany.side_effect = RuntimeError("database down")

        with self.assertRaises(RuntimeError):
            load_db(cleaned_dfs())

        # The exception reaches the with-block, so psycopg rolls back instead of committing.
        exit_args = mock_connect.return_value.__exit__.call_args.args
        self.assertIs(exit_args[0], RuntimeError)

    def test_empty_dataframes_load_nothing_and_do_not_fail(self, mock_connect, _):
        # Documents the current behaviour: an empty extract is NOT an error in load_db.
        cur = mock_database(mock_connect, [0, 0])

        load_db({"stations": pd.DataFrame(), "observations": pd.DataFrame()})

        self.assertEqual([c.args[1] for c in cur.executemany.call_args_list], [[], []])


if __name__ == "__main__":
    unittest.main()