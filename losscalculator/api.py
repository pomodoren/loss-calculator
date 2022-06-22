import argparse
import asyncio
import copy
import json
import logging
import os
import sys
import shutil

import requests
from typing import Optional, Union, List

from fastapi import FastAPI, Body, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from geopy.adapters import AioHTTPAdapter
from geopy.geocoders import Nominatim
from obspy.io.quakeml.core import Unpickler
from exposurelib.database import ExposureDatabase

from losscalculator.damage_calculator import damage_calculator
from losscalculator.shakemapservice import ShakemapiService

logger = logging.getLogger(__name__)

QuakeMLUnpickler = Unpickler()

app = FastAPI()

GDE_DB = os.getenv("GDE_database")


class ApiConfig:
    def __init__(self):
        self.data_dir = os.environ.get("LOSSCALCULATOR_DATA", None)
        self.exposure_database = os.environ.get("GDE_database")
        if self.data_dir is None:
            logger.warning("Environment variable not set: LOSSCALCULATOR_DATA")
            self.data_dir = os.getcwd()
        self.config = self.load_json()

    def add_scenario(
        self,
        name,
        description,
        exposure_model_database,
        exposure_model_config,
        overwrite=False,
    ):
        if name in self.config["scenarios"] and not overwrite:
            logger.warning(f"Scenario {name} exists already. Returning...")
            return

        if not self.exposure_model_config_exists(exposure_model_config):
            logger.warning(
                f"Exposure model config {exposure_model_config} does not exist. Returning..."
            )

        self.config["scenarios"][name] = {
            "description": description,
            "exposure_database_filepath": os.path.join(
                API_CONFIG.data_dir, exposure_model_database
            ),
            "exposure_model_config": exposure_model_config,
        }
        self.write_json(self.config)

    def add_exposure_model(
        self,
        name,
        description,
        fragility_source,
        taxonomy_source,
        use_xml_fragilities=True,
        overwrite=False,
    ):
        if name in self.config["exposure_model_configs"] and not overwrite:
            logger.warning(f"Exposure model {name} exists already. Returning...")
            return

        exposure_model_config = {
            "fragility_source": fragility_source,
            "taxonomy_map_filepath": taxonomy_source,
            "use_xml_fragilities": use_xml_fragilities,
        }
        self.config["exposure_model_configs"][name] = {
            "description": description,
            "config": exposure_model_config,
        }

        self.write_json(self.config)

    def add_assessment_source(self, name, description, method=None, overwrite=False):
        if name in self.config["assessment_sources"] and not overwrite:
            logger.warning(f"Assessment source {name} exists already. Returning...")
            return

        self.config["assessment_sources"][name] = {
            "method": method,
            "description": description,
        }

    def load_json(self):
        if os.path.exists(self.config_file):
            with open(self.config_file, "r") as f:
                config = json.load(f)
        else:
            logger.warning(
                f"Data config not found in {self.config_file}. Writing empty config file..."
            )
            config = self.add_standard_config()
            self.write_json(config)

        return config

    def get_exposure_model_config(self, exposure_model_name):
        if exposure_model_name not in self.config["exposure_model_configs"]:
            logger.debug(
                f"Exposure model {exposure_model_name} does not exist... Returning none"
            )
            return None
        return self.config["exposure_model_configs"][exposure_model_name]["config"]

    def get_scenario_config(self, scenario_name):
        if not self.scenario_exists(scenario_name):
            logger.debug(f"Scenario {scenario_name} does not exist... Returning none")
            return None

        scenario = self.config["scenarios"][scenario_name]
        exposure_model_name = scenario["exposure_model_config"]
        exp_model = self.get_exposure_model_config(exposure_model_name).copy()
        exp_model["exposure_database_filepath"] = scenario["exposure_database_filepath"]
        return exp_model

    def get_exposure_model_database(self, scenario_name):
        if not self.scenario_exists(scenario_name):
            logger.debug(f"Scenario {scenario_name} does not exist... Returning none")
            return None

        exposure_database_filepath = self.get_scenario_config(scenario_name)[
            "exposure_database_filepath"
        ]
        return ExposureDatabase(
            database_filepath=exposure_database_filepath,
            spatialite_filepath="mod_spatialite",
        )

    def write_json(self, config):
        with open(self.config_file, "w") as f:
            json.dump(config, f)

    def scenario_exists(self, scenario_name) -> bool:
        return scenario_name in self.config["scenarios"]

    def exposure_model_config_exists(self, exposure_model_config) -> bool:
        return exposure_model_config in self.config["exposure_model_configs"]

    def exposure_database_exists(self, scenario_name) -> bool:
        return os.path.exists(
            self.get_scenario_config(scenario_name)["exposure_database_filepath"]
        )

    def add_standard_config(self):
        # This should be done in a Dockerfile but for now this will do.
        exposure_model_config = {
            "fragility_source": os.path.join(self.data_dir, "EuropeFragilities.xml"),
            "taxonomy_map_filepath": os.path.join(self.data_dir, "EuropeTaxonomy.csv"),
            "use_xml_fragilities": True,
        }

        exposure_models_config = {
            "Europe": {
                "description": "Exposure model config for Europe",
                "config": exposure_model_config,
            }
        }

        config = {
            "exposure_database": GDE_DB,  # Should eventually change to PostGIS, but is Spatialite for now.
            "exposure_model_configs": exposure_models_config,
            "scenarios": {},
            "assessment_sources": {},
        }

        return config

    @property
    def config_file(self):
        return os.path.join(self.data_dir, "config.json")

    @property
    def exposure_model_configs(self):
        return [
            (name, data["description"])
            for name, data in self.config["exposure_model_configs"].items()
        ]

    @property
    def scenarios(self):
        return [(name, data["description"]) for name, data in self.config["scenarios"].items()]

    @property
    def assessment_sources(self):
        return [
            (name, data["description"])
            for name, data in self.config["assessment_sources"].items()
        ]


# We need to decide if we want to instance API_CONFIG for every function call or as a global
# parameter like here.
API_CONFIG = ApiConfig()


@app.get("/get_scenarios")
async def get_scenarios():
    return {"scenarios": API_CONFIG.scenarios}


@app.get("/get_exposure_model_configs")
async def get_exposure_model_configs():
    return {"exposure_model_configs": API_CONFIG.exposure_model_configs}


@app.get("/get_assessment_sources")
async def get_assessment_sources():
    return {"assessment_sources": API_CONFIG.assessment_sources}


@app.get("/get_scenario_database")
async def get_scenario_database(scenario: str):
    if not API_CONFIG.scenario_exists(scenario):
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} does not exist")

    scenario_database_file = API_CONFIG.config["scenarios"][scenario][
        "exposure_database_filepath"
    ]
    return FileResponse(scenario_database_file)


@app.post("/create_scenario")
async def create_scenario(
    scenario: str,
    description: str,
    exposure_model_config: str = "Europe",
    event_quakeml: str = Body(...),
):
    """
    Create scenario for the losscalculator API. Using the bbox of the QuakeML file, the exposure database is clipped
    and saved to the internal file system as a Spatialite DB.

    Args:
        scenario (str):                 Name of the scenario.
        description (str):              Description of the scenario.
        exposure_model_config (str):    Name identifier of the configuration that is used.
                                        This configuration includes a taxonomy mapping file
                                        and a fragilities file.
        event_quakeml:                  The QuakeML file of the earthquake scenario.
    """

    def create_clipped_exposure_database(or_exp_model_file, exposure_model_db_name, bbox):
        # Connect to exposure db
        or_exp_model = ExposureDatabase(
            database_filepath=or_exp_model_file, spatialite_filepath="mod_spatialite"
        )

        # Export with bounding box
        or_exp_model.export(export_filepath=exposure_model_db_name, bounding_box=bbox)

        # Connect to clipped database
        cl_exp_model = ExposureDatabase(
            database_filepath=exposure_model_db_name, spatialite_filepath="mod_spatialite"
        )
        cl_exp_model.connect()

        # Add status column to Entity for mission planning
        sql_statement = "ALTER TABLE Entity ADD status INTEGER;"
        cl_exp_model.cursor.execute(sql_statement)
        cl_exp_model.connection.commit()

    # Check if scenario already exists
    if API_CONFIG.scenario_exists(scenario):
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} already exists")

    # Check if exposure model exists
    if not API_CONFIG.exposure_model_config_exists(exposure_model_config):
        raise HTTPException(
            status_code=500,
            detail=f"Exposure model preset {exposure_model_config} does not exist",
        )

    # Clip exposure model in the quakeml file and copy to a new exposure db
    exposure_model_db_name = os.path.join(API_CONFIG.data_dir, f"{scenario}Exposure.db")
    event_quakeml_copy = copy.deepcopy(event_quakeml)
    bbox = await get_quakeml_bbox(event_quakeml_copy.encode())
    create_clipped_exposure_database(API_CONFIG.exposure_database, exposure_model_db_name, bbox)

    # Create a new scenario in the config file
    API_CONFIG.add_scenario(
        name=scenario,
        description=description,
        exposure_model_database=exposure_model_db_name,
        exposure_model_config=exposure_model_config,
    )
    return {}


@app.post("/run_scenario")
async def run_scenario(
    scenario: str,
    assessment_source: str,
    event_quakeml: str = Body(...),
):
    """
    Run loss calculator for a given scenario.

    Args:
        scenario (str):             Scenario name
        assessment_source (str):    Assessment identifier (e.g. campaign name)
        event_quakeml (Body):       QuakeML file
    """
    if not API_CONFIG.scenario_exists(scenario):
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} not yet created")

    scenario_config = API_CONFIG.get_scenario_config(scenario)
    shakemap_service = ShakemapiService()

    if not os.path.exists(scenario_config["fragility_source"]):
        raise HTTPException(
            status_code=500,
            detail=f"Fragility source {scenario_config['fragility_source']} does not exist",
        )

    if not os.path.exists(scenario_config["taxonomy_map_filepath"]):
        raise HTTPException(
            status_code=500,
            detail=f"Taxonomy map {scenario_config['taxonomy_map_filepath']} does not exist",
        )
    try:
        gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=500,
            detail="Loss calculator failed to connect to shakemap service",
        )

    intensity_map = None
    damage_calculator(
        intensity_measure_map_filepath=intensity_map,
        gm_field=gm_field,
        assessment_source=assessment_source,
        **scenario_config,
    )
    return {}


@app.post("/create_and_run_scenario")
async def create_and_run_scenario(
    event_quakeml: str = Body(...),
    scenario: Union[str, None] = None,
    scenario_description: Union[str, None] = None,
    exposure_model_config: str = "Europe",
    assessment_source: str = "losscalculator",
):
    """
    Combine methods create_scenario and run_scenario into one POST call.

    Args:
        event_quakeml (Body): Event as quakeml
        scenario (str):                 Scenario name
        scenario_description (str):     Description of the scenario
        exposure_model_config (str):    Name of the exposure configuration. Currently, only Europe is implemented
        exposure_model_name (str):      Name of existing exposure model
        assessment_source (str):        Assessment identifier (e.g. campaign name)

    Returns:
        status code
    """
    # Create scenario
    await create_scenario(
        event_quakeml=event_quakeml,
        scenario=scenario,
        description=scenario_description,
        exposure_model_config=exposure_model_config,
    )

    # Run scenario
    return await run_scenario(
        scenario=scenario,
        event_quakeml=event_quakeml,
        assessment_source=assessment_source,
    )


@app.post("/update_mission_planning_status")
async def update_mission_planning_status(
    scenario: str, status: int, osm_ids: List[str] = Body(...)
):
    """
    Update status for list of building IDs in exposure model of a scenario.

    Args:
        scenario (str):        Name of the scenario
        status (int):          Mission planning status code (0; 1; 2)
        osm_ids:               OSM ids

    Returns:
        status code
    """
    if not API_CONFIG.scenario_exists(scenario):
        logger.debug(f"Scenario {scenario} does not exist")
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} does not exist")

    if not API_CONFIG.exposure_database_exists(scenario):
        logger.debug(API_CONFIG.get_exposure_model_database(scenario))
        logger.debug(f"Database of scenario {scenario} does not exist")
        raise HTTPException(
            status_code=500, detail=f"Database of scenario {scenario} does not exist"
        )

    logger.info(osm_ids)
    db = API_CONFIG.get_exposure_model_database(scenario)

    db.connect(init_spatial_metadata=False)

    sql_statement = "UPDATE Entity "
    sql_statement += f"SET status={status} "
    sql_statement += f"WHERE osm_id IN ({','.join(osm_ids)})"
    logger.info(sql_statement)
    db.cursor.execute(sql_statement)
    db.connection.commit()
    db.close()
    return {}


@app.post("/create_damage_assessment_report")
async def create_damage_assessment_report(
    scenario: str, assessment_source: str, damage_report: str = Body(...)
):
    """
    Args:
        scenario (str)
        assessment_source (str): Assssment identifier (e.g. campaign name)
        damge_report (Body): ...
    """
    # Connect to scenario db
    db = API_CONFIG.get_exposure_model_database(scenario)
    if db is None:
        raise HTTPException(status_code=500, detail="Scenario database does not exist.")

    # Add assessment source
    assessment_source_id = db.insert_assessment_source(assessment_source, "inspection")
    damage_scale_name = damage_report["damage_scale"]["name"]
    damage_scale_states = damage_report["damage_scale"]["states"]
    damage_scale_state_ids = [
        db.get_damage_state_id(damage_scale_name, state) for state in damage_scale_states
    ]

    # Check if all damage scale states are valid
    if None in damage_scale_state_ids:
        raise HTTPException(
            status_code=500,
            detail=f"Any damage scale state in {damage_scale_states} does not exist in the database",
        )

    date = damage_report.get("date", None)
    for osm_id in damage_report["osm_ids"]:
        entity_id = db.get_entity_id(osm_id=osm_id)
        args = {
            "entity_id": entity_id,
            "assessment_source_id": assessment_source_id,
            "damage_values": damage_report[osm_id]["damage_values"],
            "damage_ids": damage_scale_state_ids,
            "comment": damage_report[osm_id].get("comment", ""),
            "date": date,
        }
        db.insert_complete_damage_assessment(**args)

    # damage_report consists of:
    # Damage scale -> binary or multi --> name/identifier
    # OSM Buildings with:
    # # OSM ID / entity ID
    # # # Damage state / grade
    # # # Probability
    # # Date
    # # Comment

    # SEE FUNCTION: insert_complete_damage_assessment
    # Check if damage scale exists in Spatialite DB

    # Otherwise add in Spatialite DB damage_state: ID, damage_scale_name, damage_state_name.
    # Unique constraint is on last 2

    # For each OSM Building we create damage assessment with:
    # magic_function(assessment_source, List of OSM_ID, List of damage_scale_name, List of damage_state_name, date, comment)

    # Dictionary [Key: OSM_ID, values: {assessment_source: .., damage_scale_name: ..,
    # damage_state_name: .., date: .., comment: ..}]
    # e.g.: da[12039123]["assessment_source"]
    return {"To be": "Created"}


async def region_from_event(event_quakeml) -> str:
    """
    Queries OSM API for country information of a given QuakeML event.

    Args:
        event_quakeml:    QuakeML file

    Returns:
        country (str)
    """
    event_quakeml = copy.deepcopy(event_quakeml)
    lon, lat = await get_quakeml_origin(event_quakeml.encode())

    async with Nominatim(
        user_agent="losscalculator",
        adapter_factory=AioHTTPAdapter,
        timeout=3,
    ) as geolocator:
        location = await geolocator.reverse(f"{lon},{lat}")

        country = location.raw["address"]["country"].lower()

    logger.info(f"event located in {country}")
    return country


async def get_quakeml_origin(event_quakeml):
    """
    Loads a QuakeML event and extracts the info as pyrocko event.

    Args:
        event_quakeml:    QuakeML file
    """
    catalog = QuakeMLUnpickler.loads(string=event_quakeml)
    assert len(catalog.events) == 1, "QuakeML Example needs to have exactly one event in it"
    event = catalog.events[0]

    origin = event.preferred_origin()
    if origin is None:
        if len(event.origins) > 1:
            logger.warning("event quakeml contains more than one origin. Taking the first.")
        origin = event.origins[0]
    return origin.longitude, origin.latitude


async def get_quakeml_bbox(event_quakeml, margin: float = 3.0):
    """
    Get the bounding box based on the centroid of a QuakeML file and a margin in degrees.

    args:
        event_quakeml (str):    QuakeML file
        margin (float):         Margin in degrees

    returns:
        {lon_min, lat_min, lon_max, lat_max}
    """
    lon, lat = await get_quakeml_origin(event_quakeml)
    return {
        "lon_min": lon - margin,
        "lat_min": lat - margin,
        "lon_max": lon + margin,
        "lat_max": lat + margin,
    }


def command_line_interface():
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser("Download and store ground motion fields")
    parser.add_argument("event_quakeml", help="event as quakeml file to download shakemap for")
    parser.add_argument(
        "--region",
        action="store_true",
        help="print region",
    )
    parser.add_argument(
        "--out-filename",
        "-o",
        help="Filename in which to store the shakemap",
        default="shakemap.csv",
    )
    args = parser.parse_args()

    with open(args.event_quakeml) as f:
        event_quakeml = f.read()

    if args.region:
        asyncio.run(region_from_event(event_quakeml))
        sys.exit()

    shakemap_service = ShakemapiService()
    gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    gm_field.save_to_csv(args.out_filename)


if __name__ == "__main__":
    command_line_interface()
