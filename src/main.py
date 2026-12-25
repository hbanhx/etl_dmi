import logging
import sys
from pathlib import Path
from extract.extract import get_raw_data
from transform.transform import transform
from load.load import load_db

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / "file.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(filename)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8"),
        logging.StreamHandler()  # terminal output
    ]
)


if __name__ == "__main__":

    try:
        logging.info("Starting ETL")

        raw_stations, raw_observations = get_raw_data()
        cleaned_dfs = transform(raw_stations, raw_observations)
        load_db(cleaned_dfs)

        logging.info("ETL process finished")

    except Exception:
        # error and traceback in the log file
        logging.exception("ETL failed")  
        sys.exit(1)    