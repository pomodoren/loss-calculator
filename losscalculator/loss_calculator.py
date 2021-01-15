#!/usr/bin/env python

# Copyright (c) 2020:
#  Helmholtz-Zentrum Potsdam Deutsches GeoForschungsZentrum GFZ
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


import numpy as np
import os
import pandas as pd
import csv
import datetime
import losslib


def main(
    Result_path,
    fragilityFileDir,
    exposures_path,
    taxonomy_conversion_path,
    shakemap_path,
    geometry_source_path,
    exposureType,
    method,
):
    # This function prepares the inputs and calls the functions needed.
    startTime = datetime.datetime.now()
    print(startTime)
    if os.path.exists(Result_path):
        os.remove(Result_path)

    # Read Files as Numpy arrays or Pandas data-frames
    exposures = pd.read_csv(exposures_path)
    groundMotionField = np.loadtxt(shakemap_path, delimiter=",", skiprows=1)
    taxonomyToFragilitySource = csv.reader(open(taxonomy_conversion_path))
    next(taxonomyToFragilitySource, None)
    geometry_source = csv.reader(open(geometry_source_path), delimiter=";")
    next(geometry_source, None)

    # Read Columns
    taxonomies = exposures.taxonomy
    tot_num_buildings_row = exposures.number
    lons = exposures.lon
    lats = exposures.lat
    assetids = exposures.id
    originids = exposures.origin_id
    # originids=exposures.id_3

    # Prepare Result File
    def append_list_as_row(file_name, list_of_elem):
        with open(file_name, "a+", newline="") as write_obj:
            csv_writer = csv.writer(write_obj)
            csv_writer.writerow(list_of_elem)

    if exposureType == "OBM":
        title = [
            "geometry",
            "",
            "origin_id",
            "",
            "RelativeCellid",
            "",
            "asset_id",
            "",
            "lon",
            "",
            "lat",
            "",
            "taxonomy",
            "",
            "gmfValue",
            "",
            "PoEs",
            "",
            "PoOs",
            "",
            "tot_num_buildings",
            "",
            "structural_No-damage",
            "",
            "structural_Slight",
            "",
            "structural_Moderate",
            "",
            "structural_Extensive",
            "",
            "structural_Complete",
        ]

    else:
        title = [
            "geometry",
            "",
            "origin_id",
            "",
            "asset_id",
            "",
            "lon",
            "",
            "lat",
            "",
            "taxonomy",
            "",
            "gmfValue",
            "",
            "PoEs",
            "",
            "PoOs",
            "",
            "tot_num_buildings",
            "",
            "structural_No-damage",
            "",
            "structural_Slight",
            "",
            "structural_Moderate",
            "",
            "structural_Extensive",
            "",
            "structural_Complete",
        ]

    append_list_as_row(Result_path, title)

    # Computation
    fullGroundMotionField = losslib.Get_Full_GMF(groundMotionField, lons, lats, method)
    gmDict = {"PGA": 2, "SA(0.3)": 3, "SA(0.6)": 4, "SA(1.0)": 5, "SA(1)": 5}
    taxonomyToFragilityMap = losslib.Taxonomy_to_Fragility(
        gmDict, taxonomyToFragilitySource, fragilityFileDir
    )
    origin_id_to_geometry_map = losslib.origin_id_to_geometry(geometry_source, exposureType)
    # Number of columns that contain the data in the fragiliy function files
    cls = range(1, 101)
    a = [0, 2, 4, 6, 8]
    for asset in range(exposures.shape[0]):
        taxonomy = taxonomies[asset]
        fragilityFileName = taxonomyToFragilityMap[taxonomy][0] + ".csv"
        tot_num_buildings = tot_num_buildings_row[asset]
        lon = lons[asset]
        lat = lats[asset]
        asset_id = assetids[asset]
        origin_id = originids[asset]
        if exposureType == "OBM":
            [polygon, relativeCellid] = origin_id_to_geometry_map[origin_id]
        else:
            polygon = origin_id_to_geometry_map[origin_id]

        # Find new taxonomy names
        fragility_function = np.loadtxt(
            fragilityFileDir + "/" + fragilityFileName, delimiter=",", usecols=cls
        )
        gm_value = fullGroundMotionField[asset, taxonomyToFragilityMap[taxonomy][1]]
        [PoEs, PoOs] = losslib.get_PoEs(fragility_function, gm_value)

        # Compute damages by assets
        dmg_by_asset = [i * tot_num_buildings for i in PoOs]
        for h in a:
            dmg_by_asset.insert(h, "")
        # Append results
        if exposureType == "OBM":
            arr0 = [
                polygon,
                "",
                origin_id,
                "",
                "cell_" + relativeCellid,
                "",
                asset_id,
                "",
                lon,
                "",
                lat,
                "",
                taxonomy,
                "",
                gm_value,
                "",
                PoEs,
                "",
                PoOs,
                "",
                tot_num_buildings,
            ]
        else:
            arr0 = [
                polygon,
                "",
                origin_id,
                "",
                asset_id,
                "",
                lon,
                "",
                lat,
                "",
                taxonomy,
                "",
                gm_value,
                "",
                PoEs,
                "",
                PoOs,
                "",
                tot_num_buildings,
            ]
        arr0.extend(dmg_by_asset)
        append_list_as_row(Result_path, arr0)
    print("Execution time of the script", (datetime.datetime.now() - startTime))
