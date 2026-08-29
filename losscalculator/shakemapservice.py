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


import os
import requests
import numpy as num
import logging
from losscalculator.core.ground_motion import GMField

SHAKEMAP_HOSTNAME = os.environ.get("SHAKEMAP_HOSTNAME", "https://shakemapi.openbuildingmap.org")
logger = logging.getLogger(__name__)


class ShakemapiService:
    """
    The ShakemapiService communicates with the shakemapi and returns a ground-motion field.

    Attributes:
        _im_types (List(str)):
            List of all intensity-measure types
        gmpe (str):
            Name of the ground-motion prediction equation
    """

    def __init__(self):
        self._im_types = ["PGA", "SA(0.3)", "SA(0.6)", "SA(1.0)"]
        self.gmpe = "BindiEtAl2014Rjb"

    def request_shakemap_data(self, event_quakeml: bytes) -> GMField:
        """
        Retrieve shakemap data from shakemap webservice

        Args:
            event_quakeml (bytes):
                The parsed QuakeML file of the earthquake scenario.
        """

        logger.debug("requesting shakemap at")
        responses = {}
        for imt in self._im_types:
            shakemap_url = f"{SHAKEMAP_HOSTNAME}/shakemap?imt={imt}&gmpe={self.gmpe}"
            logger.debug(f"url: {shakemap_url}")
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

        # Merge data into one CSV file
        data = num.asarray([responses[imt]["values"][1:] for imt in self._im_types])
        data = num.vstack([num.asarray(lons), num.asarray(lats), data])

        # loss calculator expects prepended gmv_
        im_types = ["gmv_%s" % im_type for im_type in self._im_types]

        logger.info(f"received shakemap for im_types {im_types}")
        return GMField(im_types=im_types, data=data.T, header=["lat", "lon"] + im_types)
