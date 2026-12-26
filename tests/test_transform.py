import sys
import unittest
from pathlib import Path

import pandas as pd

# main.py imports the modules as "extract.extract", "load.load" and so on (run from src).
# Make the tests import them the same way.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from transform.transform import transform, transform_observations, transform_stations

'''
From root folder run in terminal: 
    python -m unittest discover -v

'''


def station_feature(feature_id, station_id, name, valid_to=None):
    return {"id": feature_id, "properties": {"stationId": station_id, "name": name, "validTo": valid_to}}


def observation_feature(feature_id, station_id, parameter_id, value, observed):
    return {
        "id": feature_id,
        "properties": {
            "stationId": station_id,
            "parameterId": parameter_id,
            "value": value,
            "observed": observed,
        },
    }


class TestTransformStations(unittest.TestCase):

    def test_keeps_only_active_stations(self):
        collections = [{"features": [
            station_feature("a1", "06070", "Århus Lufthavn"),
            station_feature("a2", "06071", "Closed station", valid_to="2020-01-01T00:00:00Z"),
        ]}]

        df = transform_stations(collections)

        self.assertEqual(list(df["stationId"]), ["06070"])

    def test_columns_and_values(self):
        df = transform_stations([{"features": [station_feature("a1", "06070", "Århus Lufthavn")]}])

        self.assertEqual(list(df.columns), ["id", "stationId", "name", "validTo"])
        self.assertEqual(df.loc[0, "id"], "a1")
        self.assertEqual(df.loc[0, "stationId"], "06070")
        self.assertEqual(df.loc[0, "name"], "Århus Lufthavn")

    def test_station_without_validto_key_is_active(self):
        feature = {"id": "a1", "properties": {"stationId": "06070", "name": "X"}}

        df = transform_stations([{"features": [feature]}])

        self.assertEqual(len(df), 1)

    def test_combines_several_collections(self):
        collections = [
            {"features": [station_feature("a1", "1", "One")]},
            {"features": [station_feature("a2", "2", "Two"), station_feature("a3", "3", "Three")]},
        ]

        self.assertEqual(len(transform_stations(collections)), 3)

    def test_no_features_gives_empty_dataframe(self):
        self.assertTrue(transform_stations([{"features": []}]).empty)
        self.assertTrue(transform_stations([{}]).empty)
        self.assertTrue(transform_stations([]).empty)


class TestTransformObservations(unittest.TestCase):

    def test_maps_fields(self):
        collections = [{"features": [
            observation_feature("o1", "06070", "temp_dry", 12.3, "2026-10-16T10:00:00Z"),
        ]}]

        df = transform_observations(collections)

        self.assertEqual(list(df.columns), ["id", "parameterId", "stationId", "value", "observed"])
        row = df.iloc[0]
        self.assertEqual(row["id"], "o1")
        self.assertEqual(row["parameterId"], "temp_dry")
        self.assertEqual(row["stationId"], "06070")
        self.assertEqual(row["value"], 12.3)
        self.assertEqual(row["observed"], "2026-10-16T10:00:00Z")

    def test_combines_several_collections(self):
        collections = [
            {"features": [observation_feature("o1", "1", "temp_dry", 1.0, "2026-10-16T10:00:00Z")]},
            {"features": [observation_feature("o2", "1", "temp_dry", 2.0, "2026-10-16T10:10:00Z"),
                          observation_feature("o3", "2", "humidity", 80.0, "2026-10-16T10:10:00Z")]},
        ]

        df = transform_observations(collections)

        self.assertEqual(list(df["id"]), ["o1", "o2", "o3"])

    def test_missing_value_becomes_missing_in_dataframe(self):
        feature = observation_feature("o2", "1", "temp_dry", 2.0, "2026-10-16T10:10:00Z")
        del feature["properties"]["value"]
        collections = [{"features": [
            observation_feature("o1", "1", "temp_dry", 1.0, "2026-10-16T10:00:00Z"),
            feature,
        ]}]

        df = transform_observations(collections)

        self.assertEqual(len(df), 2)
        self.assertTrue(pd.isna(df.loc[1, "value"]))

    def test_no_features_gives_empty_dataframe(self):
        self.assertTrue(transform_observations([{"features": []}]).empty)
        self.assertTrue(transform_observations([]).empty)


class TestTransform(unittest.TestCase):

    def test_returns_both_dataframes(self):
        stations = [{"features": [station_feature("a1", "1", "One")]}]
        observations = [{"features": [observation_feature("o1", "1", "temp_dry", 1.0, "2026-10-16T10:00:00Z")]}]

        result = transform(stations, observations)

        self.assertEqual(set(result), {"stations", "observations"})
        self.assertIsInstance(result["stations"], pd.DataFrame)
        self.assertIsInstance(result["observations"], pd.DataFrame)
        self.assertEqual(len(result["stations"]), 1)
        self.assertEqual(len(result["observations"]), 1)

    def test_inactive_stations_are_dropped_but_all_observations_are_kept(self):
        stations = [{"features": [
            station_feature("a1", "1", "Active"),
            station_feature("a2", "2", "Closed", valid_to="2020-01-01T00:00:00Z"),
        ]}]
        observations = [{"features": [
            observation_feature("o1", "1", "temp_dry", 1.0, "2026-10-16T10:00:00Z"),
            observation_feature("o2", "2", "temp_dry", 2.0, "2026-10-16T10:00:00Z"),
        ]}]

        result = transform(stations, observations)

        self.assertEqual(list(result["stations"]["stationId"]), ["1"])
        self.assertEqual(list(result["observations"]["stationId"]), ["1", "2"])


if __name__ == "__main__":
    unittest.main()