"""Fetch disjoint daily count snapshots for the capacity replay."""
from datetime import date
from pathlib import Path
import argparse

from data import chicago311, nyc311

END = date(2026, 12, 21)
SOURCES = {
    "nyc_archive": (nyc311, "76ig-c548", date(2010, 1, 1), date(2020, 1, 1)),
    "nyc": (nyc311, "erm2-nwe9", date(2020, 1, 1), END),
    "chicago": (chicago311, "v6vf-nfxy", date(2018, 7, 1), END),
}


def fetch(directory: Path, name: str):
    city, dataset, start, end = SOURCES[name]
    label = "Chicago" if city is chicago311 else "NYC"
    nyc311.fetch_aggregates(
        directory / name, start, end, source=city.SOURCE.replace("erm2-nwe9", dataset),
        catalog=city.CATALOG.replace("erm2-nwe9", dataset), terms=city.TERMS,
        dataset=f"{label} 311 Service Requests ({dataset})",
        provider="City of Chicago" if label == "Chicago" else "NYC Open Data / 311",
        timeout=180, aggregation=f"Count rows by local created_date in {label}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("source", choices=SOURCES)
    args = parser.parse_args()
    fetch(args.directory, args.source)
