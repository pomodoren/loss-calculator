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


def append_respective_cell_id_to_building_exposure(
    exposure_filepath, building_to_cell_id_filepath, result_filepath
):

    startTime = datetime.datetime.now()
    print(startTime)

    building_to_cell_id_source = csv.reader(open(building_to_cell_id_filepath), delimiter=";")
    next(building_to_cell_id_source, None)

    exposure = pd.read_csv(exposure_filepath)
    origin_ids = exposure.origin_id

    with open(result_filepath, "a+", newline="") as write_obj:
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
            "respective_cell_id",
        ]
        csv_writer.writerow(title)
        building_to_cell_id_map = {}
        for mapping_item in building_to_cell_id_source:
            if mapping_item[0] in building_to_cell_id_map:
                # Ignore the additional geometry to keep everything unambiguous
                pass
            building_to_cell_id_map[mapping_item[0]] = mapping_item[2]

        for asset_from_model in range(exposure.shape[0]):
            asset_for_calculation = list(exposure.loc[asset_from_model])
            origin_id = origin_ids[asset_from_model]
            respective_cell_id = building_to_cell_id_map[origin_id]
            asset_for_calculation.append(respective_cell_id)
            csv_writer.writerow(asset_for_calculation)

    print("Execution time of the script", (datetime.datetime.now() - startTime))
