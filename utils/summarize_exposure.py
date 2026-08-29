#!/usr/bin/env python3
"""Print a read-only inventory of a supported exposure SQLite database."""

import argparse
import sqlite3
from pathlib import Path


SCHEMAS = {
    "exposure-share": {
        "assets",
        "entities",
        "entity_assets",
        "taxonomies",
    },
    "legacy calculator": {"Asset", "Entity", "Taxonomy"},
}


def scalar(connection, statement):
    return connection.execute(statement).fetchone()[0]


def identify_schema(tables):
    for name, required_tables in SCHEMAS.items():
        if required_tables <= tables:
            return name
    return None


def summarize(path):
    database = Path(path)
    if not database.is_file():
        raise ValueError(f"Exposure database does not exist: {database}")

    connection = sqlite3.connect(f"file:{database.resolve()}?mode=ro", uri=True)
    try:
        integrity = scalar(connection, "PRAGMA integrity_check")
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        schema = identify_schema(tables)
        if schema is None:
            raise ValueError("Database does not contain a supported exposure schema")

        print(f"Exposure: {database}")
        print(f"Schema: {schema}")
        print(f"Integrity: {integrity}")
        if schema == "exposure-share":
            countries = ", ".join(
                row[0]
                for row in connection.execute(
                    "SELECT DISTINCT iso_3166 FROM entities ORDER BY iso_3166"
                )
            )
            print(f"Countries: {countries}")
            print(f"Entities: {scalar(connection, 'SELECT count(*) FROM entities')}")
            print(f"Asset definitions: {scalar(connection, 'SELECT count(*) FROM assets')}")
            print(
                "Entity-asset assignments: "
                f"{scalar(connection, 'SELECT count(*) FROM entity_assets')}"
            )
            print(f"Taxonomies: {scalar(connection, 'SELECT count(*) FROM taxonomies')}")
            print(f"Sources: {scalar(connection, 'SELECT count(*) FROM sources')}")
        else:
            print(f"Entities: {scalar(connection, 'SELECT count(*) FROM Entity')}")
            print(f"Assets: {scalar(connection, 'SELECT count(*) FROM Asset')}")
            print(f"Taxonomies: {scalar(connection, 'SELECT count(*) FROM Taxonomy')}")
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", help="Path to a .sqlite or .db exposure database")
    args = parser.parse_args()
    summarize(args.database)


if __name__ == "__main__":
    main()
