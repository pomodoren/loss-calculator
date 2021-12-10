import tempfile

from fastapi import FastAPI, Body, HTTPException
from fastapi.responses import FileResponse

import os
import shutil
import numpy as num
import requests
import logging
import argparse

from starlette.background import BackgroundTask

from losscalculator.damage_calculator import damage_calculator
from losscalculator.ground_motion import GMField


logger = logging.getLogger(__name__)

app = FastAPI()

try:
    DATA_PATH = os.environ["LOSSCALCULATOR_DATA"]
except KeyError as e:
    logger.warning(f"Environment variable not set: {e}")

SHAKEMAP_HOSTNAME = os.environ["SHAKEMAP_HOSTNAME"]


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
                shakemap_url, data=event_quakeml, headers={"Content-Type": "application/text"}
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


@app.post("/loss")
async def loss(event_quakeml: str = Body(...)):
    """
    Args:
        event_quakeml: Event as quakeml

    Returns:
        status code
    """
    logger.info("received loss query")

    shakemap_service = ShakemapiService()

    try:
        gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=500, detail="Loss calculator failed to connect to shakemap service"
        )

    exposure = f"{DATA_PATH}/exposure.csv"
    fragility = f"{DATA_PATH}/fragilities/*.csv"
    taxonomy = f"{DATA_PATH}/taxonomy_mapping.csv"
    intensity_map = f"{DATA_PATH}/intensity_measure_map.csv"

    tmpdirname = tempfile.mkdtemp()
    result_filepath = "/".join((tmpdirname, "loss_result"))
    print("created temporary result file", result_filepath)

    # This changes for padang/coquimbo
    exposure_format = "csv"

    damage_calculator(
        exposure_filepath=exposure,
        exposure_format=exposure_format,
        fragility_source=fragility,
        intensity_measure_map_filepath=intensity_map,
        taxonomy_map_filepath=taxonomy,
        gm_field=gm_field,
        use_xml_fragilities=False,
        result_filepath=result_filepath,
    )

    def cleanup():
        print(f"deleting {tmpdirname}")
        shutil.rmtree(tmpdirname)

    return FileResponse(result_filepath, background=BackgroundTask(cleanup))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser("Download and store ground motion fields")
    parser.add_argument("event_quakeml", help="event as quakeml file to download shakemap for")
    parser.add_argument(
        "--out-filename",
        "-o",
        help="Filename in which to store the shakemap",
        default="shakemap.csv",
    )
    args = parser.parse_args()

    with open(args.event_quakeml) as f:
        events_quakeml = f.read()

    shakemap_service = ShakemapiService()
    gm_field = shakemap_service.request_shakemap_data(events_quakeml)
    gm_field.savetxt(args.out_filename)
