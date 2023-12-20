#!/usr/bin/env python3

# Copyright (c) 2020-2023:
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
import sys

import numpy as np
import pandas as pd

from losscalculator.fragility_model import FragilityModel
from losscalculator.ground_motion import GMField
from losscalculator.losslib import get_full_gm_field
from exposurelib.database import SpatiaLiteExposure
from taxonomylib import Taxonomy


VERSION_STRING = "losscalculator version 0.1"

# Add a logger printing error, warning, info and debug messages to the screen
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
logger.addHandler(logging.StreamHandler(sys.stdout))


# def damage_calculator(
#     exposure_database_filepath,
#     fragility_source,
#     intensity_measure_map_filepath,
#     gm_field: GMField,
#     taxonomy_map_filepath: str = None,
#     interpolation_method="linear",
#     assessment_source="Default",
#     use_xml_fragilities=True,
#     spatialite_extension_filepath="mod_spatialite",
# ):

def damage_calculator(
    exposure_filepath,
    exposure_format,
    fragility_source,
    intensity_measure_map_filepath,
    gm_field: GMField,
    taxonomy_map_filepath: str = None,
    interpolation_method="linear",
    result_filepath="damage_result.csv",
    output_format="gpkg",
    use_xml_fragilities=True,
    assessment_source="Default",
    aggregation_type="building",
    spatialite_extension_filepath="mod_spatialite",
):

    """
    This function computes the probabilities of occurrence (PoO) of damage states for a scenario
    earthquake, given a ground-motion field, an exposure model representing the assets in the
    region of interest and fragility functions that model the probability of exceeding defined
    damage states given a set of ground-motion values of a specific type.
    Please read the manual for more information on the inputs.
    """

    if exposure_format == "csv":
        # Here I had to name th exposure, the db to stay consistent for now
        db = pd.read_csv(exposure_filepath)
    else:  # exposure_format == "spatialite"
        # Connect to database
        try:
            db = SpatiaLiteExposure(exposure_filepath, spatialite_extension_filepath)
            db.connect(init_spatial_metadata=False)
        except Exception:
            raise ValueError(
                "Exposure database %s cannot be opened. Exiting ..." % exposure_filepath
            )

        if db.get_assessment_source_id(assessment_source) is not None:
            raise Exception("Assessment source already in use. Please choose another one.")
        else:
            assessment_source_id = db.insert_assessment_source(assessment_source, "loss-calculator")
            db.connection.commit()


    # Initialize variables.
    all_im_values = []
    all_im_types = []
    all_poes = []
    all_poos = []
    damage_by_assets = []

    # Load fragility model
    fragility_model = FragilityModel(
        fragility_source,
        gm_field.im_types,
        intensity_measure_map_filepath,
        taxonomy_map_filepath,
        use_xml_fragilities,
    )


    # Extract the entities which fall inside the ground-motion field hull
    entity_locations = GMField.get_entity_in_gmf_hull(db, gm_field)
    logger.debug("Entities within GMF hull selected")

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

    # Interpolate the ground-motion values for all the assets of the exposure model.
    # pylint: disable=E1101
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
    for (
        entity_id,
        asset_number,
        expanded_taxonomy,
        num_buildings,
        data_row,
    ) in asset_cursor.execute(sql_statement):
        taxonomy = Taxonomy(expanded_taxonomy)
        taxonomy.set_section("occupancy", "")
        standard_taxonomy = taxonomy.get_standard_string()
        prob_of_exceed, prob_of_occurrence, im_value, im_type = fragility_model(
            standard_taxonomy, full_gm_field[data_row]
        )
        probabilities_per_asset.append([i * num_buildings for i in prob_of_occurrence])
        asset_count += 1
        # Is the last entry for the entity reached?
        if asset_number == asset_count:
            # Aggregate the values for the entity
            damage = np.array(probabilities_per_asset).sum(axis=0)
            # Write the damage assessment to the database
            db.insert_complete_damage_assessment(
                entity_id, assessment_source_id, damage, damage_states
            )
            # Reset values for next entity
            asset_count = 0
            probabilities_per_asset = []
            entity_count += 1
            if entity_count % 1000 == 0:
                logger.info("Entity %d computed" % entity_count)

    # Create the necessary views
    for view_aggregation_type in "building", "residual", "tile":
        damage_view_name = (
            "view_damage_" + view_aggregation_type + "_" + str(assessment_source_id)
        )
        db.create_damage_view(
            damage_view_name, view_aggregation_type, assessment_source_id, damage_state_names
        )
        logger.info(f"Damage view {damage_view_name} created")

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
        help="Method used to interpolate the input ground-motion values over all "
        + "exposure locations (asset locations). "
        + "Options: ['linear', 'nearest', 'cubic'] (default set to linear)",
    )
    parser.add_argument(
        "-S",
        "--assessment-source",
        required=False,
        type=str,
        default="Default",
        help="Unique identifier of the damage assessment run",
    )
    parser.add_argument(
        "-f",
        "--fragility-file",
        required=False,
        type=str,
        help="Filepath to a fragility-function XML file",
    )
    parser.add_argument(
        "-c",
        "--csv-directory",
        required=False,
        type=str,
        help="File search pattern for selecting fragility-function CSV files (eg. " + "*.csv)",
    )
    parser.add_argument(
        "-m",
        "--intensity-measure-map",
        required=False,
        type=str,
        help="Filepath to the file that includes the mapping from the intensity-measure "
        + "names in the ground-motion field to the intensity-measure name used in the "
        + "fragility functions. If not provided, a default set will be used",
    )
    parser.add_argument(
        "-g",
        "--ground-motion-field",
        required=False,
        type=str,
        help="Filepath to the ground-motion values file. This file should include all the "
        + "intensity measure types that you have in your fragility functions",
    )
    parser.add_argument(
        "-u",
        "--usgs-shakemap",
        required=False,
        action="store_true",
        help="If used, the option '-g' must be pointing to a USGS "
        + "ShakeMap file in HDF5 format.",
    )
    parser.add_argument(
        "-e",
        "--exposure",
        required=False,
        type=str,
        help="Filepath to the exposure database file.",
    )
    parser.add_argument(
        "-s",
        "--spatialite-extension",
        required=False,
        type=str,
        default="mod_spatialite",
        help="Filepath of the spatialite extension (default: mod_spatialite)",
    )
    parser.add_argument(
        "-t",
        "--taxonomy-map",
        required=False,
        type=str,
        help="Filepath to the file that includes the mapping from complex taxonomy "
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
    exposure_filepath = args.exposure
    spatialite_extension_filepath = args.spatialite_extension
    taxonomy_map_filepath = args.taxonomy_map
    usgs_shakemap = args.usgs_shakemap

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
        if exposure_filepath is None:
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

        start_time = datetime.datetime.now()
        logger.info("Start time: %s" % start_time)

        if usgs_shakemap:
            gm_field = GMField.load_usgs_shakemap(gm_field_filepath)
            gm_field.save_to_csv(gm_field_filepath.split(".hdf")[0] + ".csv")
        else:
            gm_field = GMField.load_openquake_gmf(gm_field_filepath)

        damage_calculator(
            exposure_filepath,
            fragility_source,
            intensity_measure_map,
            gm_field,
            taxonomy_map_filepath,
            interpolation_method,
            assessment_source,
            use_xml_fragilities,
            spatialite_extension_filepath,
        )
        logger.info("Execution time: %s" % (datetime.datetime.now() - start_time))
    else:
        print("Command unknown. Exiting.")


if __name__ == "__main__":
    command_line_interface()
