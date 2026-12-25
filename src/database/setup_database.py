# import logging
import psycopg
from database.connection import connection_string
import pandas as pd
from pathlib import Path
import yaml


"""
Process database schema - steps: 
	1. Create config.yaml in local directory:
        - /dmi/src/database/config.yaml

		- Example*:
		    db_config:
                name: dmi_db
                user: postgres
                password: 1234
                host: localhost
                port: 5433

    2. Setup database and database schema:
        - Run docker from terminal (root):
            docker run --name postgres_dmi -e POSTGRES_PASSWORD=1234 -e POSTGRES_DB=dmi_db -p 5433:5432 -d postgres
        
        - Run database script:
            python src/database/setup_database.py

    3. Setup complete

"""

BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config.yaml"

def create_db_schema():
    with psycopg.connect(connection_string()) as conn:
        with conn.cursor() as cur:
            cur.execute("""

                CREATE SCHEMA IF NOT EXISTS dmi;

                CREATE TABLE IF NOT EXISTS dmi.stations (
                    station_id VARCHAR(10) PRIMARY KEY,
                    name VARCHAR(100),
                    feature_id VARCHAR(100) UNIQUE
                );

                CREATE TABLE IF NOT EXISTS dmi.observations (
                    id SERIAL PRIMARY KEY,
                    feature_id VARCHAR(100) UNIQUE,
                    station_id VARCHAR(10) NOT NULL REFERENCES dmi.stations(station_id),
                    parameter_id VARCHAR(50) NOT NULL,
                    observed TIMESTAMPTZ NOT NULL,
                    value DOUBLE PRECISION NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );

            """)

            conn.commit()

# Initialise database schema 
if __name__ == "__main__":
    create_db_schema()