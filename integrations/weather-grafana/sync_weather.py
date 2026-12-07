import argparse
import csv
import json
import logging
import math
import os
from collections import Counter
from datetime import date, datetime, time
from pathlib import Path
from time import gmtime, sleep
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

import psycopg


LOGGER = logging.getLogger(__name__)
NYC_TIMEZONE = ZoneInfo("America/New_York")
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
UPSERT = """
    INSERT INTO public.taxi_weather_daily
        (observed_at, trip_count, mean_temperature_c, precipitation_mm)
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (observed_at) DO UPDATE
    SET trip_count = EXCLUDED.trip_count,
        mean_temperature_c = EXCLUDED.mean_temperature_c,
        precipitation_mm = EXCLUDED.precipitation_mm
"""


def daily_taxi_counts(path: Path) -> Counter[date]:
    trips: Counter[date] = Counter()
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as file:
        header = file.readline()
        dialect = csv.Sniffer().sniff(header, delimiters=",;\t")
        file.seek(0)
        reader = csv.DictReader(file, dialect=dialect)
        required_columns = {"date_key", "pickup_location_id", "trip_count"}
        if not required_columns.issubset(reader.fieldnames or []):
            raise ValueError("CSV must include date_key, pickup_location_id and trip_count")

        for row in reader:
            try:
                day = datetime.strptime(row["date_key"].strip(), "%Y%m%d").date()
                zone = int(row["pickup_location_id"])
                trip_count = int(row["trip_count"])
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid taxi data at CSV line {reader.line_num}") from error

            if (day, zone) in seen:
                raise ValueError(f"Duplicate date and pickup zone at CSV line {reader.line_num}")
            if trip_count <= 0:
                raise ValueError(f"Expected a positive trip count at CSV line {reader.line_num}")

            seen.add((day, zone))
            trips[day] += trip_count

    if not trips:
        raise ValueError("The taxi export contains no data rows")
    return trips


def fetch_weather(start: date, end: date) -> dict[date, tuple[float, float]]:
    parameters = urlencode({
        "latitude": 40.7829,
        "longitude": -73.9654,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": "temperature_2m_mean,precipitation_sum",
        "timezone": NYC_TIMEZONE.key,
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
    })
    with urlopen(f"{WEATHER_URL}?{parameters}", timeout=30) as response:
        payload = json.load(response)

    daily = payload["daily"]
    weather = {}
    for day_text, temp, precip in zip(
        daily["time"], daily["temperature_2m_mean"], daily["precipitation_sum"], strict=True
    ):
        if temp is None or precip is None:
            continue
        day = date.fromisoformat(day_text)
        temp, precip = float(temp), float(precip)
        if not math.isfinite(temp) or not math.isfinite(precip) or precip < 0:
            raise ValueError(f"Invalid weather values for {day}")
        weather[day] = (temp, precip)
    return weather


def sync(csv_path: Path) -> None:
    trips = daily_taxi_counts(csv_path)
    dates = sorted(trips)
    LOGGER.info("Fetching Open-Meteo weather for %s to %s", dates[0], dates[-1])
    weather = fetch_weather(dates[0], dates[-1])
    missing = [day.isoformat() for day in dates if day not in weather]
    if missing:
        raise ValueError(f"Missing weather for {', '.join(missing)}")

    rows = [
        (datetime.combine(day, time.min, NYC_TIMEZONE), trips[day], *weather[day])
        for day in dates
    ]
    with psycopg.connect(connect_timeout=10) as connection:
        with connection.cursor() as cursor:
            cursor.executemany(UPSERT, rows)

    LOGGER.info("Upserted %d days into TimescaleDB (%s taxi trips)", len(rows), f"{sum(trips.values()):,}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Combine daily NYC taxi trips with historical weather")
    parser.add_argument("--once", action="store_true", help="Run a single sync and exit")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s UTC %(levelname)s %(message)s",
    )
    logging.Formatter.converter = gmtime
    csv_path = Path(os.environ.get("TAXI_CSV", "data/fact_taxi_daily_2024_02.csv"))
    if args.once:
        sync(csv_path)
        return

    interval = int(os.environ.get("SYNC_INTERVAL_SECONDS", "60"))
    if interval < 1:
        parser.error("SYNC_INTERVAL_SECONDS must be positive")

    LOGGER.info("Weather job scheduled every %d seconds", interval)
    while True:
        try:
            sync(csv_path)
        except (OSError, ValueError, KeyError, csv.Error, psycopg.Error):
            LOGGER.exception("Sync failed. The next run starts in %d seconds", interval)
        sleep(interval)


if __name__ == "__main__":
    main()
