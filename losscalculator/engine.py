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
import os
import numpy as np
import pandas as pd
import sqlite3
from contextlib import redirect_stdout
from importlib.metadata import version
import shutil
from pathlib import Path

from exposurelib.database import SpatiaLiteExposure
from taxonomylib import Taxonomy
from losscalculator.fragility_model import FragilityModel
from losscalculator.vulnerability_model import VulnerabilityModel
from losscalculator.ground_motion import GMField, get_full_gm_field
from losscalculator.losslib import LossLib

 # Get the current logger
logger = logging.getLogger()


def input_monitor(args):
    """
    Validates command line arguments and prepares necessary input files.

    Parameters:
        args: argparse.Namespace object containing all command line arguments.

    Returns:
        dict: A dictionary containing processed paths and loaded data.
    """
    # Convert all args to a dictionary for easier access
    arg_dict = vars(args)

    # Validate command
    if arg_dict.get("command") not in ["buildingloss", "humanloss", "damage"]:
        raise ValueError(f"""Command {arg_dict.get("command")} is unknown. Should be either of
        `buildingloss`, `humanloss`, `damage`. Exiting.""")

    # Does output filepath exist?
    output_filepath = arg_dict.get("output_filepath")
    if not output_filepath:
        raise ValueError(
            f"""No output filepath provided. Please use the -o/--output-filepath option to
            provide a filepath to write the computations results to; It should match the
            extension of the given exposure input."""
        )
    else:
        output_extension = os.path.splitext(output_filepath)[1]
        exposure_extension =  os.path.splitext(arg_dict.get("exposure"))[1]
        if output_extension != exposure_extension:
            raise ValueError(
                "The exposure model and the output should have matching filepath extension."
            )
        else:
            # This makes sure one doesn't run multiple loss/damage assessments when using a CSV exposure file, as the CSV file becomes too large.
            if exposure_extension == '.csv' and os.path.exists(output_filepath) and os.path.getsize(output_filepath) > 0:
                raise ValueError(
                    "The output filepath already exists and include information."
                )

    # Validate ground-motion field
    if not arg_dict.get("ground_motion_field"):
        raise ValueError(
            f"""No ground-motion field provided. Please use the -g/--ground-motion-field option
            to provide a ground-motion field file in either CSV or HDF format."""
        )
    else:
        if not arg_dict.get("ground_motion_field").lower().endswith(
                (".csv", ".hdf", ".h5", ".hdf5")):
            raise ValueError(
                f"""Ground-motion field (option -g/--ground-motion-field must be either a CSV 
                (.csv) or HDF (.hdf, .h5, .hdf5) file."""
            )
    # Validate exposure file
    exposure_filepath = arg_dict.get("exposure")
    if not exposure_filepath:
        raise ValueError(
            f"""No exposure data provided. Please use the -e/--exposure option to provide an
            exposure file as either database or CSV format."""
        )
    if not exposure_filepath.endswith((".db", ".sqlite", ".csv")):
        raise ValueError(
            "The exposure model should either be a CSV file or a database (.sqlite or .db)."
        )

    # Validate resistance source
    resistance_source = arg_dict.get("resistance_source")
    if not resistance_source:
        raise ValueError(
            "No vulnerability/fragility model/functions provided. Please use the "
            "-r/--resistance-source option to provide either an XML file or a directory "
            "containing CSV functions."
        )
    if not ((os.path.isfile(resistance_source) and resistance_source.endswith(".xml"))
            or os.path.isdir(resistance_source)):
        raise ValueError(
            f"Invalid vulnerability/fragility source: {resistance_source}. "
            "Expected either an XML file or a directory containing CSV files."
        )

    # Validate consequence model; this is not a required input.
    if arg_dict.get("consequence_model"):
        if not arg_dict.get("consequence_model").endswith(".csv"):
            raise ValueError(
                "Only CSV format consequence models are supported."
            )

    return arg_dict

def load_exposure_file(exposure_filepath, spatialite_extension_filepath="mod_spatialite"):
    """
    Loads exposure data from either CSV or SpatiaLite DB.
    Returns a tuple (source_type, data), where source_type is 'csv' or 'db'.
    """
    suffix = Path(exposure_filepath).suffix.lower()  # includes the dot and handles uppercase

    if suffix == ".csv":
        exposure = pd.read_csv(exposure_filepath)
        REQUIRED_CSV_COLS = [
            "id", "lon", "lat", "taxonomy", "number", "structural",
            "night", "id_1", "occupancy"
        ]
        missing = [c for c in REQUIRED_CSV_COLS if c not in exposure.columns]
        if missing:
            raise ValueError(f"Exposure CSV is missing required columns: {missing}")
        source_type = "csv"

    elif suffix in (".sqlite", ".db"):
        try:
            exposure = SpatiaLiteExposure(exposure_filepath, spatialite_extension_filepath)
            exposure.connect(init_spatial_metadata=False)
        except Exception:
            raise ValueError(f"Exposure database {exposure_filepath} cannot be opened.")
        source_type = "db"

    else:
        raise ValueError(
            f"Unsupported exposure file type: {suffix}. Must be CSV or SpatiaLite DB (.sqlite/.db)."
        )

    return source_type, exposure

def process_csv_exposure(exposure_df, fragility_model, vulnerability_model, consequence_model,
                          gm_field, command):
    """
    Vectorized processing of CSV exposures.
    Returns pending inserts and aggregated losses.
    """

    pending_inserts = []
    entity_data = exposure_df[["lon", "lat", "id"]].to_numpy()
    full_gm_field = get_full_gm_field(gm_field, entity_data, method="linear")
    assets_gm_values = full_gm_field[:, 3:]
    # Find index of 'lat' column to insert after lon/lat
    lat_idx = exposure_df.columns.get_loc("lat")
    # Insert ground motion values of all types into the exposure dataframe.
    for i, col in enumerate(gm_field.im_types):
        exposure_df.insert(lat_idx + 1 + i, col, assets_gm_values[:, i])
    command_col = {"humanloss":"night", "buildingloss":"structural", "damage":"number"}
    for idx, row in exposure_df.iterrows():
        taxonomy = Taxonomy(row["taxonomy"]).get_standard_string()
        asset_gm_values = assets_gm_values[idx, :]

        if fragility_model:
            prob_of_exceed, prob_of_occurrence, im_value, im_type = fragility_model(
                taxonomy, asset_gm_values
            )

            # Construct the column headers for prob_of_occurrence
            damage_state_cols = ["no_damage"] + [f"{state}_damage" for state in
                                                 fragility_model.limit_states]

            if consequence_model is not None:
                loss_ratio = fragility_model.compute_loss_ratio_from_consequence(
                    taxonomy, prob_of_exceed, consequence_model
                )
                row_dict = row.to_dict()
                row_dict_expanded = {
                    **row_dict,
                    "command": command,
                    "im_type": im_type,
                    "im_value": im_value,
                    "loss_value": loss_ratio * row[command_col[f"{command}"]],
                    **{col: val * row[command_col[f"{command}"]] for col, val in
                       zip(damage_state_cols, prob_of_occurrence)}
                }

                pending_inserts.append(row_dict_expanded)

            else:
                row_dict = row.to_dict()
                row_dict_expanded = {
                    **row_dict,
                    "command": command,
                    "im_type": im_type,
                    "im_value": im_value,
                    **{col: val * row[command_col[f"{command}"]] for col, val in
                       zip(damage_state_cols, prob_of_occurrence)}
                }

                pending_inserts.append(row_dict_expanded)

        elif vulnerability_model:
            loss_ratio, im_value, im_type = vulnerability_model(taxonomy, asset_gm_values)
            row_dict = row.to_dict()
            row_dict_expanded = {
                **row_dict,
                "command": command,
                "im_type": im_type,
                "im_value": im_value,
                "loss_value": loss_ratio * row[command_col[f"{command}"]]
            }
            pending_inserts.append(row_dict_expanded)

    return pending_inserts


def process_db_exposure(db, fragility_model, vulnerability_model, consequence_model,
                        gm_field, command, assessment_source, hazard_source, interpolation_method):
    """
    Processes DB exposures with batch inserts.
    """
    # Prepare a list of updates
    taxonomy_updates = []
    pending_inserts = []
    losses_per_asset = []
    loss_ratio = []
    entity_count = 0
    asset_count = 0
    allowed_entities = {35253}

    logger.debug(
        """Inserting info in the `AssessmentSource` table if it doesn't already exist, using
        `insert_assessment_source()`."""
    )
    if db.get_assessment_source_id(assessment_source) is not None:
        raise Exception("Assessment source already in use. Please choose another one.")
    else:
        assessment_source_id = db.insert_assessment_source(assessment_source, "loss-calculator")
        db.connection.commit()

    logger.debug("Inserting info into the `HazardSource` table using `insert_hazard_source()`.")

    hazard_name, hazard_type = hazard_source.split(',')
    # Check if this exact hazard source already exists
    hazard_source_id = db.get_hazard_source_id(hazard_name)
    if hazard_source_id is None:
        hazard_source_id = db.insert_hazard_source(hazard_name, hazard_type)
        db.connection.commit()

    intensity_type_map = {}
    logger.debug("Building the `intensity_type_map`.")
    for intensity_type_index, intensity_type in enumerate(gm_field.im_types):
        # print('gm_field.im_types', gm_field.im_types)

        intensity_type_id = db.get_intensity_type_id(intensity_type)

        # Making sure no duplicate intensity type is inserted.
        if intensity_type_id is None:
            # TODO: I believe the same debug message should be deleted from the
            #  `exposurelib.database` as it can be confusing and not needed. This message
            #  belongs here and not there and in debug mode in a loss assessment can make
            #  confusion.
            logger.debug(
                f"""Intensity type '{intensity_type}' not found in the database. It will be
                                        inserted."""
            )
            intensity_type_id = db.insert_intensity_type(intensity_type)
        # intensity_type_map example: {0: [1, 'gmv_PGA'], 1: [2, 'gmv_SA(0.05)'], ..}
        intensity_type_map[intensity_type_index] = [intensity_type_id, intensity_type]

    logger.debug("Extracting the entities within the ground-motion field hull.")
    entity_data = GMField.get_entity_in_gmf_hull(db, gm_field)
    logger.debug(
        """Interpolating/Extracting the ground-motion values for all the entities in the
        exposure model."""
    )

    full_gm_field = get_full_gm_field(gm_field, entity_data, interpolation_method)
    logger.debug(
        """Going Through each line in the interpolated gm values and filling the
        `HazardFieldNode` table with`insert_hazard_field_intensity()`."""
    )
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

    try:
        db.connection.execute("ALTER TABLE Taxonomy ADD COLUMN GEM_taxonomy TEXT")
    except sqlite3.OperationalError:
        # Column already exists, do nothing
        pass

    asset_cursor = db.connection.cursor()
    # SQL to extract assets and GM values
    # The Query extracts each asset along with its taxonomy definition and the ground-shaking
    # intensity (for all desired types) asset experiences at its location. Query output example:
    # entity_id,	asset_count,	id,	taxonomy_string	night,	type1,	type2,	...
    # 9, 60, 4268, #/CR/LDUAL+CDH+LFC:13.0/HBET:1-3//COM////////, 0.0002467, 0.04317, 0.092, ...
    sql_statement = f"""
         SELECT entity_id, asset_count, id, taxonomy_string, number, night, structural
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
                Taxonomy.taxonomy_string, Asset.number, Asset.night, Asset.structural,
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
    if fragility_model:
        damage_states = []
        damage_state_names = []
        idx = db.insert_damage_state("Default", "no_damage")
        damage_states.append(idx)
        damage_state_names.append([idx, "no_damage"])
        for limit_state in fragility_model.limit_states:
            idx = db.insert_damage_state("Default", limit_state)
            damage_states.append(idx)
            damage_state_names.append([idx, limit_state])
        db.connection.commit()
    if fragility_model is not None:
        probabilities_per_asset = np.zeros(len(fragility_model.limit_states) + 1, dtype=float)
    else:
        probabilities_per_asset = None  # or skip entirely for vulnerability_model
    for (
            entity_id,
            number_of_assets,
            taxonomy_id,
            expanded_taxonomy,
            number,
            night,
            structural,
            *asset_gm_values,
    ) in asset_cursor.execute(sql_statement):

        taxonomy = Taxonomy(expanded_taxonomy)
        taxonomy.set_section("occupancy", "")
        standard_taxonomy = taxonomy.get_standard_string()
        taxonomy_updates.append((standard_taxonomy, taxonomy_id))
        if entity_id not in allowed_entities:
            continue

        if fragility_model:
            prob_of_exceed, prob_of_occurrence, im_value, im_type = fragility_model(standard_taxonomy, asset_gm_values)
            if consequence_model is not None:
                loss_ratio = fragility_model.compute_loss_ratio_from_consequence(standard_taxonomy, prob_of_exceed, consequence_model)

            probabilities_per_asset += prob_of_occurrence * number
        elif vulnerability_model:
            # print(f"Entity {entity_id}, taxonomy {standard_taxonomy}")
            # print("GM values passed to model:", asset_gm_values)

            loss_ratio, im_value, im_type = vulnerability_model(standard_taxonomy, asset_gm_values)

        im_type_id = db.get_intensity_type_id(im_type)

        if command == "humanloss":
            losses_per_asset.append(loss_ratio * night)
        elif command == "buildingloss":
            losses_per_asset.append(loss_ratio * structural)

        existing = db.connection.execute("""
                            SELECT intensity_type_id FROM ImpactRatio
                            WHERE entity_id=? AND taxonomy_id=?
                        """, (entity_id, taxonomy_id)).fetchall()
        if existing and any(row[0] != im_type_id for row in existing):
            raise ValueError(
                f"Conflict: entity {entity_id}, taxonomy {taxonomy_id} "
                f"already has data for intensity_type_id {existing}, "
                f"cannot insert {im_type_id}"
            )
        # Inserting
        if fragility_model:
            pending_inserts.append(
                ("damage", entity_id, taxonomy_id, im_type_id, prob_of_occurrence)
            )
        # Elif is not used here, because with a loss command and a --consequence-model, both the
        # damage and loss ratios need to be inserted.
        if vulnerability_model is not None or consequence_model is not None:
            pending_inserts.append(
                (command, entity_id, taxonomy_id, im_type_id, [loss_ratio])
            )
        asset_count += 1
        if number_of_assets == asset_count:
            if fragility_model:
                damage = np.atleast_1d(np.array(probabilities_per_asset).sum(axis=0))
                db.insert_complete_damage_assessment(entity_id, assessment_source_id,
                                                 damage, damage_states)
            if vulnerability_model is not None or consequence_model is not None:
                # Aggregate the values for the entity
                loss = np.array(losses_per_asset).sum(axis=0)
                if command == "buildingloss":
                    db.insert_complete_building_loss_assessment(entity_id,
                                                                assessment_source_id, loss)
                elif command == "humanloss":
                    db.insert_complete_human_loss_assessment(entity_id,
                                                             assessment_source_id, loss)

            # Reset values for next entity
            asset_count = 0
            entity_count += 1
            losses_per_asset = []

            if fragility_model is not None:
                probabilities_per_asset = np.zeros(len(fragility_model.limit_states) + 1,
                                                   dtype=float)

            if entity_count % 1000 == 0:
                logger.info(f"Entity {entity_count} computed at {datetime.datetime.now()}.")

        # Execute all updates in one batch
        db.connection.executemany(
            "UPDATE Taxonomy SET GEM_taxonomy = ? WHERE id = ?", taxonomy_updates
        )

    return pending_inserts, losses_per_asset

def command_line_interface():
    parser = argparse.ArgumentParser(
        description="""This program computes damage/loss for a scenario earthquake, given a
        ground-motion field for the area (CSV OpenQuake or USGS ShakeMap HDF formats), an
        exposure model representing the assets in the region of interest and
        vulnerability/fragility functions (XML file or a directory of CSV functions) that show
        the ratio of loss given an intensity measure level. In absence of a resistance model
        (vulnerability/fragility) a human or building loss can be computed provided a CSV 
        consequence file."""
    )
    parser.add_argument(
        "command",
        type=str,
        choices=["damage", "buildingloss", "humanloss"],
        help="""'damage' to run a damage assessment. 'buildingloss' to run a structural loss
        assessment, 'humanloss' to run a fatality assessment.""",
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
        "--assessment-type",
        required=True,
        type=str,
        default="Default",
        help="Unique identifier of the loss assessment run",
    )
    parser.add_argument(
        "-z",
        "--hazard-source",
        required=True,
        type=str,
        default="Default",
        help="It is a string to name the specific event and its type, separated by comma. Best"
             "if in the format of '{capital_country_name}_M{magnitude}_{year}."
             "{month in two character format}.{day in two character format},earthquake'."
             "For example: 'Turkey_M7.8_2023.02.06,earthquake'",
    )
    parser.add_argument(
        "-r",
        "--resistance-source",
        required=False,
        type=str,
        help="""Filepath to a either a fragility or vulnerability source as either an XML file
        or a folder containing CSV file functions."""
    )
    parser.add_argument(
        "-c",
        "--consequence-file",
        required=False,
        type=str,
        help="""Filepath to the consequence file used to create the vulnerability model from
        fragility model in order to perform a loss assessment."""
    )
    parser.add_argument(
        "-m",
        "--intensity-type-map",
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
        help="Filepath to either an exposure database or a CSV file.",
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
    parser.add_argument(
        "-o",
        "--output-filepath",
        required=True,
        type=str,
            help="Path the file that includes the loss/damage assessment results."
    )
    args = parser.parse_args()

    # Set logging config to print error, warning, info and debug messages to the screen
    if args.debug:
        # Set logging config to print all messages.
        logging.basicConfig(level=logging.DEBUG)
    else:
        # Set logging config to print error, warning and info messages.
        logging.basicConfig(level=logging.INFO)

    inputs = input_monitor(args)

    # Extract the arguments from the validated inputs.
    command = inputs["command"]
    interpolation_method = args.interpolation_method
    assessment_source = args.assessment_type
    hazard_source = args.hazard_source
    resistance_source = inputs["resistance_source"]
    consequence_model = args.consequence_file
    intensity_type_map_filepath = inputs["intensity_type_map"]
    gm_field_filepath = inputs["ground_motion_field"]
    exposure_filepath = inputs["exposure"]
    spatialite_extension_filepath = args.spatialite_extension
    taxonomy_map_filepath = inputs["taxonomy_map"]
    usgs_shakemap = inputs["usgs_shakemap"]
    use_avg_sa = inputs["use_avg_sa"]
    output_filepath = inputs["output_filepath"]

    start_time = datetime.datetime.now()
    logger.info(f"Start time: {start_time}.")

    logging.basicConfig(level=logging.DEBUG if command == "damage" else logging.INFO)

    if exposure_filepath.endswith((".db", ".sqlite")):
        shutil.copy(
            exposure_filepath,
            output_filepath
        )
        exposure_filepath = output_filepath

    exposure_type, exposure_data = load_exposure_file(exposure_filepath, spatialite_extension_filepath)
    consequence_model = pd.read_csv(consequence_model) if consequence_model else None

    if usgs_shakemap:
        gm_field = GMField.load_usgs_shakemap(gm_field_filepath, use_avg_sa=use_avg_sa)
        gm_field.save_to_csv(gm_field_filepath.split(".hdf")[0] + ".csv")
        logger.debug("Saved the USGS ShakeMap as CSV.")
    else:
        gm_field = GMField.load_openquake_gmf(gm_field_filepath)


    fragility_model = None
    vulnerability_model = None

    if command == 'damage' or consequence_model is not None:
        if resistance_source.endswith(".xml"):

            fragility_model = FragilityModel.load_from_xml(
                resistance_source,
                gm_field.im_types,
                intensity_type_map_filepath=intensity_type_map_filepath,
                taxonomy_map_filepath=taxonomy_map_filepath,
            )
            print('$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$$444')
            print(fragility_model.asset_category)
            print(fragility_model.limit_states)
            print(fragility_model.fragility_functions)

        else:
            fragility_model = FragilityModel.load_from_csv_dir(
                resistance_source,
                gm_field.im_types,
                intensity_type_map_filepath=intensity_type_map_filepath,
                taxonomy_map_filepath=taxonomy_map_filepath,
            )

    else:  # buildingloss / humanloss
        if os.path.isfile(resistance_source) and resistance_source.endswith(".xml"):
            vulnerability_model = VulnerabilityModel.load_from_xml(
                xml_filepath=resistance_source,
                im_types=gm_field.im_types,
                intensity_measure_map_filepath=intensity_type_map_filepath,
                taxonomy_map_filepath=taxonomy_map_filepath
            )
        else:
            vulnerability_model = VulnerabilityModel.load_from_csv_dir(
                csv_dir=resistance_source,
                im_types=gm_field.im_types,
                intensity_measure_map_filepath=intensity_type_map_filepath,
                taxonomy_map_filepath=taxonomy_map_filepath
            )

    #################################### DATABASE EXPOSURE #####################################
    if exposure_type == "db" :
        print("Exposure type:", exposure_type)
        loss_lib = LossLib(exposure_data.connection)
        loss_lib.create_tables()
        pending_inserts, losses_per_asset = process_db_exposure(exposure_data,
                                                                fragility_model,
                                                                vulnerability_model,
                                                                consequence_model, gm_field,
                                                                command, assessment_source, hazard_source, interpolation_method)
        loss_lib.bulk_insert_impact_ratios(pending_inserts)
        exposure_data.connection.commit()
        exposure_data.close()

    #################################### CSV EXPOSURE ##########################################
    else:
        print("Exposure type:", exposure_type)
        pending_inserts = process_csv_exposure(exposure_data,
                                                             fragility_model,
                                                             vulnerability_model,
                                                             consequence_model,
                                                             gm_field,
                                                             command)
        result_df = pd.DataFrame(pending_inserts)

        # Inputs used to be written at the top of the loss/damage CSV result file.
        inputs_used = {
            "command": command,
            "hazard_source": hazard_source,
            "gm_field_file": gm_field_filepath,
            "exposure_file": exposure_filepath,
            "resistance_source": resistance_source
        }

        with open(output_filepath, "w") as f:
            # Write comment lines
            for k, v in inputs_used.items():
                f.write(f"# {k}: {v}\n")

            # Write the DataFrame below the comments
            result_df.to_csv(f, index=False)

    logger.info(f"""Execution time to compute {command}: {(datetime.datetime.now() - start_time)
    }""")


if __name__ == "__main__":
    command_line_interface()
