"""Fetch public Chicago 311 counts by day without retrieving individual requests."""

import argparse
from pathlib import Path

from data.nyc311 import ROOT, fetch_aggregates, read_protocol

DIRECTORY = ROOT / "data" / "chicago311"
SOURCE = "https://data.cityofchicago.org/resource/v6vf-nfxy.json"
CATALOG = "https://data.cityofchicago.org/d/v6vf-nfxy"
TERMS = "https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html"


def fetch(output: Path) -> None:
    protocol = read_protocol()
    fetch_aggregates(output, protocol["source_start"], protocol["source_end_exclusive"], source=SOURCE, catalog=CATALOG,
                     terms=TERMS, dataset="Chicago 311 Service Requests", provider="City of Chicago",
                     aggregation="Count dataset rows by calendar day of created_date, Chicago local time.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True, help="Use a separate directory for a new snapshot.")
    fetch(parser.parse_args().output_dir)
