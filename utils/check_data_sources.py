#!/usr/bin/env python3
"""Validate loss-calculator input data without modifying it."""

import argparse
import csv
import sqlite3
from pathlib import Path

EXPOSURE_SCHEMAS = (
    {"Asset", "Entity", "Taxonomy"},
    {"assets", "entities", "entity_assets", "taxonomies"},
)


def require_file(value, label, suffixes):
    path = Path(value)
    if not path.is_file():
        raise ValueError(f"{label} does not exist or is not a file: {path}")
    if path.suffix.lower() not in suffixes:
        expected = ", ".join(sorted(suffixes))
        raise ValueError(f"{label} must use one of these extensions: {expected}")
    if path.stat().st_size == 0:
        raise ValueError(f"{label} is empty: {path}")
    return path


def check_exposure(value):
    path = require_file(value, "Exposure source", {".csv", ".db", ".sqlite"})
    if path.suffix.lower() == ".csv":
        required = {
            "id",
            "lon",
            "lat",
            "taxonomy",
            "number",
            "structural",
            "night",
            "id_1",
            "occupancy",
        }
        missing = required - set(read_header(path))
        if missing:
            raise ValueError(f"Exposure CSV is missing columns: {sorted(missing)}")
        print(f"OK exposure: {path}")
        return
    connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise ValueError(f"Exposure database failed its integrity check: {integrity}")
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        if not any(schema <= tables for schema in EXPOSURE_SCHEMAS):
            raise ValueError("Exposure database does not contain a supported exposure schema")
    finally:
        connection.close()
    print(f"OK exposure: {path}")


def read_header(path):
    with path.open(newline="", encoding="utf-8-sig") as source:
        return next(csv.reader(source), [])


def check_ground_motion(value):
    path = require_file(value, "Ground-motion source", {".csv", ".h5", ".hdf", ".hdf5"})
    if path.suffix.lower() == ".csv":
        header = read_header(path)
        if not {"lon", "lat"} <= set(header):
            raise ValueError("Ground-motion CSV must contain lon and lat columns")
        if not any(column.startswith("gmv_") for column in header):
            raise ValueError("Ground-motion CSV must contain at least one gmv_ column")
    print(f"OK ground motion: {path}")


def check_resistance(value):
    path = Path(value)
    if path.is_dir():
        if not any(path.glob("*.csv")):
            raise ValueError(f"Resistance directory contains no CSV files: {path}")
    else:
        require_file(value, "Resistance source", {".xml"})
    print(f"OK resistance: {path}")


def check_taxonomy_map(value):
    path = require_file(value, "Taxonomy map", {".csv"})
    header = set(read_header(path))
    if "taxonomy" not in header:
        raise ValueError("Taxonomy map must contain a taxonomy column")
    print(f"OK taxonomy map: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exposure", required=True, action="append")
    parser.add_argument("--ground-motion", required=True)
    parser.add_argument("--resistance", required=True)
    parser.add_argument("--taxonomy-map", required=True)
    args = parser.parse_args()

    for exposure in args.exposure:
        check_exposure(exposure)
    check_ground_motion(args.ground_motion)
    check_resistance(args.resistance)
    check_taxonomy_map(args.taxonomy_map)


if __name__ == "__main__":
    main()
