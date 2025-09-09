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
import os

import numpy as np
from exposurelib.database import SpatiaLiteExposure
from taxonomylib import Taxonomy

from losscalculator.fragility_model import FragilityModel
from losscalculator.vulnerability_model import VulnerabilityModel
from losscalculator.ground_motion import GMField, get_full_gm_field
from losscalculator.losslib import LossLib

 # Get the current logger
logger = logging.getLogger()


 # TODO: damage types should not be no damage. should be no_damage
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
    # TODO: How is this parameter not required??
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

    # read arguments from the command line.
    command = args.command
    interpolation_method = args.interpolation_method
    assessment_source = args.assessment_type
    hazard_source = args.hazard_source
    resistance_source = args.resistance_source
    consequence_filepath = args.consequence_file
    intensity_type_map_filepath = args.intensity_type_map
    gm_field_filepath = args.ground_motion_field
    exposure_database_filepath = args.exposure
    spatialite_extension_filepath = args.spatialite_extension
    taxonomy_map_filepath = args.taxonomy_map
    usgs_shakemap = args.usgs_shakemap
    use_avg_sa = args.use_avg_sa

    # Check for necessary command line options.
    if not (command == "buildingloss" or command == "humanloss" or command == "damage"):
        raise ValueError("Command unknown. Exiting.")

    if gm_field_filepath is None:
        raise ValueError(
            """"No ground-motion field provided. Please use the  -g/--ground-motion-field option
             to provide a ground-motion field file in either of the CSV or HDF formats."""
        )
    if exposure_database_filepath is None:

        raise ValueError(
            """No exposure data provided. Please use the `-e/--exposure` option to provide an
            exposure file as either database or CSV format."""
        )
    else:
        import shutil
        shutil.copy(
            '/home/tara/temp/loss_example/data/TUR_standard_2024-08-22-15:42:44_D:TUR-1.db2',
            exposure_database_filepath)
    if resistance_source is None:
        raise ValueError(
            """No vulnerability/fragility model/functions provided. Please use the 
            -r/--resistance-source option to provide either an XML file or a directory
            containing CSV functions."""
        )
    if not (
        (os.path.isfile(resistance_source) and resistance_source.endswith(".xml"))
        or os.path.isdir(resistance_source)
    ):
        raise ValueError(
            f"""Invalid vulnerability/fragility source: {resistance_source}. Expected either an
            XML file or a directory containing CSV files."""
        )

    start_time = datetime.datetime.now()
    logger.info(f"Start time: {start_time}.")
    if usgs_shakemap:
        gm_field = GMField.load_usgs_shakemap(gm_field_filepath, use_avg_sa=use_avg_sa)
        gm_field.save_to_csv(gm_field_filepath.split(".hdf")[0] + ".csv")
        logger.debug("Saved the USGS ShakeMap as CSV.")
    else:
        gm_field = GMField.load_openquake_gmf(gm_field_filepath)


    logger.debug("Connecting to the exposure database.")
    try:
        db = SpatiaLiteExposure(exposure_database_filepath, spatialite_extension_filepath)
        db.connect(init_spatial_metadata=False)
    except Exception:
        raise ValueError(
            f"Exposure database {exposure_database_filepath} cannot be opened. Exiting ..."
        )

    # Creating necessary loss/damage related tables.
    loss_lib = LossLib(db.connection)
    loss_lib.create_tables()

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

    # TODO : It is better to replace the `intensity_type` to write e.g. PGA instead of gmv_PGA.
    #  gmv is ground-motion Value. It might be ok for a csv header named as `gmv_PGA`, but not
    #  when the naming is used as `intensity_type` in the `IntensityType` Table in a database.
    #  One can use the DEFAULT_INTENSITY_TYPE_MAP in the vulnerability model, to find the
    #  mapping for the `intensity_type`. Or use `def _reformat_imt_from_csv_vulnerabilities`
    #  (unfortunately a staticmethod) to reformat a gmv_PGA to a PGA.
    intensity_type_map = {}
    logger.debug("Building the `intensity_type_map`.")
    for intensity_type_index, intensity_type in enumerate(gm_field.im_types):
        intensity_type_id = db.get_intensity_type_id(intensity_type)
        # Making sure no duplicate intensity type is inserted.
        if intensity_type_id is None:
            # TODO: I believe the same debug message should be deleted from the
            #  `exposurelib.database` as it can be confusing and not needed. This message
            #  belongs here nad not there and in debug mode in a loss assessment can make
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

    # Query all assets grouped by entities with an extra field indicating the structural
    # value of assets per entity (in the subquery) for easy aggregating
    computation_type_relevant_exposure_field = None
    if command == "buildingloss":
        computation_type_relevant_exposure_field = "structural"
    elif command == "humanloss":
        computation_type_relevant_exposure_field = "night"
    else:
        computation_type_relevant_exposure_field = "number"

    # The Query extracts each asset along with its taxonomy definition and the ground-shaking
    # intensity (for all desired types) asset experiences at its location. Query output example:
    # entity_id,	asset_count,	id,	taxonomy_string	night,	type1,	type2,	...
    # 9, 60, 4268, #/CR/LDUAL+CDH+LFC:13.0/HBET:1-3//COM////////, 0.0002467, 0.04317, 0.092, ...
    sql_statement = f"""
         SELECT entity_id, asset_count, id, taxonomy_string, {computation_type_relevant_exposure_field}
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
                Taxonomy.taxonomy_string, Asset.{computation_type_relevant_exposure_field},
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
    probabilities_per_asset = []

    # Iterate through the assets
    asset_cursor = db.connection.cursor()

    # Ensure the column exists (adds it if missing)
    try:
        db.connection.execute("ALTER TABLE Taxonomy ADD COLUMN GEM_taxonomy TEXT")
    except sqlite3.OperationalError:
        # Column already exists, do nothing
        pass
    allowed_entities = {86340}
    # Prepare a list of updates
    taxonomy_updates = []

    logger.debug("Going through every line of the result of a query to compute the loss.")
    for (
            entity_id,
            number_of_assets,
            taxonomy_id,
            expanded_taxonomy,
            computation_type_relevant_exposure_field,
            *asset_gm_values,
    ) in asset_cursor.execute(sql_statement):

        if entity_id not in allowed_entities:
            continue

        taxonomy = Taxonomy(expanded_taxonomy)
        taxonomy.set_section("occupancy", "")
        standard_taxonomy = taxonomy.get_standard_string()

        # Store the update for batch execution
        taxonomy_updates.append((standard_taxonomy, taxonomy_id))
################################      DAMAGE    ##########################################
        if command == 'damage' or consequence_filepath:
            fragility_model = FragilityModel(
                resistance_source,
                gm_field.im_types,
                intensity_type_map_filepath,
                taxonomy_map_filepath)
            # Initialize the damage database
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

            prob_of_exceed, prob_of_occurrence, im_value, im_type = fragility_model(
                standard_taxonomy, asset_gm_values
            )

            probabilities_per_asset.append([i * computation_type_relevant_exposure_field for i in prob_of_occurrence])

            asset_count += 1
            # Fill `ImpactRatio` table with detailed asset-related loss computation data.
            im_type_id = next(
                (v[0] for v in intensity_type_map.values() if v[1] == f"gmv_{im_type}"),
                None)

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
            sql_insert = f"""
                INSERT INTO ImpactRatio (
                    entity_id,
                    taxonomy_id,
                    intensity_type_id,
                    no_damage_ratio,
                    slight_ratio,
                    moderate_ratio,
                    extensive_ratio,
                    complete_ratio
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(entity_id, taxonomy_id) DO UPDATE SET
                    no_damage_ratio = excluded.no_damage_ratio,
                    slight_ratio = excluded.slight_ratio,
                    moderate_ratio = excluded.moderate_ratio,
                    extensive_ratio = excluded.extensive_ratio,
                    complete_ratio = excluded.complete_ratio
                """
            db.connection.execute(
                sql_insert,
                (
                    entity_id,
                    taxonomy_id,
                    im_type_id,
                    prob_of_occurrence[0],
                    prob_of_occurrence[1],
                    prob_of_occurrence[2],
                    prob_of_occurrence[3],
                    prob_of_occurrence[4],
                )
            )

            # Is the last entry for the entity reached?
            if number_of_assets == asset_count:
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
                    logger.info(f"Entity {entity_count} computed")
################################      LOSSSSSSS     ##########################################
        else: # For human/building loss assessment.
            # vulnerability_model = VulnerabilityModel.xml_or_csv(
            #     resistance_source,
            #     gm_field.im_types,
            #     intensity_measure_map_filepath=intensity_type_map_filepath,
            #     taxonomy_map_filepath=taxonomy_map_filepath
            # )
            #################################### ORRRR ###########################
            # Determine which loader to use
            if os.path.isfile(resistance_source) and resistance_source.endswith(".xml"):
                vulnerability_model = VulnerabilityModel.load_from_xml(
                    xml_filepath=resistance_source,
                    im_types=gm_field.im_types,
                    intensity_measure_map_filepath=intensity_type_map_filepath,
                    taxonomy_map_filepath=taxonomy_map_filepath
                )
            elif os.path.isdir(resistance_source):
                vulnerability_model = VulnerabilityModel.load_from_csv_dir(
                    csv_dir=resistance_source,
                    im_types=gm_field.im_types,
                    intensity_measure_map_filepath=intensity_type_map_filepath,
                    taxonomy_map_filepath=taxonomy_map_filepath
                )
            else:
                raise ValueError(
                    f"Invalid resistance source: {resistance_source}. Expected XML file or CSV directory."
                )

            loss_ratio, im_value, im_type = vulnerability_model(standard_taxonomy, asset_gm_values)
            losses_per_asset.append(loss_ratio * computation_type_relevant_exposure_field)

            insert_function = None
            if command == "humanloss":
                insert_function = db.insert_complete_human_loss_assessment
            elif command == "buildingloss":
                insert_function = db.insert_complete_building_loss_assessment

            # Fill `ImpactRatio` table with detailed asset-related loss computation data.
            im_type_id = next(
                (v[0] for v in intensity_type_map.values() if v[1] == f"gmv_{im_type}"),
                None)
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

            sql_insert = f"""
            INSERT INTO ImpactRatio (entity_id, taxonomy_id, intensity_type_id, {command}_ratio)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(entity_id, taxonomy_id) DO UPDATE SET
            {command}_ratio = excluded.{command}_ratio
            """
            db.connection.execute(sql_insert, (entity_id, taxonomy_id, im_type_id, loss_ratio))

            asset_count += 1
            # Is the last entry for the entity reached?
            if number_of_assets == asset_count:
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
    #########################################################################################
    # Execute all updates in one batch
    db.connection.executemany(
        "UPDATE Taxonomy SET GEM_taxonomy = ? WHERE id = ?", taxonomy_updates
    )

    # Create the necessary views
    for view_aggregation_type in "building", "residual", "tile":
        view_name = (
                f"view_{command}_{view_aggregation_type}_{str(assessment_source_id)}"
        )
        if command == "damage":
            db.create_damage_view(
                view_name, view_aggregation_type, assessment_source_id, damage_state_names
            )
        else:
            db.create_loss_view(
                view_name, view_aggregation_type, assessment_source_id, command
            )

    db.connection.commit()

    # Store all input parameters and runtime info for this assessment in `MetadataImpact` table.
    loss_lib.insert_metadata_impact(
        assessment_source=assessment_source,
        command=command,
        start_time=start_time,
        end_time=datetime.datetime.now(),
        hazard_source=hazard_source,  # name,type string
        ground_motion_field=os.path.abspath(gm_field_filepath),
        exposure=os.path.abspath(exposure_database_filepath),
        resistance_source=os.path.abspath(resistance_source),
        taxonomy_map=os.path.abspath(taxonomy_map_filepath) if taxonomy_map_filepath else None,
        usgs_shakemap_HDF=int(usgs_shakemap),
        consequence_file=os.path.abspath(
            consequence_filepath) if consequence_filepath else None,
        intensity_type_map=os.path.abspath(
            intensity_type_map_filepath) if intensity_type_map_filepath else None,
        use_avg_sa=int(use_avg_sa),
        interpolation_method=interpolation_method,
        spatialite_extension=os.path.abspath(spatialite_extension_filepath)
    )

    db.close()
    logger.info(f"""Execution time to compute {command}: {(datetime.datetime.now() - start_time)
    }""")


if __name__ == "__main__":
    command_line_interface()
