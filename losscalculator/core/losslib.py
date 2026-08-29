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


import csv
import logging

logger = logging.getLogger(__name__)


class LossLib:
    def __init__(self, connection):
        self.connection = connection

    def create_tables(self):
        """
        Creates the necessary tables in the database depending on the damage/loss assessment.
        These are:
            ImpactRatio:
                This table provides detailed information on the damage and loss ratios at each
                asset location.

            MetadataImpact:
                Stores metadata for each loss or damage assessment run. The purpose is to keep a
                complete record of the exact input parameters and execution times for
                reproducibility and traceability.

                Columns:
                - id: Auto-increment primary key for each run.
                - assessment_source: Unique identifier for the assessment run.
                - command: Type of assessment ('damage', 'buildingloss', or 'humanloss').
                - start_time: Timestamp when the computation started.
                - end_time: Timestamp when the computation finished.
                - hazard_source: Name and type of hazard used
                  (e.g., 'Turkey_M7.8_2023,earthquake').
                - ground_motion_field: Path to the ground-motion field file used.
                - exposure: Path to the exposure database file used.
                - resistance_source: Path to the fragility or vulnerability model source (XML or
                  CSV folder).
                - taxonomy_map: Path to taxonomy mapping file, if any.
                - usgs_shakemap_HDF: 0/1 flag indicating whether a USGS ShakeMap in HDF format
                  was used. Please note that if the USGS shakemap (saved as CSV file) is used in
                  a computation, this flag will be 0.
                - consequence_file: Path to the consequence file used to create the
                  vulnerability model from the fragility model.
                - intensity_type_map: Path to intensity-type mapping file, if any.
                - use_avg_sa: 0/1 flag whether SA(1.5) & SA(2.0) were averaged over subperiods
                  (only used with USGS ShakeMap).
                - interpolation_method: Method used for interpolating GM values.
                - spatialite_extension: Path to the SpatiaLite extension used.

        """
        # Create table `HumanLossRatio`, `BuildingLossRatio`, `DamageRatio`.
        sql_statement = """
        CREATE TABLE IF NOT EXISTS ImpactRatio (
            entity_id           INTEGER,
            taxonomy_id         INTEGER,
            intensity_type_id   INTEGER,
            humanloss_ratio     REAL,
            buildingloss_ratio  REAL,
            no_damage_ratio     REAL,
            slight_ratio        REAL,
            moderate_ratio      REAL,
            extensive_ratio     REAL,
            complete_ratio      REAL,
            PRIMARY KEY (entity_id, taxonomy_id)
        );
            """
        self.connection.executescript(sql_statement)
        logger.debug("Table `ImpactRatio` created.")

        # Older exposure databases predate hazard provenance and loss-result tables. Add the
        # missing part of the exposurelib schema without recreating or altering exposure data.
        existing_tables = {
            row[0]
            for row in self.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS BuildingLoss (
                assessment_id INTEGER,
                loss_structural REAL
            );
            CREATE TABLE IF NOT EXISTS HumanLoss (
                assessment_id INTEGER,
                fatality_night REAL
            );
            CREATE TABLE IF NOT EXISTS HazardSource (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                hazard_type TEXT,
                comment TEXT
            );
            CREATE TABLE IF NOT EXISTS IntensityType (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                intensity_type TEXT UNIQUE,
                comment TEXT
            );
            CREATE TABLE IF NOT EXISTS HazardFieldIntensity (
                hazard_field_node_id INTEGER,
                intensity_type_id INTEGER,
                intensity_value REAL
            );
            """)
        if "HazardFieldNode" not in existing_tables:
            self.connection.executescript("""
                CREATE TABLE HazardFieldNode (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hazard_source_id INTEGER,
                    entity_id INTEGER
                );
                SELECT AddGeometryColumn('HazardFieldNode', 'geom', 4326, 'POINT', 'XY');
                CREATE INDEX idx_hazardfieldnode_hazardsourceid
                    ON HazardFieldNode(hazard_source_id);
                CREATE INDEX idx_hazardfieldnode_entityid ON HazardFieldNode(entity_id);
                SELECT CreateSpatialIndex('HazardFieldNode', 'geom');
                """)
        self.connection.executescript("""
            CREATE INDEX IF NOT EXISTS idx_hazardfieldintensity_hazardfieldnodeid
                ON HazardFieldIntensity(hazard_field_node_id);
            CREATE INDEX IF NOT EXISTS idx_hazardfieldintensity_intensitytypeid
                ON HazardFieldIntensity(intensity_type_id);
            """)

        sql_metadata = """
        CREATE TABLE IF NOT EXISTS MetadataImpact (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assessment_source       TEXT,
            command                 TEXT,
            start_time              TEXT,
            end_time                TEXT,
            hazard_source           TEXT,
            ground_motion_field     TEXT,
            exposure                TEXT,
            resistance_source       TEXT,
            taxonomy_map            TEXT,
            usgs_shakemap_HDF       INTEGER,
            consequence_file        TEXT,
            intensity_type_map      TEXT,
            use_avg_sa              INTEGER,
            interpolation_method    TEXT,
            spatialite_extension    TEXT
        );
        """
        self.connection.executescript(sql_metadata)
        logger.debug("Table `MetadataImpact` created.")

    def insert_metadata_impact(self, **kwargs):
        """
        Insert a new record into the MetadataImpact table capturing all inputs and
        parameters of a loss/damage assessment run, along with start and end times.

        Args:
            assessment_source (str):
                Unique identifier of the loss assessment run.
            command (str):
                Type of assessment, e.g., 'damage', 'buildingloss', 'humanloss'.
            start_time (datetime.datetime):
                Start time of the computation.
            end_time (datetime.datetime):
                End time of the computation.
            hazard_source (str):
                Name and type of the hazard source, e.g., 'Turkey_M7.8_2023,earthquake'.
            ground_motion_field (str):
                Filepath to the ground-motion field used in the computation.
            exposure (str):
                Filepath to the exposure database.
            resistance_source (str):
                File path to the fragility or vulnerability source.
            taxonomy_map (str, optional):
                Mapping file for taxonomy strings. Defaults to None.
            usgs_shakemap_HDF (int, optional):
                Boolean indicator (0 or 1) if USGS ShakeMap HDF format was used. Please note
                that if the USGS shakemap (saved as CSV file) is used in a computation, this
                flag will be 0.
            consequence_file (str, optional):
                Optional vulnerability-function XML file path. Defaults to None.
            intensity_type_map (str, optional):
                Optional mapping file for intensity-measure types. Defaults to None.
            use_avg_sa (int, optional):
                Boolean indicator (0 or 1) whether average SA was used. Defaults to 0.
            interpolation_method (str, optional):
                Method used to interpolate GM values: 'linear', 'cubic', 'nearest'. Defaults to
                'linear'.
            spatialite_extension (str, optional):
                Filepath to the spatialite extension. Defaults to 'mod_spatialite'.

        Returns:
            None
        """
        sql_insert = """
        INSERT INTO MetadataImpact (
            assessment_source, command, start_time, end_time,
            hazard_source, ground_motion_field, exposure, resistance_source,
            taxonomy_map, usgs_shakemap_HDF, consequence_file, intensity_type_map,
            use_avg_sa, interpolation_method, spatialite_extension
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        self.connection.execute(
            sql_insert,
            (
                kwargs["assessment_source"],
                kwargs["command"],
                str(kwargs["start_time"]),
                str(kwargs["end_time"]),
                kwargs["hazard_source"],
                kwargs["ground_motion_field"],
                kwargs["exposure"],
                kwargs["resistance_source"],
                kwargs.get("taxonomy_map", None),
                int(kwargs.get("usgs_shakemap_HDF", 0)),
                kwargs.get("consequence_file", None),
                kwargs.get("intensity_type_map", None),
                int(kwargs.get("use_avg_sa", 0)),
                kwargs["interpolation_method"],
                kwargs["spatialite_extension"],
            ),
        )
        self.connection.commit()

    def bulk_insert_impact_ratios(self, inserts: list[tuple]):
        """
        Batch insert multiple impact ratios.
        inserts: list of tuples like ("damage", entity_id, taxonomy_id, im_type_id, values)
        """
        cur = self.connection.cursor()

        for command, entity_id, taxonomy_id, im_type_id, values in inserts:
            if command == "damage":
                if len(values) != 5:
                    raise ValueError("Damage requires 5 values")
                sql_insert = """
                    INSERT INTO ImpactRatio (
                        entity_id, taxonomy_id, intensity_type_id,
                        no_damage_ratio, slight_ratio, moderate_ratio,
                        extensive_ratio, complete_ratio
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(entity_id, taxonomy_id) DO UPDATE SET
                        no_damage_ratio = excluded.no_damage_ratio,
                        slight_ratio = excluded.slight_ratio,
                        moderate_ratio = excluded.moderate_ratio,
                        extensive_ratio = excluded.extensive_ratio,
                        complete_ratio = excluded.complete_ratio
                """
                cur.execute(sql_insert, (entity_id, taxonomy_id, im_type_id, *values))

            elif command in ("humanloss", "buildingloss"):
                if len(values) != 1:
                    raise ValueError(f"{command} requires 1 value")
                column_name = (
                    "humanloss_ratio" if command == "humanloss" else "buildingloss_ratio"
                )
                sql_insert = f"""
                    INSERT INTO ImpactRatio (
                        entity_id, taxonomy_id, intensity_type_id, {column_name}
                    )
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(entity_id, taxonomy_id) DO UPDATE SET
                        {column_name} = excluded.{column_name}
                """
                cur.execute(sql_insert, (entity_id, taxonomy_id, im_type_id, *values))

            else:
                raise ValueError(f"Unknown command '{command}'")

        self.connection.commit()

    def insert_impact_ratio(
        self,
        entity_id: int,
        taxonomy_id: int,
        im_type_id: int,
        values: list[float],
        command: str,
    ):
        """
        Insert or update the ImpactRatio table with damage or loss ratios.

        Args:
            entity_id (int): ID of the asset/entity.
            taxonomy_id (int): Taxonomy ID of the asset.
            im_type_id (int): Intensity type ID.
            values (list[float]): List of ratios.
                - For 'damage' command: 5 elements:
                  [no_damage, slight, moderate, extensive, complete]
                - For 'humanloss' or 'buildingloss': 1 element: [expected_loss_ratio]
            command (str): Type of assessment: 'damage', 'humanloss', or 'buildingloss'.
        """
        if command == "damage":
            if len(values) != 5:
                raise ValueError("""Damage command requires 5 values:
                    no_damage, slight, moderate, extensive, complete""")
            sql_insert = """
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
        elif command in ("humanloss", "buildingloss"):
            # We could insert damage ratios along when computing loss using the consequence
            # model.
            if len(values) != 1:
                raise ValueError(f"{command} command requires 1 value: expected_loss_ratio")
            column_name = "humanloss_ratio" if command == "humanloss" else "buildingloss_ratio"
            sql_insert = f"""
                INSERT INTO ImpactRatio (
                    entity_id,
                    taxonomy_id,
                    intensity_type_id,
                    {column_name}
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(entity_id, taxonomy_id) DO UPDATE SET
                    {column_name} = excluded.{column_name}
            """
        else:
            raise ValueError(f"Unknown command '{command}'")

        # Execute the insertion
        self.connection.execute(sql_insert, (entity_id, taxonomy_id, im_type_id, *values))
        self.connection.commit()


def read_mapping_file(filepath: str) -> dict[str, str]:
    """
    Reads a CSV mapping file that defines a row-wise mapping between two string columns.
    It is used to map either:
        - GEM-style taxonomy strings to their corresponding fragility or vulnerability
          function names.
        - intensity measure types (IMTs) between ground-shaking files and
          fragility/vulnerability models.

    Args:
        filepath (str):
            Path to the CSV file containing the mapping info with at least 2 columns.

    Returns:
        Dict[str, str]:
            A dictionary mapping two columns of the `filepath` row-wise. The 1st column is
            used as the dictionary key and the 2nd as its value.
    """
    with open(filepath, mode="r") as infile:
        reader = csv.reader(infile)
        next(reader)  # Skip header row
        return {r[0]: r[1] for r in reader}
