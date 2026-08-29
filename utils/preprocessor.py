#!/usr/bin/env python3

# Copyright (C) 2020-2022:
#   Helmholtz-Zentrum Potsdam Deutsches GeoForschungsZentrum GFZ
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at
# your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see http://www.gnu.org/licenses/.

"""
Returns an exposure model along with the asset geometries as either a CSV or a database file.
Please use either `import` to import exposure data into the database or `export` to export to
an OpenQuake-compatible exposure CSV file.

Program Inputs:
---------------
`-d`, `--exposure-database`: str, required
Defines the path to an exposure model database file.
When using the import module, it points to a file where the exposure database file is to be
stored.
When using the export module, it points to an existing exposure database file from which a CSV
exposure file with header
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID, tile_id,
tile_geometry, building_id ,building_geometry` is exported.

`-g`, `--building-geometries`: str, optional
Defines the path to the file that maps the building ID (`origin-id` for a building asset
in the exposure model) from which the asset is originated to the building geometry and the tile
ID that the building centroid is located in.
Only required if there are building assets in the input exposure model; with format as below:
`origin_id;geometry;tile_id`

`-S`, `--srid`: str, optional
Defines the building geometry projection SRID. This input is only needed when the building
geometries' SRID are not 4326. All the geometries will be transformed to 4326.

`-c`, `--cells`: optional
To use 10 arc-seconds cells instead of Quadtree tiles. The cell ID starts from the north-west
corner of the world, moves east per row, and finishes at the south-east corner of the world.
First cell ID is 0, last cell ID is 8,398,079,999 (total number of cells is 8,398,080,000).

`-i`, `--import-search-pattern`: str, optional
Search pattern for the input exposure model files (e.g. `*.csv`).
It should follow the format below:
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID,origin_id`
Only required when using the import module.

`-o`, `--export-filepath`: str, optional
Defines the filepath to the output CSV exposure model file (OpenQuake compatible) with format
as below:
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID, tile_id,
tile_geometry, building_id ,building_geometry`
Only required when using the export module.

`-s`, `--spatialite-extension`: str, optional
Defines the file path of the spatialite extension. (default: mod_spatialite)

`-w`, `--overwrite`: optional
To overwrite an existing exposure model file.

How to execute:
---------------
Please check out `docs/examples/example_preprocessor/import/run_preprocessor_import.sh`
and `docs/examples/example_preprocessor/export/run_preprocessor_export.sh` for examples
on how to run the `import` and `export` commands of the `preprocessor`, respectively.
"""

import logging
import sys
import os
import argparse
import sqlite3
from exposurelib.database import SpatiaLiteExposure

# Add a logger printing error, warning, info and debug messages to the screen
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
logger.addHandler(logging.StreamHandler(sys.stdout))


def main():
    """
    Returns an exposure model along with the asset geometries as either a CSV or database file.
    """
    parser = argparse.ArgumentParser(
        description="This program imports exposure data into an exposure database "
        + "(Spatialite) from OpenQuake-style exposure data and OBM building data."
    )
    help_str = "'import' to import exposure data into the database, "
    help_str += "'export' to export to an OpenQuake-compatible exposure CSV file"
    parser.add_argument(
        "command",
        type=str,
        help=help_str,
    )
    parser.add_argument(
        "-d",
        "--exposure-database",
        required=True,
        type=str,
        help="File path to the exposure model database file (Required)",
    )
    parser.add_argument(
        "-i",
        "--import-search-pattern",
        required=False,
        type=str,
        help="Search pattern for the input exposure model files for importing (e.g. '*.csv')",
    )
    parser.add_argument(
        "-o",
        "--export-filepath",
        required=False,
        type=str,
        help="File path to the exposure model CSV file",
    )
    parser.add_argument(
        "-g",
        "--building-geometries",
        required=False,
        type=str,
        help="File path of the Geopackage file with building geometries (in EPSG:4326) "
        + "with the table name given in the '-t' option and the building-ID field given "
        + "in the `-f` option",
    )
    parser.add_argument(
        "-f",
        "--field-name-osm-id",
        required=False,
        type=str,
        help="Field name in the table (`-t` option) of the building GeoPackage file "
        + "containing the building IDs",
    )
    parser.add_argument(
        "-t",
        "--table-name",
        required=False,
        type=str,
        help="Name of the table with the building information in the building GeoPackage file",
    )
    parser.add_argument(
        "-w",
        "--overwrite",
        required=False,
        action="store_true",
        help="Overwrite the existing exposure database file",
    )
    parser.add_argument(
        "-s",
        "--spatialite-extension",
        required=False,
        type=str,
        default="mod_spatialite",
        help="File path of the spatialite extension (default: mod_spatialite)",
    )

    args = parser.parse_args()

    command = args.command
    exposure_database = args.exposure_database
    export_filepath = args.export_filepath
    import_search_pattern = args.import_search_pattern
    building_geometries_filepath = args.building_geometries
    building_table_name = args.table_name
    building_osm_id = args.field_name_osm_id
    overwrite_exposure_database = args.overwrite
    spatialite_filepath = args.spatialite_extension

    if command == "import":
        if os.path.exists(exposure_database):
            if overwrite_exposure_database:
                os.remove(exposure_database)
            else:
                logger.warning("Database exists. Exiting ...")
                exit()
        db = SpatiaLiteExposure(exposure_database, spatialite_filepath)
        try:
            db.connect()
        except sqlite3.OperationalError:
            logger.warning("Spatialite extension cannot be loaded. Exiting ...")
            exit()
        db.import_exposure_from_csv(
            import_search_pattern,
            building_geometries_filepath,
            building_table_name,
            building_osm_id,
        )
    elif command == "export":
        db = SpatiaLiteExposure(exposure_database, spatialite_filepath)
        try:
            db.connect(init_spatial_metadata=False)
        except sqlite3.OperationalError:
            logger.warning("Spatialite extension cannot be loaded. Exiting ...")
            exit()
        db.export_augmented_exposure_to_csv(export_filepath)


if __name__ == "__main__":
    main()
