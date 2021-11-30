from typing import Dict, Any

from fastapi import FastAPI, Body, HTTPException

from losscalculator.damage_calculator import damage_calculator
import os
import numpy as num
import requests
import logging


logger = logging.getLogger(__name__)

app = FastAPI()

try:
    DATA_PATH = os.environ["LOSSCALCULATOR_DATA"]
except KeyError as e:
    raise Exception("Need to set LOSSCALCULATOR_DATA environment variable") from e


class GMFieldShakemAPI:
    def __init__(self, event_quakeml):
        self._im_types = ["PGA", "SA(0.3)", "SA(0.6)", "SA(1.0)"]
        self.shakemap_hostname = "http://localhost:8082"
        self.gmpe = "BindiEtAl2014Rjb"
        self.event_quakeml = event_quakeml
        self.data = None

    @property
    def im_types(self):
        """Loss calculator expects prepended `gmv_`"""
        return ["gmv_%s" % im_type for im_type in self._im_types]

    def request_shakemap_data(self):
        """Retrieve shakemap data from shakemap webservice"""

        responses = {}
        for imt in self._im_types:
            print(f"query imt {imt}")
            shakemap_url = f"{self.shakemap_hostname}/shakemap?imt={imt}&gmpe={self.gmpe}"

            r = requests.post(shakemap_url, data=self.event_quakeml)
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

        self.data = data.T


@app.post("/loss")
async def loss(event_quakeml: str = Body(...)):
    """
    Args:
        event_quakeml: Event as quakeml

    Returns:
        status code
    """
    logger.info(f"received {event_quakeml}")
    gm_field = GMFieldShakemAPI(event_quakeml=event_quakeml)
    try:
        gm_field.request_shakemap_data()
    except requests.exceptions.ConnectionError:
        raise HTTPException(status_code=500,
                            detail="Loss calculator failed to connect to shakemap service")

    exposure = f'{DATA_PATH}/exposure.csv'
    fragility = f'{DATA_PATH}/fragilities.xml'
    taxonomy = f'{DATA_PATH}/taxonomy_mapping.csv'
    intensity_map = f'{DATA_PATH}/intensity_measure_map.csv'

    damage_calculator(
        exposure,
        fragility,
        intensity_map,
        taxonomy,
        gm_field,
    )
    return {"result": '1'}
