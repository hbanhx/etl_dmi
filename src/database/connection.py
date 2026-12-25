from pathlib import Path
import yaml

CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def connection_string():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        db_config = yaml.safe_load(file)["db_config"]

    return (
        f"dbname={db_config['name']} "
        f"user={db_config['user']} "
        f"password={db_config['password']} "
        f"host={db_config['host']} "
        f"port={db_config['port']}"
    )