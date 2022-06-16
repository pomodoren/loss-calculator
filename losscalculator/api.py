import argparse
import asyncio
import copy
import json
import logging
import os
import sys

import requests
from typing import Optional, Union
from fastapi import FastAPI, Body, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from geopy.adapters import AioHTTPAdapter
from geopy.geocoders import Nominatim
from obspy.io.quakeml.core import Unpickler

from losscalculator.damage_calculator import damage_calculator
from losscalculator.shakemapservice import ShakemapiService

logger = logging.getLogger(__name__)

QuakeMLUnpickler = Unpickler()

app = FastAPI()


class ApiConfig:
    def __init__(self):
        self.data_dir = os.environ.get("LOSSCALCULATOR_DATA", None)
        if self.data_dir is None:
            logger.warning("Environment variable not set: LOSSCALCULATOR_DATA")
            self.data_dir = os.getcwd()
        self.config = self.load_json()

    def get_exposure_model_config(self, exposure_model_name):
        if exposure_model_name not in self.config["exposure_models"]:
            logger.debug(
                f"Exposure model {exposure_model_name} does not exist... Returning none"
            )
            return None
        return self.config["exposure_models"][exposure_model_name]["config"]

    def get_scenario_config(self, scenario_name):
        if scenario_name not in self.config["scenarios"]:
            logger.debug(f"Scenario {scenario_name} does not exist... Returning none")
            return None

        exposure_model_name = self.config["scenarios"][scenario_name]["exposure_model"]
        return get_exposure_model_config(exposure_model_name)

    def add_scenario(self, name, description, exposure_model_name, overwrite=False):
        if name in self.config["scenarios"] and not overwrite:
            logger.warning(f"Scenario {name} exists already. Returning...")
            return

        self.config["scenarios"][name] = {
            "description": description,
            "exposure_model_name": exposure_model_name,
        }
        self.write_json(self.config)

    def add_exposure_model(
        self,
        name,
        description,
        exposure_db,
        fragility_source,
        taxonomy_source,
        overwrite=False,
    ):
        if name in self.config["exposure_models"] and not overwrite:
            logger.warning(f"Exposure model {name} exists already. Returning...")
            return
        use_xml_fragilities = True if fragility_source[:-3] == "xml" else False
        exposure_model_config = {
            "fragility_source": fragility_source,
            "exposure_filepath": exposure_db,
            "taxonomy_map_filepath": taxonomy_source,
            "exposure_format": "db",
            "use_xml_fragilities": use_xml_fragilities,
        }
        self.config["exposure_models"][name] = {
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
                f"Data config not found in {self.config}. Writing empty config file..."
            )
            config = {
                "exposure_database": None,
                "exposure_models": {},
                "scenarios": {},
                "assessment_sources": {},
            }
            self.write_json(config)
        return config

    def write_json(self, config):
        with open(self.config_file, "w") as f:
            json.dump(config, f)

    @property
    def config_file(self):
        return os.path.join(self.data_dir, "config.json")

    @property
    def exposure_models(self):
        return [
            (name, data["description"]) for name, data in self.config["exposure_models"].items()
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


async def region_from_event(event_quakeml: str) -> str:
    """Queries OSM API for country information of a given QuakeML event."""
    event_quakeml = copy.deepcopy(event_quakeml)
    origin = await quakeml_to_event(event_quakeml.encode())

    async with Nominatim(
        user_agent="losscalculator",
        adapter_factory=AioHTTPAdapter,
        timeout=3,
    ) as geolocator:
        location = await geolocator.reverse(f"{origin.latitude},{origin.longitude}")

        country = location.raw["address"]["country"].lower()

    logger.info(f"event located in {country}")
    return country


async def quakeml_to_event(event_quakeml):
    """Loads a QuakeML event and extracts the info as pyrocko event."""
    catalog = QuakeMLUnpickler.loads(string=event_quakeml)
    assert len(catalog.events) == 1, "QuakeML Example needs to have exactly one event in it"
    event = catalog.events[0]

    origin = event.preferred_origin()
    if origin is None:
        if len(event.origins) > 1:
            logger.warning("event quakeml contains more than one origin. Taking the first.")
        origin = event.origins[0]

    return origin


@app.get("/get_scenarios")
async def get_scenarios():
    return API_CONFIG.scenarios


@app.get("/get_exposure_models")
async def get_exposure_models():
    return API_CONFIG.exposure_models


@app.get("/get_assessment_sources")
async def get_assessment_sources():
    return API_CONFIG.assessment_sources


@app.post("/create_scenario")
async def create_scenario(
    name: str, description: str, assessment_source: str, exposure_model: str = "Europe"
):
    # Check if scenario already exists

    # Check if exposure model exists

    # Check if assessment source exists

    # Clip exposure model in the quakeml file and copy to a new exposure db?

    # Create a new scenario in the config file

    return {"To be": "Created"}


@app.post("/create_exposure_model")
async def create_exposure_model(
    name: str,
    description: str,
    taxonomy_mapping: Body(...),
    fragilities: Body(...),
    exposure_model_db: Body(...),
):
    # Check if exposure model exists

    # Save taxonomy mapping / fragilities as name+taxonomy, name+fragilities
    # This could be separated into the functions create_taxonomy_mapping() / create_fragility_curves()
    # and only a name should be referenced

    # Save exposure_model_db under name.db

    # Create new exposure model in config file
    return {"To be": "Created"}


@app.post("/create_assessment_source")
async def create_assessment_source(name: str, method: str, comment: Optional[str]):
    return {"To be": "Created"}


@app.post("/create_assessment")
async def create_damage_assessment_report(
    scenario: str, assessment_source_id: int, damage_report: str
):
    return {"To be": "Created"}


def get_exposure_model_config(name: str) -> dict:
    file_path = os.path.join(API_CONFIG.data_dir, name)

    if not os.path.exists(file_path):
        print(f"path {file_path} does not exist")
        # return {}  # Return error?
    if not os.path.exists(os.path.join(os.getcwd(), file_path)):
        print(f"path {os.path.join(os.path.curdir, file_path)} does not exist")

    return {
        "fragility_source": os.path.join(file_path, "fragilities.xml"),
        "exposure_database_filepath": os.path.join(file_path, "exposure.db"),
        "taxonomy_map_filepath": os.path.join(file_path, "taxonomy.csv"),
        "use_xml_fragilities": True,
    }


@app.post("/run_losscalculator")
async def run_losscalculator(event_quakeml: str = Body(...), scenario: Union[str, None] = None):
    """
    Args:
        event_quakeml: Event as quakeml
        exposure_model_name: Name of existing exposure model.

    Returns:
        status code
    """
    logger.setLevel(logging.DEBUG)

    if scenario is None:
        scenario = await region_from_event(event_quakeml)
        print(f"received loss query for region {scenario}")

    scenario_config = API_CONFIG.get_scenario_config(scenario)
    if scenario_config is None:
        assert ValueError(
            f"Scenario {scenario} not yet created or exposure model does not exist. \
         Create a valid scenario first. "
        )

    get_exposure_model_config(scenario)
    shakemap_service = ShakemapiService()

    try:
        gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=500,
            detail="Loss calculator failed to connect to shakemap service",
        )

    intensity_map = None
    result_filepath = scenario_config["exposure_database_filepath"]

    damage_calculator(
        intensity_measure_map_filepath=intensity_map,
        gm_field=gm_field,
        **scenario_config,
        assessment_source=scenario,
    )

    return FileResponse(result_filepath)


if __name__ == "__main__":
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
