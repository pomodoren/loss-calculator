#!/usr/bin/env python3

# Copyright (c) 2020-2021:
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


import pandas as pd
import csv
import datetime


def AddRespectiveCellIdToOBMExposureFiles(exposureFile_path, OSMSource_path, Result_path):

    startTime = datetime.datetime.now()
    print(startTime)

    OSMSource = csv.reader(open(OSMSource_path), delimiter=";")
    next(OSMSource, None)

    exposureSource = pd.read_csv(exposureFile_path)
    originids = exposureSource.origin_id

    with open(Result_path, "a+", newline="") as write_obj:
        csv_writer = csv.writer(write_obj)
        title = [
            "id",
            "lon",
            "lat",
            "taxonomy",
            "number",
            "structural",
            "night",
            "occupancy",
            "admin_name",
            "admin_ID",
            "origin_id",
            "respectiveCellId",
        ]
        csv_writer.writerow(title)
        OSMIdToCellId = {}
        for MappingItem in OSMSource:
            if MappingItem[0] in OSMIdToCellId:
                # Ignore the additional geometry to keep everything unambiguous
                pass
            OSMIdToCellId[MappingItem[0]] = MappingItem[2]

        for asset_from_model in range(exposureSource.shape[0]):
            asset_for_calculation = list(exposureSource.loc[asset_from_model])
            origin_id = originids[asset_from_model]
            respectiveCellId = OSMIdToCellId[origin_id]
            asset_for_calculation.append(respectiveCellId)
            csv_writer.writerow(asset_for_calculation)

    print("Execution time of the script", (datetime.datetime.now() - startTime))
