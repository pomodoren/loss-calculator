import os
import requests
import numpy as num
from losscalculator.damage_calculator import GMField

SHAKEMAP_HOSTNAME = os.environ.get("SHAKEMAP_HOSTNAME", "http://localhost:8082")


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
        im_types =  ["gmv_%s" % im_type for im_type in self._im_types]

        print(f"received shakemap for im_types {im_types}")
        return GMField(im_types=im_types, data=data.T, header=["lat", "lon"] + im_types)
