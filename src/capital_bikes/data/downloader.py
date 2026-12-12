from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Generator, NamedTuple, Optional

import pandas as pd

class Ride(NamedTuple):
    id: str
    num_rides: int
    start_startion_id: str
    end_station_id: str
    is_member: bool
    start_time: datetime


class RidesDataloader():
    def __init__(
            self, 
            db_path: Path, 
            start_time: Optional[datetime] = None, 
            end_time: Optional[datetime] = None,
            limit: int = 1_000
        ) -> None:
        self.db_path = db_path

        match (start_time, end_time):
            case None, None:
                filter_str = ""
            case None, _:
                filter_str = f"WHERE startTime < {self._format_dt(end_time)}"
            case _, None:
                filter_str = f"WHERE startTime >= {self._format_dt(start_time)}"
            case _:
                filter_str = f"WHERE startTime BETWEEN {self._format_dt(start_time)} AND {self._format_dt(end_time)}"

        self.query = f"SELECT * FROM rides {filter_str} LIMIT {limit}"

    def _format_dt(self, dt: datetime) -> str:
        return dt.strftime("%Y-%m-%d")

    def rides_iterator(self) -> Generator[Ride]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(self.query)
            for ride in cursor:
                yield Ride(*ride)

    def to_pandas(self) -> pd.DataFrame:
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql_query(self.query, conn)

        return df

class StationDataLoader():
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.query = "SELECT * FROM stations"

    def to_pandas(self) -> pd.DataFrame:
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql_query(self.query, conn)
        return df
