"""Download only daily NYC 311 counts, never individual requests or addresses."""

import argparse
import csv
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import yaml

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "data" / "nyc311"
PROTOCOL = ROOT / "eval" / "nyc311_protocol.yaml"
SOURCE = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
CATALOG = "https://data.cityofnewyork.us/d/erm2-nwe9"
TERMS = "https://cityofnewyork.github.io/opendatatsm/publicpolicies.html"
FIELDS = ("date", "requests")


def read_protocol() -> dict:
    return yaml.safe_load(PROTOCOL.read_text(encoding="utf-8"))


def snapshot_url(start: date, end: date, *, source: str = SOURCE) -> str:
    query = {"$select": "date_trunc_ymd(created_date) AS day,count(*) AS requests",
             "$where": f"created_date >= '{start}T00:00:00' AND created_date < '{end}T00:00:00'",
             "$group": "day", "$order": "day", "$limit": (end - start).days}
    return f"{source}?{urlencode(query)}"


def require_daily(days: list[date], start: date, end: date) -> None:
    if days != [start + timedelta(days=i) for i in range((end - start).days)]:
        raise ValueError("Expected exactly one aggregate for every day, ordered by date; missing days are not zero.")


def fetch(output: Path) -> None:
    config = read_protocol()
    start, end = config["source_start"], config["source_end_exclusive"]
    fetch_aggregates(output, start, end, source=SOURCE, catalog=CATALOG, terms=TERMS,
                     dataset="NYC 311 Service Requests from 2020 to Present", provider="NYC Open Data / 311",
                     aggregation="Count dataset rows by calendar day of created_date, NYC local time.")


def fetch_aggregates(output: Path, start: date, end: date, *, source: str, catalog: str, terms: str,
                     dataset: str, provider: str, aggregation: str, timeout: int = 30) -> None:
    url = snapshot_url(start, end, source=source)
    with urlopen(url, timeout=timeout) as response:
        payload = json.load(response)
        server_date = response.headers.get("Date")
    rows = [(datetime.fromisoformat(row["day"]).date(), int(row["requests"])) for row in payload]
    require_daily([day for day, _ in rows], start, end)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "daily.csv"
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(rows)
    metadata = {"dataset": dataset, "provider": provider, "catalog": catalog, "reuse_policy": terms, "query_url": url,
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(), "http_date": server_date,
                "aggregation": aggregation,
                "source_start": str(start), "source_end_exclusive": str(end), "days": len(rows),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (output / "snapshot.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} daily counts and their provenance to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="Use a separate directory for a new snapshot.")
    fetch(parser.parse_args().output_dir)
