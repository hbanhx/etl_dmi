import logging
from pathlib import Path
import psycopg
import yaml
from database.connection import connection_string


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR.parent / "database"
CONFIG_PATH = DATA_DIR / "config.yaml"


def load_db(cleaned_dfs):
    stations = cleaned_dfs["stations"]
    observations = cleaned_dfs["observations"]

    station_rows = [
        (row["stationId"], row["name"], row["id"])
        for _, row in stations.iterrows()
    ]
        
    observation_rows = [
        (row["stationId"], row["id"], row["parameterId"], row["observed"], row["value"])
        for _, row in observations.iterrows()
    ]

    with psycopg.connect(connection_string()) as conn:
        with conn.cursor() as cur:

            cur.executemany(
                """
                INSERT INTO dmi.stations (station_id, name, feature_id)
                VALUES (%s, %s, %s) 
                ON CONFLICT (feature_id) DO NOTHING
                """,
                station_rows
            )
            stations_inserted = cur.rowcount

            cur.executemany(
                """
                INSERT INTO dmi.observations (station_id, feature_id, parameter_id, observed, value)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (feature_id) DO NOTHING
                """,
                observation_rows
            )
            observations_inserted = cur.rowcount

        conn.commit()
        logging.info("Transaction committed")

    logging.info(
        "Stations: inserted=%s, skipped=%s",
        stations_inserted, len(station_rows) - stations_inserted,
    )
    logging.info(
        "Observations: inserted=%s, skipped=%s",
        observations_inserted, len(observation_rows) - observations_inserted,
    )