import argparse
import asyncio
import copy
import json
import logging
import os
import shutil
import sys
import tempfile

import numpy as num
import requests
from typing import Optional
from fastapi import FastAPI, Body, HTTPException
from fastapi.responses import FileResponse
from geopy.adapters import AioHTTPAdapter
from geopy.geocoders import Nominatim
from obspy.io.quakeml.core import Unpickler
from starlette.background import BackgroundTask

from losscalculator.damage_calculator import damage_calculator
from losscalculator.ground_motion import GMField

logger = logging.getLogger(__name__)

QuakeMLUnpickler = Unpickler()

app = FastAPI()

DATA_PATH = os.environ.get("LOSSCALCULATOR_DATA", None)
if DATA_PATH is None:
    logger.warning("Environment variable not set: LOSSCALCULATOR_DATA")

SHAKEMAP_HOSTNAME = os.environ.get("SHAKEMAP_HOSTNAME", "http://localhost:8082")

data_config_filepath = os.path.join(DATA_PATH, "config.json")
if os.path.exists(data_config_filepath):
    with open(data_config_filepath, 'r') as f:
        DATA_CONFIG = json.load(f)
else:
    file_path = "test_exposuremodel"
    DATA_CONFIG = {"exposure_models": [], "scenarios": []}
    with open(data_config_filepath, 'w') as f:
        json.dump(DATA_CONFIG, f)

# DATA_CONFIG["chile"] = dict(
#     fragility_source=f"{DATA_PATH}/chile/fragilities/*.csv",
#     exposure_filepath=f"{DATA_PATH}/chile/exposure.csv",
#     taxonomy_map_filepath=f"{DATA_PATH}/chile/taxonomy_mapping.csv",
#     exposure_format="csv",
# )
# DATA_CONFIG["indonesia"] = dict(
#     fragility_source=f"{DATA_PATH}/indonesia/fragilities/*.csv",
#     exposure_filepath=f"{DATA_PATH}/indonesia/exposure.db",
#     taxonomy_map_filepath=f"{DATA_PATH}/indonesia/taxonomy_mapping_Coquimbo2.csv",
#     exposure_format="spatialite",
# )


class ShakemapiService:
    def __init__(self):
        self._im_types = ["PGA", "SA(0.3)", "SA(0.6)", "SA(1.0)"]
        self.gmpe = "BindiEtAl2014Rjb"

    def request_shakemap_data(self, event_quakeml: str) -> GMField:
        """Retrieve shakemap data from shakemap webservice"""
        print("requesting shakemap at")
        responses = {}
        for imt in self._im_types:
            shakemap_url = f"{SHAKEMAP_HOSTNAME}/shakemap?imt={imt}&gmpe={self.gmpe}"
            print(f"url: {shakemap_url}")
            r = requests.post(
                shakemap_url,
                data=event_quakeml,
                headers={"Content-Type": "application/text"},
            )
            responses[imt] = r.json()

        lats = responses[self._im_types[0]]["lats"]
        lons = responses[self._im_types[0]]["lons"]

        # Assert that the geometry is identical across requests
        for imt in self._im_types:
            assert lats == responses[imt]["lats"]
            assert lons == responses[imt]["lons"]

        # Merge data into one csv file
        # Not sure why there is one additional value in there.
        data = num.asarray([responses[imt]["values"][1:] for imt in self._im_types])
        data = num.vstack([num.asarray(lons), num.asarray(lats), data])

        # loss calculator expects prepended gmv_
        im_types = ["gmv_%s" % im_type for im_type in self._im_types]

        print(f"received shakemap for im_types {im_types}")
        return GMField(im_types=im_types, data=data.T)


def get_exposure_model_config(name: str):
    file_path = os.path.join(DATA_PATH, name)
    if not os.path.exists(name):
        return {}  # Return error?

    return {
        "fragility_source": os.path.join(file_path, "fragilities.xml"),
        "exposure_filepath": os.path.join(file_path, "exposure.db"),
        "taxonomy_map_filepath": os.path.join(file_path, "taxonomy.csv"),
        "exposure_format": "db",
        "use_xml_fragilities": True
    }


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
    assert (
        len(catalog.events) == 1
    ), "QuakeML Example needs to have exactly one event in it"
    event = catalog.events[0]

    origin = event.preferred_origin()
    if origin is None:
        if len(event.origins) > 1:
            logger.warning(
                "event quakeml contains more than one origin. Taking the first."
            )
        origin = event.origins[0]

    return origin


@app.get("/get_scenario_list")
async def get_scenario_list():
    # Open file/db with exposure model names and descriptions
    scenarios = [("test_name", "test_description")]

    # Return exposure model names/descriptions as JSON
    return {
        [{"Name": name, "Description": description} for name, description in scenarios]
    }


@app.get("/get_exposure_models")
async def get_exposure_models():
    # Open file/db with exposure model names and descriptions
    configuration_path = os.path.join(DATA_PATH, "exposure_models.json")
    if not os.path.exists(configuration_path):
        return {}  # Return error?

    with open(configuration_path, "r") as f:
        exposure_models = json.load(f)

    # Return exposure model names/descriptions as JSON
    return {
        [
            {"Name": em["name"], "Description": em["description"]}
            for em in exposure_models
        ]
    }


@app.get("/get_assessment_sources")
async def get_assessment_sources():
    return {"To be": "Created"}


@app.post("/create_scenario")
async def create_scenario(
    name: str, description: str, exposure_model: Optional[str], quakeml: Optional[str]
):
    # Write file/db with new scenario name/description

    # Get bbox of quakeml

    # Get exposure model
    if exposure_model is not None:
        # TODO: get_exposure_model(exposure_model)
        pass
    else:
        # TODO: get_exposure_model('Europe')
        pass

    # Create GM_field with shakemap_service?

    # Run damage calculator

    # return exposure db with damage in it as spatialite
    return {"To be": "Created"}


@app.post("/create_assessment_source")
async def create_assessment_source(name: str, method: str, comment: Optional[str]):
    return {"To be": "Created"}


@app.post("/create_assessment")
async def create_assessment(
    scenario: str, assessment_source_id: int, damage_report: str
):
    return {"To be": "Created"}


@app.post("/loss")
async def loss(event_quakeml: str = Body(...)):
    """
    Args:
        event_quakeml: Event as quakeml

    Returns:
        status code
    """
    region = await region_from_event(event_quakeml)
    print(f"received loss query for region {region}")

    shakemap_service = ShakemapiService()

    try:
        gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=500,
            detail="Loss calculator failed to connect to shakemap service",
        )

    intensity_map = None

    tmpdirname = tempfile.mkdtemp()
    result_filepath = "/".join((tmpdirname, "loss_result"))
    print("created temporary result file", result_filepath)

    damage_calculator(
        intensity_measure_map_filepath=intensity_map,
        gm_field=gm_field,
        result_filepath=result_filepath,
        **get_exposure_model_config(region),
    )

    def cleanup():
        print(f"deleting {tmpdirname}")
        shutil.rmtree(tmpdirname)

    return FileResponse(result_filepath, background=BackgroundTask(cleanup))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser("Download and store ground motion fields")
    parser.add_argument(
        "event_quakeml", help="event as quakeml file to download shakemap for"
    )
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
