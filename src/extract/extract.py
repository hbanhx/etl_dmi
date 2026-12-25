import logging
from typing import Any
import requests
from tenacity import retry, stop_after_attempt, wait_exponential
from datetime import datetime, timedelta, timezone

'''
By default all data is fetched from the last 3 hours. 
This can be changed by modifying the lookback_hours parameter in the get_datetime_filter() function.

(Optional) Set query parameters in:
- get_stations()
- get_observations()

Refer to API documentation for more information. Links in README.md.
'''

# Server API Service:
BASE_URL = "https://opendataapi.dmi.dk"


# Lookback hours for observations: 3 hours
# DMI datetime parameter format: "datetime": "2026-12-01T00:00:00Z/2026-12-10T00:59:59Z"
def get_datetime_filter(lookback_hours: int = 3) -> str:
    end_time = datetime.now(timezone.utc).replace(
            minute=0,
            second=0,
            microsecond=0,
        )

    # end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=lookback_hours)
    incl_end_time = end_time - timedelta(seconds=1)

    start_string = start_time.strftime("%Y-%m-%dT%H:%M:%SZ")
    end_string = incl_end_time.strftime("%Y-%m-%dT%H:%M:%SZ")

    return f"{start_string}/{end_string}"


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, min=2, max=30), reraise=True)
def get_query(url, params=None) -> dict[str, Any]:

    '''
    Get query from API service
    requests.get(url, params={key: value})

    .raise_for_status() If HTTP status code 200–299 (successful responses) continue, 
    elseif 4xx and 5xx raise an HTTPError
    '''
    logging.info(f"Quering API Service: {url}")
    response = requests.get(url, params=params, timeout=60)
    response.raise_for_status() 
    r = response.json()

    return r


# Get paginated results. URL from "next" link in response.
def get_results(api_service, params=None) -> list[dict[str, Any]]:
    url = f"{BASE_URL}{api_service}"

    logging.info(f"Querying {api_service} with {params}")
    collection_items = []
    while url:
        r = get_query(url, params=params)
        collection_items.append(r)

        url = None
        for link in r["links"]:
            if link.get("rel") == "next":
                url = link.get("href")
                params = None  # Reset params, included in next url: "href"

    features = sum(len(item["features"]) for item in collection_items)
    logging.info(f"{api_service}: {features} features in {len(collection_items)} page(s)")
    return collection_items
    

def get_stations() -> list[dict[str, Any]]:
    '''
    Set query parameters and Get stations from API service

    Query String args: 
        params {key: value}:
        https://www.dmi.dk/friedata/dokumentation/data/meteorological-observation-data-stations
    '''

    # Get paginated results
    raw_collections_station_items = get_results(
        api_service = "/v2/metObs/collections/station/items", 
        params={
            # "stationId": "06070"
            # "limit": 1
            }
        )
    return raw_collections_station_items


def get_observations() -> list[dict[str, Any]]:
    '''
    Set query parameters and Get observations from API service
        
    Query args: 
        params {key: value}:
        https://www.dmi.dk/friedata/dokumentation/meteorological-observations-data#c24107
    '''

    datetime_filter = get_datetime_filter(lookback_hours=3)
    logging.info(f"Window: {datetime_filter}")

    # Get paginated results
    raw_collections_observation_items = get_results(
        api_service = "/v2/metObs/collections/observation/items", 
        params={
            "datetime": datetime_filter
            # "datetime": "2026-10-15T22:00:00Z/2026-10-17T21:59:59Z"
            # , "period": "latest"latest-10-minutes
            # , "period": "latest-10-minutes"
            # ,"stationId": "06070"
            # , "parameterId": "temp_dry"
            , "limit": 100000
            # , "offset": 400000
            # , Add params
            }
        )
    return raw_collections_observation_items


def get_raw_data() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    
    raw_collections_station_items = get_stations()
    raw_collections_observation_items = get_observations()
    
    return raw_collections_station_items, raw_collections_observation_items