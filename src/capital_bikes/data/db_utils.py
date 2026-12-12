import datetime
import io
import itertools
import os
import sqlite3
import zipfile
from argparse import Namespace
from itertools import batched, islice
from operator import itemgetter
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Final
from zoneinfo import ZoneInfo
from capital_bikes.utils.actions import Actions

import requests
import tqdm

REMOTE_DATA_URL: Final[str] = (
    "https://s3.amazonaws.com/capitalbikeshare-data/{}{:02d}-capitalbikeshare-tripdata.zip"
)
"""
URL for downloading the raw zip files.
"""

RAW_OUPUT: Final[Path] = Path("/home/trevormnorton/capital-bikes/src/data/raw_files")
"""
Local path for saving raw zip files.
"""

RIDES_TABLE_CREATE_SQL: Final[str] = """    
CREATE TABLE rides (
    startTime DATETIME,
    startStationId TEXT,
    endStationId TEXT,
    isMember BOOLEAN,
    numberOfRides INTEGER,
    PRIMARY KEY (startTime, startStationId, endStationId, isMember)
);

"""
"""
SQL command for creating the `rides` table in the database.
"""

RIDES_TABLE_CREATE_INDEX_SQL: Final[str] = """
CREATE INDEX start_time_index on rides (startTime);
"""

NUM_COLS_RIDES: Final[int] = 5
"""
The number of columns to be inserted into the `rides` table.
"""

RIDE_TARGET_INDICES: Final[list[int]] = [2, 5, 7, 12]
"""
The columns to select from the raw CSV files for the `rides` table.
"""

STATION_TARGET_INDICES: Final[list[int]] = [5, 4, 8, 9]
"""
The columns to select from the raw CSV files for the `stations` table.
"""

STATION_TABLE_CREATE_SQL: Final[str] = """
CREATE TABLE stations (
    stationId TEXT PRIMARY KEY,
    stationName TEXT,
    lat REAL,
    lon REAL
);
"""

RIDES_TABLE_INSERT_SQL: Final[str] = (
    f"INSERT INTO rides VALUES ({', '.join(['?'] * NUM_COLS_RIDES)}) "
    "ON CONFLICT(startTime, startStationId, endStationId, isMember) "
    "DO UPDATE SET numberOfRides = numberOfRides + 1;"
)
"""
SQL command to insert data into the `rides` table. 
"""

STATION_TABLE_INSERT_SQL: Final[str] = (
    "INSERT INTO stations VALUES (?, ?, ?, ?) ON CONFLICT(stationId) DO NOTHING;"
)

EST_TZ: Final[ZoneInfo] = ZoneInfo("America/New_York")


def _round_hours(dt: datetime.datetime, resolution: int) -> str:
    assert 24 % resolution == 0
    return dt.replace(
        hour=(dt.hour // resolution) * resolution, minute=0, second=0, microsecond=0
    ).isoformat()


_get_ride_items = itemgetter(*RIDE_TARGET_INDICES)
_get_station_items = itemgetter(*STATION_TARGET_INDICES)


def _parse_text_for_ride(text: list[str], resolution: int) -> tuple[str, str, Any, int]:
    args = _get_ride_items(text)
    return _parse_ride(*args, resolution=resolution)


def _parse_ride(*args, resolution: int) -> tuple[str, str, Any, int]:
    start_dt = datetime.datetime.strptime(args[0], "%Y-%m-%d %H:%M:%S.%f").astimezone(
        EST_TZ
    )
    return (_round_hours(start_dt, resolution), *args[1:], 1)


def _parse_text_for_station(text: list[str]) -> tuple[str, str, float, float]:
    args = _get_station_items(text)
    return args


def process_updates(args: Namespace, cfg: SimpleNamespace):
    db_path = Path(cfg.database_path)
    raw_path = Path(cfg.raw_data_path)

    resolution = (
        args.resolution
        if hasattr(args, "resolution") and args.resolution
        else cfg.hourly_resolution
    )

    create_index = (
        args.create_start_time_index
        if hasattr(args, "create_start_time_index") and args.create_start_time_index
        else cfg.create_start_time_index
    )

    if args.command == Actions.RELOAD_DB:
        reload_database(db_path, raw_path, resolution, create_index)
    elif args.command == Actions.CLEAR_DB:
        clear_database(db_path)


def download_raw_file(year: int, month: int):
    assert year >= 2018, "Only supporting recent data. Choose more recent year."
    assert month >= 1 and month <= 12
    formatted_data_url = REMOTE_DATA_URL.format(year, month)
    request = requests.get(formatted_data_url)
    if request.status_code == 200:
        with open(RAW_OUPUT / f"{year}_{month}.zip", "wb") as f:
            f.write(request.content)
        print("Download complete.")
    else:
        print(f"Failed to download. Status code: {request.status_code}.")


def reload_database(db_path: Path, raw_path: Path, resolution: int, create_index: bool):
    clear_database(db_path)

    con = sqlite3.connect(db_path)
    cur = con.cursor()
    cur.execute(RIDES_TABLE_CREATE_SQL)
    cur.execute(STATION_TABLE_CREATE_SQL)

    if create_index:
        cur.execute(RIDES_TABLE_CREATE_INDEX_SQL)

    con.commit()

    # Iterate through raw zip files here and load to database
    for filename in tqdm.tqdm(os.listdir(raw_path), colour="MAGENTA"):
        if not filename.endswith(".zip"):
            continue

        file = raw_path / filename

        with zipfile.ZipFile(file, mode="r") as zp:
            csv_filename = zp.namelist()[0]
            with zp.open(csv_filename, mode="r") as csv_file:
                text_stream = io.TextIOWrapper(csv_file, encoding="utf-8")
                text_stream = islice(text_stream, 1, None)
                text_stream = (text.replace('"', "") for text in text_stream)
                text_stream = (text.rstrip().split(",") for text in text_stream)
                rides_stream, stations_stream = itertools.tee(text_stream, 2)
                rides_stream = (
                    _parse_text_for_ride(text, resolution=resolution)
                    for text in rides_stream
                )

                stations_stream = (
                    _parse_text_for_station(text) for text in stations_stream
                )

                for batch_rides, batch_stations in zip(
                    batched(rides_stream, 10_000), batched(stations_stream, 10_000)
                ):
                    cur.executemany(RIDES_TABLE_INSERT_SQL, batch_rides)
                    cur.executemany(STATION_TABLE_INSERT_SQL, batch_stations)

                con.commit()

    con.close()


def clear_database(db_path: Path):
    db_path.unlink(missing_ok=True)
