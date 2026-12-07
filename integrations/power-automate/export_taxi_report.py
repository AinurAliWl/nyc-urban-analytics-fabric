import argparse
import csv
import json
import os
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


UPLOAD_URL = "https://content.dropboxapi.com/2/files/upload"


def summarize_taxi_csv(path: Path) -> dict:
    trips: Counter[date] = Counter()
    zones: Counter[date] = Counter()
    seen = set()

    with path.open(encoding="utf-8-sig", newline="") as file:
        header = file.readline()
        dialect = csv.Sniffer().sniff(header, delimiters=",;\t")
        file.seek(0)
        reader = csv.DictReader(file, dialect=dialect)
        required = {"date_key", "pickup_location_id", "trip_count"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Expected date_key, pickup_location_id and trip_count columns")

        for row in reader:
            try:
                day = datetime.strptime(row["date_key"].strip(), "%Y%m%d").date()
                zone = int(row["pickup_location_id"])
                trip_count = int(row["trip_count"])
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"Invalid data at CSV line {reader.line_num}") from error

            if trip_count <= 0:
                raise ValueError(f"Expected a positive trip count at CSV line {reader.line_num}")
            if (day, zone) in seen:
                raise ValueError(f"Duplicate date and zone at CSV line {reader.line_num}")

            seen.add((day, zone))
            trips[day] += trip_count
            zones[day] += 1

    if not trips:
        raise ValueError("The CSV contains no taxi records")

    dates = sorted(trips)
    return {
        "period_start": dates[0].isoformat(),
        "period_end": dates[-1].isoformat(),
        "total_trips": sum(trips.values()),
        "daily_rows": [
            {"date": day.isoformat(), "trip_count": trips[day], "pickup_zones": zones[day]}
            for day in dates
        ],
    }


def upload_to_dropbox(file: Path, token: str) -> str:
    # The leading slash refers to the root of the Dropbox app folder.
    path = f"/{file.name}"
    request = Request(
        UPLOAD_URL,
        data=file.read_bytes(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
            "Dropbox-API-Arg": json.dumps(
                {"path": path, "mode": "add", "autorename": False}
            ),
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            metadata = json.load(response)
    except HTTPError as error:
        try:
            summary = json.load(error).get("error_summary", "")
        except (ValueError, AttributeError):
            summary = ""
        detail = f" ({summary})" if summary else ""
        raise ValueError(f"Dropbox upload returned HTTP {error.code}{detail}") from None

    return metadata.get("path_display", path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a daily NYC taxi JSON report")
    parser.add_argument("--csv", type=Path, required=True, help="Fabric FactTaxiDaily CSV export")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    parser.add_argument("--upload", action="store_true", help="Upload the report to Dropbox")
    args = parser.parse_args()

    token = os.environ.get("DROPBOX_ACCESS_TOKEN", "").strip()
    if args.upload and not token:
        parser.error("Set DROPBOX_ACCESS_TOKEN to upload a report")

    try:
        report = summarize_taxi_csv(args.csv)
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        period = f"{report['period_start']}_to_{report['period_end']}"
        filename = f"nyc-taxi-{period}_{timestamp}.json"
        args.output_dir.mkdir(parents=True, exist_ok=True)
        file = args.output_dir / filename
        with file.open("x", encoding="utf-8", newline="\n") as output:
            json.dump(report, output, indent=2)
            output.write("\n")

        print(f"Created {file}")
        print(f"{len(report['daily_rows'])} daily rows, {report['total_trips']:,} trips")
        if args.upload:
            uploaded_path = upload_to_dropbox(file, token)
            print(f"Dropbox upload confirmed: {uploaded_path}")
    except URLError as error:
        parser.exit(1, f"Dropbox network error: {error.reason}\n")
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
