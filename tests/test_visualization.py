import sys
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

import plotly.graph_objects as go

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from visualization import plot_obs_06070_16102026 as plot

'''
From root folder run in terminal: 
    python -m unittest discover -v

The database is mocked and the figure is not opened (Figure.show is patched).
'''

UTC = timezone.utc


def database_rows():
    # 16 October 2026 is summer time in Denmark (UTC+2): 08:00 UTC is 10:00 local time.
    return [
        {"station_id": "06070", "name": "Århus Lufthavn", "observed": datetime(2026, 10, 16, 8, 0, tzinfo=UTC), "value": 10.0},
        {"station_id": "06070", "name": "Århus Lufthavn", "observed": datetime(2026, 10, 16, 8, 30, tzinfo=UTC), "value": 12.0},
        {"station_id": "06070", "name": "Århus Lufthavn", "observed": datetime(2026, 10, 16, 9, 0, tzinfo=UTC), "value": 14.0},
        {"station_id": "06070", "name": "Århus Lufthavn", "observed": datetime(2026, 10, 16, 9, 30, tzinfo=UTC), "value": None},
    ]


def mock_database(mock_connect, rows):
    conn = mock_connect.return_value.__enter__.return_value
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchall.return_value = rows
    return cur


@patch("visualization.plot_obs_06070_16102026.connection_string", return_value="fake-connection")
@patch("visualization.plot_obs_06070_16102026.psycopg.connect")
class TestPlotMain(unittest.TestCase):

    def test_queries_the_station_and_parameter_for_the_local_day_in_utc(self, mock_connect, _):
        cur = mock_database(mock_connect, database_rows())

        with patch.object(go.Figure, "show", autospec=True):
            plot.main()

        parameters = cur.execute.call_args.args[1]
        self.assertEqual(parameters[0], "06070")
        self.assertEqual(parameters[1], "temp_dry")
        self.assertEqual(parameters[2], datetime(2026, 10, 15, 22, 0, tzinfo=UTC))   # 16/10 00:00 local
        self.assertEqual(parameters[3], datetime(2026, 10, 16, 23, 0, tzinfo=UTC))   # 17/10 01:00 local

    def test_builds_hourly_min_max_mean_and_shows_the_figure(self, mock_connect, _):
        mock_database(mock_connect, database_rows())

        with patch.object(go.Figure, "show", autospec=True) as show:
            plot.main()

        show.assert_called_once()
        figure = show.call_args.args[0]
        traces = {trace.name: list(trace.y) for trace in figure.data}
        # 10:00-10:59 local holds 10 and 12, 11:00-11:59 holds 14 (the missing value is dropped)
        self.assertEqual(traces, {
            "Minimum": [10.0, 14.0],
            "Maximum": [12.0, 14.0],
            "Mean": [11.0, 14.0],
        })

    def test_period_over_several_days_runs(self, mock_connect, _):
        mock_database(mock_connect, database_rows())

        with patch.object(plot, "END_DATE", date(2026, 10, 17)):
            with patch.object(go.Figure, "show", autospec=True) as show:
                plot.main()

        show.assert_called_once()

    def test_no_rows_prints_a_message_and_shows_nothing(self, mock_connect, _):
        mock_database(mock_connect, [])

        with patch.object(go.Figure, "show", autospec=True) as show:
            with patch("builtins.print") as mock_print:
                result = plot.main()

        self.assertIsNone(result)
        show.assert_not_called()
        mock_print.assert_called_once_with("No observations found.")


class TestFormatDate(unittest.TestCase):

    def test_format_date(self):
        self.assertEqual(plot.format_date(date(2026, 10, 16)), "16 October 2026")
        self.assertEqual(plot.format_date(date(2026, 1, 1)), "1 January 2026")
        self.assertEqual(plot.format_date(date(2026, 12, 31)), "31 December 2026")


if __name__ == "__main__":
    unittest.main()