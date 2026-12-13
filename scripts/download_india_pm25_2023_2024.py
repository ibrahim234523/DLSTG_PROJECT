"""Download India OpenAQ PM2.5 records for the Punjab-Delhi airshed.

This reads the small OpenAQ station catalogue, then retrieves only PM2.5 files
for Indian stations in the configured region and years from the public OpenAQ
S3 archive. It avoids downloading the combined multi-country CSV.
"""

from __future__ import annotations

import argparse
import gzip
import io
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import pandas as pd
from botocore import UNSIGNED
from botocore.config import Config


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATIONS = PROJECT_ROOT / "data/pm25/metadata/openaq_in_pk_stations.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "data/pm25/india/openaq_india_pm25_2023_2024.csv"
BUCKET = "openaq-data-archive"
YEAR_PATTERN = re.compile(r"/year=(\d{4})(?:/|$)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stations", type=Path, default=DEFAULT_STATIONS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--start-year", type=int, default=2023)
    parser.add_argument("--end-year", type=int, default=2024)
    parser.add_argument("--south", type=float, default=26.5)
    parser.add_argument("--north", type=float, default=35.5)
    parser.add_argument("--west", type=float, default=68.0)
    parser.add_argument("--east", type=float, default=79.5)
    parser.add_argument("--workers", type=int, default=8)
    return parser.parse_args()


def station_ids(args: argparse.Namespace) -> list[int]:
    if not args.stations.exists():
        raise FileNotFoundError(
            f"Station catalogue not found: {args.stations}\n"
            "The screenshot's project layout expects it at "
            "data/pm25/metadata/openaq_in_pk_stations.csv."
        )

    stations = pd.read_csv(args.stations)
    required = {"location_id", "country", "latitude", "longitude"}
    missing = required - set(stations.columns)
    if missing:
        raise ValueError(f"Station catalogue is missing columns: {sorted(missing)}")

    stations["country"] = stations["country"].astype(str).str.upper().str.strip()
    stations = stations[
        stations["country"].eq("IN")
        & stations["latitude"].between(args.south, args.north)
        & stations["longitude"].between(args.west, args.east)
    ]
    ids = stations["location_id"].dropna().astype("int64").drop_duplicates().tolist()
    if not ids:
        raise ValueError("No Indian stations found inside the configured airshed bounds.")
    return ids


def year_in_key(key: str) -> int | None:
    match = YEAR_PATTERN.search(key)
    return int(match.group(1)) if match else None


def main() -> None:
    args = parse_args()
    if args.start_year > args.end_year:
        raise ValueError("start-year must be less than or equal to end-year")

    ids = station_ids(args)
    print(f"Selected {len(ids)} Indian OpenAQ stations in the study bounds.")
    print(f"Retrieving PM2.5 for {args.start_year}-{args.end_year} from public S3.")

    s3 = boto3.client(
        "s3", region_name="us-east-1", config=Config(signature_version=UNSIGNED)
    )
    paginator = s3.get_paginator("list_objects_v2")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        args.output.unlink()

    start_utc = pd.Timestamp(f"{args.start_year}-01-01", tz="UTC")
    end_utc = pd.Timestamp(f"{args.end_year + 1}-01-01", tz="UTC")
    wrote_header = False
    n_rows = 0
    n_objects = 0

    for number, location_id in enumerate(ids, start=1):
        prefix = f"records/csv.gz/locationid={location_id}/"
        keys: list[str] = []
        for page in paginator.paginate(Bucket=BUCKET, Prefix=prefix):
            for item in page.get("Contents", []):
                key = item["Key"]
                if not key.endswith(".csv.gz"):
                    continue
                year = year_in_key(key)
                if year is not None and not args.start_year <= year <= args.end_year:
                    continue
                keys.append(key)

        def fetch(key: str) -> pd.DataFrame:
            body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
            try:
                frame = pd.read_csv(io.BytesIO(gzip.decompress(body)))
            except (OSError, EOFError) as exc:
                raise ValueError(f"Could not read compressed OpenAQ object: {key}") from exc
            if frame.empty or "parameter" not in frame or "datetime" not in frame:
                return pd.DataFrame()
            frame = frame[frame["parameter"].astype(str).str.lower().eq("pm25")]
            if frame.empty:
                return frame
            dt = pd.to_datetime(frame["datetime"], utc=True, errors="coerce")
            return frame.loc[dt.ge(start_utc) & dt.lt(end_utc)].copy()

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for frame in pool.map(fetch, keys):
                if frame.empty:
                    continue
                frame["country"] = "IN"
                frame.to_csv(
                    args.output,
                    mode="a",
                    index=False,
                    header=not wrote_header,
                )
                wrote_header = True
                n_rows += len(frame)
                n_objects += 1

        if number % 10 == 0 or number == len(ids):
            print(
                f"Stations {number}/{len(ids)}; rows saved {n_rows:,}; "
                f"data objects with PM2.5 {n_objects:,}",
                flush=True,
            )

    if not wrote_header:
        args.output.unlink(missing_ok=True)
        raise RuntimeError(
            "No PM2.5 records were returned. Check the station list, dates, and S3 access."
        )

    print(f"Done. Saved {n_rows:,} India PM2.5 rows to: {args.output}")


if __name__ == "__main__":
    main()
