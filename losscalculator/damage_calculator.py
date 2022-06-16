#!/usr/bin/env python3

# Copyright (c) 2020-2022:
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


import logging
import argparse
import datetime
import os
import sys

import numpy as np

from .fragility_model import FragilityModel
from .ground_motion import GMField
from .losslib import get_full_gm_field
from exposurelib.database import ExposureDatabase


VERSION_STRING = "losscalculator version 0.1"

# Add a logger printing error, warning, info and debug messages to the screen
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
logger.addHandler(logging.StreamHandler(sys.stdout))


def damage_calculator(
    exposure_database_filepath,
    fragility_source,
    intensity_measure_map_filepath,
    gm_field: GMField,
    taxonomy_map_filepath: str = None,
    interpolation_method="linear",
    assessment_source="Default",
    use_xml_fragilities=True,
    spatialite_extension_filepath="mod_spatialite",
):
    """
    This function computes the probabilities of occurrence (PoO) of damage states for a scenario
    earthquake, given a ground-motion field, an exposure model representing the assets in the
    region of interest and fragility functions that model the probability of exceeding defined
    damage states given a set of ground-motion values of a specific type.
    Please read the manual for more information on the inputs.
    """

    # Load fragility model
    fragility_model = FragilityModel(
        fragility_source,
        gm_field.im_types,
        intensity_measure_map_filepath,
        taxonomy_map_filepath,
        use_xml_fragilities,
    )

    # Connect to database
    try:
        db = ExposureDatabase(exposure_database_filepath, spatialite_extension_filepath)
        db.connect(init_spatial_metadata=False)
    except Exception:
        raise ValueError(
            "Exposure database %s cannot be opened. Exiting ..." % exposure_database_filepath
        )

    if db.get_assessment_source_id(assessment_source) is not None:
        raise Exception("Assessment source already in use. Please choose another one.")
    else:
        assessment_source_id = db.insert_assessment_source(assessment_source, "loss-calculator")
        db.connection.commit()

    # Initialize the damage database
    damage_states = []
    damage_state_names = []
    # pylint: disable=E1111
    idx = db.insert_damage_state("Default", "no damage")
    damage_states.append(idx)
    damage_state_names.append([idx, "no_damage"])
    for limit_state in fragility_model.limit_states:
        idx = db.insert_damage_state("Default", limit_state)
        damage_states.append(idx)
        damage_state_names.append([idx, limit_state])
    db.connection.commit()

    # Create and fill temporary table with ground-motion values for each entity
    sql_statement = "DROP TABLE IF EXISTS GMField"
    db.connection.execute(sql_statement)
    sql_statement = "CREATE TABLE GMField ("
    sql_statement += "entity_id    INTEGER, "
    sql_statement += "gm_data_row  INTEGER)"
    db.connection.execute(sql_statement)
    logger.debug("Table GMField created")

    # Extract the entity locations that overlap with the ground-motion field
    [lon_min, lon_max, lat_min, lat_max] = gm_field.get_extent()
    sql_statement = "SELECT "
    sql_statement += "X(ST_Centroid(geom)) AS lon, "
    sql_statement += "Y(ST_Centroid(geom)) AS lat, "
    sql_statement += "id "
    sql_statement += "FROM Entity "
    sql_statement += "WHERE lon >= %f " % lon_min
    sql_statement += "AND lon <= %f " % lon_max
    sql_statement += "AND lat >= %f " % lat_min
    sql_statement += "AND lat <= %f" % lat_max
    db.cursor.execute(sql_statement)
    entity_locations = np.array(db.cursor.fetchall())

    # Interpolate the ground-motion values for all the assets of the exposure model.
    full_gm_field = get_full_gm_field(
        gm_field.data, entity_locations[:, 0], entity_locations[:, 1], interpolation_method
    )
    for entity_idx, entity in enumerate(entity_locations):
        sql_statement = "INSERT INTO GMField "
        sql_statement += "(entity_id, gm_data_row) "
        sql_statement += "VALUES (%d, %d)" % (entity[2], entity_idx)
        db.cursor.execute(sql_statement)
    db.connection.commit()

    # Query all assets grouped by entities with an extra field indicating the number of assets
    # per entity (in the subquery) for easy aggregating
    sql_statement = """
        SELECT Asset.entity_id, Counting.asset_count,
            Taxonomy.taxonomy_string, Asset.number, GMField.gm_data_row
        FROM Asset
        INNER JOIN Taxonomy ON Asset.taxonomy_id = Taxonomy.id
        INNER JOIN GMField ON Asset.entity_id = GMField.entity_id
        INNER JOIN
        (
            SELECT Asset.entity_id, COUNT(Asset.entity_id) as asset_count
            FROM Asset
            GROUP BY Asset.entity_id
        ) AS Counting
        ON Counting.entity_id = Asset.entity_id
        ORDER BY Asset.entity_id
        """
    entity_count = 0
    asset_count = 0
    probabilities_per_asset = []
    # Iterate through the assets
    asset_cursor = db.connection.cursor()
    for asset in asset_cursor.execute(sql_statement):
        taxonomy = asset[2]
        num_buildings = float(asset[3])
        data_row = int(asset[4])
        prob_of_exceed, prob_of_occurrence, im_value, im_type = fragility_model(
            taxonomy,
            full_gm_field[data_row],
        )
        probabilities_per_asset.append([i * num_buildings for i in prob_of_occurrence])
        asset_count += 1
        # Is the last entry for the entity reached?
        if asset[1] == asset_count:
            # Aggregate the values for the entity
            damage = np.array(probabilities_per_asset).sum(axis=0)
            # Write the damage assessment to the database
            db.insert_complete_damage_assessment(
                asset[0], assessment_source_id, damage, damage_states
            )
            # Reset values for next entity
            asset_count = 0
            probabilities_per_asset = []
            entity_count += 1
            if entity_count % 1000 == 0:
                logger.info("Entity %d computed" % entity_count)

    # Create the necessary views
    for idx, name in damage_state_names:
        db.create_damage_view(
            "building_" + str(assessment_source_id) + "_" + str(name),
            "building",
            assessment_source_id,
            idx,
        )
        db.create_damage_view(
            "residual_" + str(assessment_source_id) + "_" + str(name),
            "residual",
            assessment_source_id,
            idx,
        )
        db.create_damage_view(
            "tile_" + str(assessment_source_id) + "_" + str(name),
            "tile",
            assessment_source_id,
            idx,
        )

    # Commit all damage assessments and close
    db.connection.commit()
    db.close()


def command_line_interface():

    parser = argparse.ArgumentParser(
        description="This program computes the probabilities of occurrence of different "
        + "damage states for a scenario earthquake, given a ground-motion field "
        + "for the area, an exposure model representing the assets in the region "
        + "of interest and fragility functions that show the probability of "
        + "exceeding a set of damage states, given an intensity measure level."
    )
    parser.add_argument(
        "command",
        type=str,
        help="'damage' to run a damage assessment, "
        + "'version' to output the version information.",
    )
    parser.add_argument(
        "-i",
        "--interpolation-method",
        required=False,
        type=str,
        default="linear",
        choices=["linear", "cubic", "nearest"],
        help="method used to interpolate the input ground-motion values over all "
        + "the exposure locations (asset locations). "
        + "Options: ['linear', 'nearest', 'cubic'] (default set to linear)",
    )
    parser.add_argument(
        "-S",
        "--assessment-source",
        type=str,
        default="Default",
        help="Unique identifier of the damage assessment run.",
    )
    parser.add_argument(
        "-f",
        "--fragility-file",
        required=False,
        type=str,
        help="file path to a fragility-function XML file",
    )
    parser.add_argument(
        "-c",
        "--csv-directory",
        required=False,
        type=str,
        help="path name of the directory containing fragility functions as CSV files (*.csv)",
    )
    parser.add_argument(
        "-m",
        "--intensity-measure-map",
        required=False,
        type=str,
        help="file path to the file that includes the mapping from the intensity-measure "
        + "names in the ground-motion field to the intensity-measure name used in the "
        + "fragility functions. If not provided, a default set will be used",
    )
    parser.add_argument(
        "-g",
        "--ground-motion-field",
        required=False,
        type=str,
        help="path to the ground-motion values file. This file should include all the "
        + "intensity measure types that you have in your fragility functions",
    )
    parser.add_argument(
        "-e",
        "--exposure",
        required=False,
        type=str,
        help="path to the exposure database file.",
    )
    parser.add_argument(
        "-s",
        "--spatialite-extension",
        required=False,
        type=str,
        default="mod_spatialite",
        help="File path of the spatialite extension (default: mod_spatialite)",
    )
    parser.add_argument(
        "-r",
        "--results",
        required=False,
        type=str,
        default="damage_result.gpkg",
        help="path to the file to write the results to (default: damage_result.gpkg) ",
    )
    parser.add_argument(
        "-o",
        "--output-format",
        required=False,
        type=str,
        default="gpkg",
        choices=["gpkg", "csv"],
        help="format of the result output, either Geopackage ('gpkg') or comma-separated "
        + "values file ('csv'). Output to Geopackage only works without option '-a'."
        + "Options: ['gpkg', 'csv'] (default: 'gpkg')",
    )
    parser.add_argument(
        "-w",
        "--overwrite",
        required=False,
        action="store_true",
        help="overwrite result file if it already exists",
    )
    parser.add_argument(
        "-a",
        "--aggregation",
        required=False,
        type=str,
        default="building",
        choices=["no", "building", "tile"],
        help="type of result aggregation. 'no' provides detailed results for debugging "
        + "and does not work with output to Geopackage files ('-o gpkg).",
    )
    parser.add_argument(
        "-t",
        "--taxonomy-map",
        required=False,
        type=str,
        help="file path to the file that includes the mapping from complex taxonomy "
        + "strings to simple taxonomy strings as provided by the fragility "
        + "functions. If not provided, taxonomies will be passed directly to "
        + "the fragility functions.",
    )
    args = parser.parse_args()

    # read arguments from command line.
    command = args.command
    interpolation_method = args.interpolation_method
    assessment_source = args.assessment_source
    fragility_source = args.fragility_file
    csv_directory = args.csv_directory
    intensity_measure_map = args.intensity_measure_map
    gm_field_filepath = args.ground_motion_field
    exposure_database_filepath = args.exposure
    spatialite_extension_filepath = args.spatialite_extension
    result_filepath = args.results
    output_format = args.output_format
    overwrite_result_file = args.overwrite
    aggregation_type = args.aggregation
    taxonomy_map_filepath = args.taxonomy_map

    if command == "version":
        print(VERSION_STRING)
    elif command == "damage":
        # Check for necessary command line options
        if gm_field_filepath is None:
            print(
                "Error: No ground-motion field provided. Please use the "
                + "-g/--ground-motion-field option to provide a ground-motion field file."
            )
            exit()
        if exposure_database_filepath is None:
            print(
                "Error: No exposure data provided. Please use the "
                + "-e/--exposure option to provide an exposure-database file."
            )
            exit()
        use_xml_fragilities = True
        if fragility_source is not None:
            if csv_directory is not None:
                print("-f option given, ignoring -c option.")
        else:
            if csv_directory is not None:
                fragility_source = csv_directory
                use_xml_fragilities = False
            else:
                print(
                    "Error: No fragility functions provided. Please use the "
                    + "-f/--fragility-file option to provide a fragility-function file or "
                    + "-c/--csv-directory option to provide a directory containing "
                    + "fragility functions as CSV files."
                )
                exit()
        if output_format == "gpkg" and aggregation_type == "no":
            print("Error: Cannot output to Geopackage file without aggregation (-a option). ")
            exit()
        if os.path.exists(result_filepath):
            if not overwrite_result_file:
                print(
                    "Error: The result file exists. Please choose another file name or set "
                    + "--overwrite to overwrite the existing result file."
                )
                exit()
            else:
                os.remove(result_filepath)

        start_time = datetime.datetime.now()
        print(start_time)

        gm_field = GMField.load_from_csv(gm_field_filepath)

        damage_calculator(
            exposure_database_filepath,
            fragility_source,
            intensity_measure_map,
            gm_field,
            taxonomy_map_filepath,
            interpolation_method,
            assessment_source,
            use_xml_fragilities,
            spatialite_extension_filepath,
        )
        print("Execution time of the script", (datetime.datetime.now() - start_time))
    else:
        print("Command unknown. Exiting.")


if __name__ == "__main__":
    command_line_interface()
