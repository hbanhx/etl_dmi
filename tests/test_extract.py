import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from extract.extract import (
    BASE_URL,
    get_datetime_filter,
    get_observations,
    get_query,
    get_raw_data,
    get_results,
    get_stations,
)


'''
From root folder run in terminal: 
    python -m unittest discover -v

All tests mock requests.get and tenacity's sleep, so they run without network
and without waiting for the retries.
'''

REQUESTS_GET = "extract.extract.requests.get"
TENACITY_SLEEP = "tenacity.nap.time.sleep"
STATION_SERVICE = "/v2/metObs/collections/station/items"
OBSERVATION_SERVICE = "/v2/metObs/collections/observation/items"


class FixedDatetime(datetime):
    """datetime.now() always returns 2026-10-16 12:34:56 (UTC)."""

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 10, 16, 12, 34, 56, 789000, tzinfo=tz)


def ok_response(payload):
    response = MagicMock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


def error_response(status_code):
    response = MagicMock()
    response.status_code = status_code
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        str(status_code), response=response
    )
    return response


def page(n_features, next_href=None):
    """A minimal DMI featureCollection with n features and an optional next link."""
    links = [{"rel": "self", "href": "https://example.test/self"}]
    if next_href:
        links.append({"rel": "next", "href": next_href})
    return {
        "numberReturned": n_features,
        "features": [{"id": f"f{i}"} for i in range(n_features)],
        "links": links,
    }


class RetryTestCase(unittest.TestCase):
    """Base class: replaces tenacity's sleep, so retries do not wait."""

    def setUp(self):
        patcher = patch(TENACITY_SLEEP)
        self.mock_sleep = patcher.start()
        self.addCleanup(patcher.stop)


class TestDatetimeFilter(unittest.TestCase):

    @patch("extract.extract.datetime", FixedDatetime)
    def test_default_window_is_last_3_whole_hours(self):
        # Now is 12:34. The window is 09:00:00 to 11:59:59 (the current hour is not included).
        self.assertEqual(get_datetime_filter(), "2026-10-16T09:00:00Z/2026-10-16T11:59:59Z")

    @patch("extract.extract.datetime", FixedDatetime)
    def test_custom_lookback(self):
        self.assertEqual(get_datetime_filter(lookback_hours=6), "2026-10-16T06:00:00Z/2026-10-16T11:59:59Z")

    @patch("extract.extract.datetime", FixedDatetime)
    def test_window_crosses_midnight(self):
        self.assertEqual(get_datetime_filter(lookback_hours=13), "2026-10-15T23:00:00Z/2026-10-16T11:59:59Z")


class TestGetQuery(RetryTestCase):

    @patch(REQUESTS_GET)
    def test_returns_json_and_uses_timeout(self, mock_get):
        mock_get.return_value = ok_response({"features": []})
        params = {"stationId": "06070"}

        result = get_query("https://example.test/items", params=params)

        self.assertEqual(result, {"features": []})
        mock_get.assert_called_once_with("https://example.test/items", params=params, timeout=60)
        self.mock_sleep.assert_not_called()

    @patch(REQUESTS_GET)
    def test_server_error_is_retried_then_succeeds(self, mock_get):
        mock_get.side_effect = [error_response(503), error_response(500), ok_response({"ok": True})]

        result = get_query("https://example.test/items")

        self.assertEqual(result, {"ok": True})
        self.assertEqual(mock_get.call_count, 3)
        self.assertEqual(self.mock_sleep.call_count, 2)

    @patch(REQUESTS_GET)
    def test_connection_error_is_retried(self, mock_get):
        mock_get.side_effect = [requests.exceptions.ConnectionError("down"), ok_response({"ok": True})]

        self.assertEqual(get_query("https://example.test/items"), {"ok": True})
        self.assertEqual(mock_get.call_count, 2)

    @patch(REQUESTS_GET)
    def test_gives_up_after_5_attempts_and_raises_original_error(self, mock_get):
        mock_get.return_value = error_response(500)

        with self.assertRaises(requests.exceptions.HTTPError):
            get_query("https://example.test/items")

        self.assertEqual(mock_get.call_count, 5)
        # Exponential backoff between the 5 attempts (minimum 2 seconds): 2, 2, 4, 8
        self.assertEqual([c.args[0] for c in self.mock_sleep.call_args_list], [2, 2, 4, 8])

    @patch(REQUESTS_GET)
    def test_http_error_message_contains_status_code(self, mock_get):
        mock_get.return_value = error_response(404)

        with self.assertRaises(requests.exceptions.HTTPError) as ctx:
            get_query("https://example.test/invalid")

        self.assertIn("404", str(ctx.exception))

    @patch(REQUESTS_GET)
    def test_every_attempt_is_logged_with_the_url(self, mock_get):
        mock_get.side_effect = [error_response(503), ok_response({"ok": True})]

        with self.assertLogs(level="INFO") as logs:
            get_query("https://example.test/items")

        self.assertEqual(sum("https://example.test/items" in line for line in logs.output), 2)


class TestGetResults(RetryTestCase):

    @patch(REQUESTS_GET)
    def test_single_page(self, mock_get):
        mock_get.return_value = ok_response(page(2))

        result = get_results(STATION_SERVICE, {"stationId": "06070"})

        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0]["features"]), 2)
        mock_get.assert_called_once_with(
            f"{BASE_URL}{STATION_SERVICE}", params={"stationId": "06070"}, timeout=60
        )

    @patch(REQUESTS_GET)
    def test_no_params(self, mock_get):
        mock_get.return_value = ok_response(page(1))

        get_results(STATION_SERVICE)

        self.assertIsNone(mock_get.call_args.kwargs["params"])

    @patch(REQUESTS_GET)
    def test_follows_next_links_and_resets_params(self, mock_get):
        mock_get.side_effect = [
            ok_response(page(5000, next_href="https://example.test/p2")),
            ok_response(page(5000, next_href="https://example.test/p3")),
            ok_response(page(2000)),
        ]

        result = get_results(OBSERVATION_SERVICE, {"limit": 5000})

        self.assertEqual(len(result), 3)
        self.assertEqual(sum(len(p["features"]) for p in result), 12000)
        first, second, third = mock_get.call_args_list
        self.assertEqual(first.args[0], f"{BASE_URL}{OBSERVATION_SERVICE}")
        self.assertEqual(first.kwargs["params"], {"limit": 5000})
        self.assertEqual(second.args[0], "https://example.test/p2")
        self.assertIsNone(second.kwargs["params"])   # next url already contains the params
        self.assertEqual(third.args[0], "https://example.test/p3")
        self.assertIsNone(third.kwargs["params"])

    @patch(REQUESTS_GET)
    def test_logs_total_features_and_pages(self, mock_get):
        mock_get.side_effect = [
            ok_response(page(5000, next_href="https://example.test/p2")),
            ok_response(page(2000)),
        ]

        with self.assertLogs(level="INFO") as logs:
            get_results(OBSERVATION_SERVICE)

        self.assertTrue(any("7000 features in 2 page(s)" in line for line in logs.output))

    @patch(REQUESTS_GET)
    def test_failing_page_raises_and_returns_no_partial_result(self, mock_get):
        # Page 1 is fine, page 2 fails on all 5 attempts: the whole call fails.
        mock_get.side_effect = [ok_response(page(5000, next_href="https://example.test/p2"))] + [
            error_response(503) for _ in range(5)
        ]

        with self.assertRaises(requests.exceptions.HTTPError):
            get_results(OBSERVATION_SERVICE)

        self.assertEqual(mock_get.call_count, 6)

    @patch(REQUESTS_GET)
    def test_page_two_is_retried_without_refetching_page_one(self, mock_get):
        mock_get.side_effect = [
            ok_response(page(5000, next_href="https://example.test/p2")),
            error_response(503),
            ok_response(page(2000)),
        ]

        result = get_results(OBSERVATION_SERVICE)

        self.assertEqual(sum(len(p["features"]) for p in result), 7000)
        urls = [c.args[0] for c in mock_get.call_args_list]
        self.assertEqual(urls, [
            f"{BASE_URL}{OBSERVATION_SERVICE}", "https://example.test/p2", "https://example.test/p2",
        ])


class TestApiServices(unittest.TestCase):

    @patch("extract.extract.get_results")
    def test_get_stations_calls_station_service(self, mock_results):
        mock_results.return_value = [page(1)]

        result = get_stations()

        self.assertEqual(result, mock_results.return_value)
        self.assertEqual(mock_results.call_args.kwargs["api_service"], STATION_SERVICE)

    @patch("extract.extract.get_datetime_filter", return_value="START/END")
    @patch("extract.extract.get_results")
    def test_get_observations_uses_the_rolling_3_hour_window(self, mock_results, mock_filter):
        mock_results.return_value = [page(3)]

        result = get_observations()

        self.assertEqual(result, mock_results.return_value)
        mock_filter.assert_called_once_with(lookback_hours=3)
        kwargs = mock_results.call_args.kwargs
        self.assertEqual(kwargs["api_service"], OBSERVATION_SERVICE)
        self.assertEqual(kwargs["params"], {"datetime": "START/END", "limit": 100000})

    @patch("extract.extract.get_observations")
    @patch("extract.extract.get_stations")
    def test_get_raw_data_returns_stations_and_observations(self, mock_stations, mock_observations):
        mock_stations.return_value = [page(1)]
        mock_observations.return_value = [page(2)]

        stations, observations = get_raw_data()

        self.assertEqual(stations, mock_stations.return_value)
        self.assertEqual(observations, mock_observations.return_value)


if __name__ == "__main__":
    unittest.main()