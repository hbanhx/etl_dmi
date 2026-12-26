# DMI Open Data API

Simple Python ETL data-pipeline.

This data-pipeline fetch raw meteorological observation and station data from Danish Meteorological Institute's (DMI) Open Data API.

The raw data is extracted, transformed and loaded to a local database, which can be accessed directly with any BI-reporting tool or through companion API (project linked below). 

The ETL-proces can be run as a recurring job, fx every hour with a 3-hour lookback to ensure all data is retrieved.


Links:

[DMI Open Data API Docs](https://www.dmi.dk/frie-data)

[DMI Swagger - Interactive API explorer](https://opendataapi.dmi.dk/v2/metObs/swagger-ui/index.html)

[My DMI API](https://github.com/hbanhx)


## Project description

Projektstructure:

    dmi/
    ├── src/
    │   ├── database/           # Run database script and schema
    │   ├── extract/            # Get raw_data from API
    │   ├── transform/          # Transform raw_data to clean_data
    │   ├── load/               # Load clean_data to database
    │   ├── visualization/      # Example plot
    │   └── main.py             # Run ETL pipeline
    │
    └── tests/                  # Unit tests (to-do more)
        ├── extract/
        ├── transform/
        └── load/


## Getting Started

Setup using Docker and PostgreSQL database and Python packages. 

**1. Install Docker, WSL & Linux**

    1. Download and install Docker Desktop

    2. Install WSL: 
        wsl --install

    3. Install Ubuntu as Linux‑distribution: 
        wsl --install -d Ubuntu

[Docker Desktop for Windows Download](https://docs.docker.com/desktop/setup/install/windows-install)

**2. Setup environment and Install Python packages**

    1. Create py project environment:
        python -m venv .venv

    2. Activate environment: 
        .\.venv\Scripts\Activate.ps1
    
    3. py -m pip install -r requirements.txt


**3. Setup Project**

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
            python -m database.setup_database

    3. Setup complete
    
    Note: The example credentials are intended for local development only.


**Database Schema**

Running the database setup will create a table for station data and a table for observation data: 
```SQL
TABLE dmi.stations
    station_id
    name
    feature_id

TABLE dmi.observations
    id 
    feature_id 
    station_id REFERENCES dmi.stations(station_id),
    parameter_id 
    observed 
    value 
    created_at
```

## Executing program


    1. Run program: 
        - python -m main

    2. From root folder run in terminal: 
        - python -m unittest discover -v

By default all data is fetched from the last 3 hours - and can be run as a job every hour. 

The query and datetime parameters can be changed in the extract module (Optional).

[Note: DMI Pagination limits - max resultset](https://www.dmi.dk/friedata/dokumentation/basics#pagination)

**Example: Query parameters**

``` python
Comment: Get last 4 hours temperature observations from Århus Lufthavn (station "06070")

def get_observations() -> list[dict[str, any]]:
    datetime_filter = get_datetime_filter(lookback_hours=4)
    raw_collections_observation_items = get_results(
        api_service = "/v2/metObs/collections/observation/items", 
        params={
            "datetime": datetime_filter,
            # Format "datetime": "%Y-%m-%dT%H:%M:%SZ"/"%Y-%m-%dT%H:%M:%SZ"
            "stationId": "06070",
            "parameterId": "temp_dry"
            }
        )
    return raw_collections_observation_items
```

[Description of DMI Query Parameters](https://www.dmi.dk/friedata/dokumentation/meteorological-observation-api#collections-collection-name-items)   
[Available DMI observation Parameters](https://www.dmi.dk/friedata/dokumentation/meteorological-observations-data#parameters)


## Data Presentation

The retrived data is presented here and compared with weather forecast from DMI. 

### ETL meteorological observations data (stationId "06070")
<p align="center">
    <img src="images/plotly_aarhus_06070_16.10.2026.png" width="100%" alt="ETL-data">
</p>

### [DMI meteorological observations (Aarhus Kommune)](https://www.dmi.dk/lokationarkiv/show/DK/2624652/Aarhus/#arkiv)
<p align="center">
    <img src="images/dmi_aarhus_16.10.2026.png" width="100%" alt="DMI-data">
</p>



# Quick start

git clone <repo> && cd dmi

# A) Docker only (nothing else to install)
docker compose up -d db
docker compose run --rm setup        # create the schema
docker compose run --rm etl          # one ETL run

# B) Python on your computer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy src\database\config.example.yaml src\database\config.yaml
docker compose up -d db              # or your own PostgreSQL
cd src
python -m database.setup_database
python -m main
cd ..
python -m unittest discover -v
coverage run -m unittest discover
coverage report