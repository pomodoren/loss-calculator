#!/usr/bin/env python3

# Copyright (c) 2022-2025:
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
from importlib.metadata import version

import numpy as np
from exposurelib.database import SpatiaLiteExposure
from taxonomylib import Taxonomy

from losscalculator import VulnerabilityModel, GMField, get_full_gm_field

# Get the current logger
logger = logging.getLogger()


def loss_calculator(
    command: str,
    exposure_database_filepath: str,
    vulnerability_source: str,
    intensity_measure_map_filepath: str,
    gm_field: GMField,
    taxonomy_map_filepath: str = None,
    interpolation_method: str = "linear",
    assessment_source: str = "Default",
    use_xml_vulnerability_functions: bool = True,
    spatialite_extension_filepath: str = "mod_spatialite",
):
    """
    This function computes the loss ratio of each asset for a scenario earthquake, given a
    ground-motion field, an exposure model representing the assets in the region of interest and
    vulnerability functions that model the ratio of loss given a set of ground-motion values of
    a specific type. Please read the manual for more information on the inputs.
    """

    # Check if correct command was given. Exit otherwise.
    if not ((command == "humanloss") or (command == "buildingloss")):
        raise ValueError("Command must be either `humanloss` or `buildingloss`.")

    # Load vulnerability model
    vulnerability_model = VulnerabilityModel(
        vulnerability_source,
        gm_field.im_types,
        intensity_measure_map_filepath,
        taxonomy_map_filepath,
        use_xml_vulnerability_functions,
    )

    # Connect to the exposure database
    try:
        db = SpatiaLiteExposure(exposure_database_filepath, spatialite_extension_filepath)
        db.connect(init_spatial_metadata=False)
    except Exception:
        raise ValueError(
            f"Exposure database {exposure_database_filepath} cannot be opened. Exiting ..."
        )

    if db.get_assessment_source_id(assessment_source) is not None:
        raise Exception("Assessment source already in use. Please choose another one.")
    else:
        assessment_source_id = db.insert_assessment_source(assessment_source, "loss-calculator")
        db.connection.commit()

    # Store the given ground-motion field
    hazard_source_id = db.insert_hazard_source("name", "earthquake")

    intensity_type_map = {}
    for intensity_type_index, intensity_type in enumerate(gm_field.im_types):
        intensity_type_id = db.get_intensity_type_id(intensity_type)
        if intensity_type_id is None:
            intensity_type_id = db.insert_intensity_type(intensity_type)
        intensity_type_map[intensity_type_index] = [intensity_type_id, intensity_type]

    # Extract the entities which fall inside the ground-motion field hull
    entity_data = GMField.get_entity_in_gmf_hull(db, gm_field)
    logger.debug("Entities within GMF hull selected")

    # Interpolate the ground-motion values for all the assets of the exposure model.
    full_gm_field = get_full_gm_field(gm_field, entity_data, interpolation_method)

    for longitude, latitude, entity_id, *ground_motion_data in full_gm_field:
        hazard_field_node_id = db.insert_hazard_field_node(
            hazard_source_id,
            longitude,
            latitude,
            entity_id=entity_id,
        )
        for intensity_type_index, intensity_value in enumerate(ground_motion_data):
            db.insert_hazard_field_intensity(
                hazard_field_node_id,
                intensity_type_map[intensity_type_index][0],
                intensity_value,
            )
    db.connection.commit()

    # Query all assets grouped by entities with an extra field indicating the structural
    # value of assets per entity (in the subquery) for easy aggregating
    relevant_exposure_field = None
    if command == "buildingloss":
        relevant_exposure_field = "structural"
    elif command == "humanloss":
        relevant_exposure_field = "night"

    sql_statement = f"""
         SELECT entity_id, asset_count, id, taxonomy_string, {relevant_exposure_field}
         """
    for intensity_type_index in intensity_type_map:
        sql_line = f"""
            , MAX(
                CASE intensity_type_id
                WHEN {intensity_type_map[intensity_type_index][0]}
                THEN intensity_value ELSE NULL END
            ) AS type{intensity_type_map[intensity_type_index][0]}
            """
        sql_statement += sql_line
    sql_statement += f"""
        FROM
        (
            SELECT Asset.entity_id, AssetCount.asset_count, Taxonomy.id,
                Taxonomy.taxonomy_string, Asset.{relevant_exposure_field},
                HazardFieldIntensity.intensity_type_id, HazardFieldIntensity.intensity_value
            FROM Asset
            INNER JOIN Taxonomy ON Asset.taxonomy_id = Taxonomy.id
            INNER JOIN HazardFieldNode ON Asset.entity_id = HazardFieldNode.entity_id
            INNER JOIN HazardFieldIntensity
                ON HazardFieldNode.id = HazardFieldIntensity.hazard_field_node_id
            INNER JOIN
            (
                SELECT Asset.entity_id, COUNT(Asset.entity_id) AS asset_count
                FROM Asset
                GROUP BY Asset.entity_id
            ) AS AssetCount
            ON AssetCount.entity_id = Asset.entity_id
            ORDER BY Asset.entity_id
        )
        GROUP BY entity_id, id
        """

    entity_count = 0
    asset_count = 0
    losses_per_asset = []
    # Iterate through the assets
    asset_cursor = db.connection.cursor()
    insert_function = None
    if command == "humanloss":
        insert_function = db.insert_complete_human_loss_assessment
    elif command == "buildingloss":
        insert_function = db.insert_complete_building_loss_assessment

    # TODO: Find a better name for data_row; data_row basically is the intensity value of all
    #  intensity types
    for (
        entity_id,
        asset_number,
        taxonomy_id,
        expanded_taxonomy,
        loss_value,
        *data_row,
    ) in asset_cursor.execute(sql_statement):
        taxonomy = Taxonomy(expanded_taxonomy)
        taxonomy.set_section("occupancy", "")
        standard_taxonomy = taxonomy.get_standard_string()
        loss_ratio, im_value, im_type = vulnerability_model(standard_taxonomy, data_row)
        losses_per_asset.append(loss_ratio * loss_value)
        asset_count += 1
        # Is the last entry for the entity reached?
        if asset_number == asset_count:
            # Aggregate the values for the entity
            loss = np.array(losses_per_asset).sum(axis=0)
            # Write losses to `BuildingLoss` table of the risk database
            insert_function(entity_id, assessment_source_id, loss)
            # Reset values for next entity
            asset_count = 0
            entity_count += 1
            losses_per_asset = []
            if entity_count % 1000 == 0:
                logger.info(f"Entity {entity_count} computed.")

    # Create the necessary views
    # Building
    db.create_loss_view(
        view_name=f"view_{command}_building_{assessment_source_id}",
        entity="building",
        assessment_source_id=assessment_source_id,
        loss_calculation_type=command,
    )
    db.connection.commit()

    # Residual
    db.create_loss_view(
        view_name=f"view_{command}_residual_{assessment_source_id}",
        entity="residual",
        assessment_source_id=assessment_source_id,
        loss_calculation_type=command,
    )
    db.connection.commit()

    # Aggregation
    db.create_loss_view(
        view_name=f"view_{command}_tile_{assessment_source_id}",
        entity="tile",
        assessment_source_id=assessment_source_id,
        loss_calculation_type=command,
    )
    db.connection.commit()

    # Close the database
    db.close()


def command_line_interface():
    parser = argparse.ArgumentParser(
        description="This program computes the loss ratio of each asset "
        + "for a scenario earthquake, given a ground-motion field "
        + "for the area, an exposure model representing the assets in the region "
        + "of interest and vulnerability functions that show the ratio of loss "
        + "given an intensity measure level."
    )

    parser.add_argument(
        "command",
        type=str,
        help="'buildingloss' to run a structural loss assessment, 'humanloss' to run a human"
        + " loss assessment.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f'loss-calculator v{version("losscalculator")}',
        help="Output version information.",
    )
    parser.add_argument(
        "-d",
        "--debug",
        action="store_true",
        help="Increases output verbosity from info messages to debug messages",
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
        required=True,
        type=str,
        default="Default",
        help="Unique identifier of the damage assessment run",
    )
    parser.add_argument(
        "-v",
        "--vulnerability-file",
        required=False,
        type=str,
        help="Filepath to a vulnerability-function XML file",
    )
    parser.add_argument(
        "-m",
        "--intensity-measure-map",
        required=False,
        type=str,
        help="Filepath to the file that includes the mapping from the intensity-measure "
        + "names in the ground-motion field to the intensity-measure name used in the "
        + "vulnerability functions. If not provided, a default set will be used",
    )
    parser.add_argument(
        "-g",
        "--ground-motion-field",
        required=False,
        type=str,
        help="Filepath to the ground-motion values file. This file should include all the "
        + "intensity measure types that you have in your vulnerability functions",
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
        "-a",
        "--use-avg-sa",
        action="store_true",
        help="""
        Currently only used with option `-u`. If enabled, SA(1.5) & SA(2.0) are computed by
        geometric mean over 10 logarithmically spaced subperiods ranging from 0.2*T to 1.5*T,
        each of which is computed by linear interpolation in log-log space from the provided SA
        values at various periods (0.3,0.6,1.0 & 3.0) by the USGS ShakeMap.""",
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
        + "strings to simple taxonomy strings as provided by the vulnerability "
        + "functions. If not provided, taxonomies will be passed directly to "
        + "the vulnerability functions.",
    )
    args = parser.parse_args()

    # Set logging config to print error, warning, info and debug messages to the screen
    if args.debug:
        # Set logging config to print all messages.
        logging.basicConfig(level=logging.DEBUG)
    else:
        # Set logging config to print error, warning and info messages.
        logging.basicConfig(level=logging.INFO)

    # read arguments from command line.
    command = args.command
    interpolation_method = args.interpolation_method
    assessment_source = args.assessment_source
    vulnerability_source = args.vulnerability_file
    intensity_measure_map = args.intensity_measure_map
    gm_field_filepath = args.ground_motion_field
    exposure_database_filepath = args.exposure
    spatialite_extension_filepath = args.spatialite_extension
    taxonomy_map_filepath = args.taxonomy_map
    usgs_shakemap = args.usgs_shakemap
    use_avg_sa = args.use_avg_sa

    # Check for necessary command line options.
    if not (command == "buildingloss" or command == "humanloss"):
        raise ValueError("Command unknown. Exiting.")

    if gm_field_filepath is None:
        raise ValueError(
            "No ground-motion field provided. Please use the "
            + "-g/--ground-motion-field option to provide a ground-motion field file."
        )
    if exposure_database_filepath is None:
        raise ValueError(
            "No exposure data provided. Please use the "
            + "-e/--exposure option to provide an exposure-database file."
        )
    use_xml_vulnerabilities = False
    if vulnerability_source is None:
        raise ValueError(
            "No vulnerability functions provided. Please use the "
            + "-v/--vulnerability-file option to provide a vulnerability-function "
            + "file or -c/--csv-directory option to provide a directory containing "
            + "vulnerability functions as CSV files."
        )

    start_time = datetime.datetime.now()
    logger.info(f"Start time: {start_time}.")

    if usgs_shakemap:
        gm_field = GMField.load_usgs_shakemap(gm_field_filepath, use_avg_sa=use_avg_sa)
        gm_field.save_to_csv(gm_field_filepath.split(".hdf")[0] + ".csv")
    else:
        gm_field = GMField.load_openquake_gmf(gm_field_filepath)
    print("gm_field.im_types: ", gm_field.im_types)
    loss_calculator(
        command,
        exposure_database_filepath,
        vulnerability_source,
        intensity_measure_map,
        gm_field,
        taxonomy_map_filepath,
        interpolation_method,
        assessment_source,
        use_xml_vulnerabilities,
        spatialite_extension_filepath,
    )
    logger.info(f"Execution time: {(datetime.datetime.now() - start_time)}")


if __name__ == "__main__":
    command_line_interface()
