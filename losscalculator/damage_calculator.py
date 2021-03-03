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


import numpy as np
import pandas as pd
import losslib
import os
import argparse
from damage_calculator_tile_version import damageCalculator_TileVersion
import csv
import datetime


def get_exposure_per_tile(
    exposure_filepath,
    fragility_pathname,
    taxonomy_conversion_filepath,
    ground_motion_field_filepath,
    # exposure_type="cell",
    interpolation_method="linear",
    result_filepath="damage_result.csv",
):

    interpolation_method = "linear"  # why should this be included?
    exposure = pd.read_csv(exposure_filepath)
    lons_whole_area = exposure.lon
    lats_whole_area = exposure.lat
    asset_ids_whole_area = exposure.id
    ground_motion_field = np.loadtxt(ground_motion_field_filepath, delimiter=",", skiprows=1)
    """print('exposure = ',exposure)
    print('GMF = ',ground_motion_field)
    print('lons_whole = ',lons_whole_area, 'lat_whole = ',lats_whole_area)
    print('interpolation_mrthod = ',interpolation_method)
    full_ground_motion_field = losslib.get_full_GMF(
        ground_motion_field,
        lons_whole_area, lats_whole_area,
        asset_ids_whole_area,
        interpolation_method,
    )
    print('full_GMF_1',full_ground_motion_field)

    print('FULL GROUND MOTION   .   SHAPE [ 1 ]')
    print(full_ground_motion_field.shape[0])
    print(full_ground_motion_field.shape[1])
    print('FULL GROUND MOTION   .   SHAPE -- DONEEEEEEEEEEE')

    full_ground_motion_field_map = losslib.get_fullGMF_map(full_ground_motion_field)

    print('full_GMF_item_in4 = \n' , full_GMF_item_in4, 'i4', i4)"""

    full_ground_motion_field_map = losslib.get_fullGMF_map(
        losslib.get_full_GMF(
            ground_motion_field,
            lons_whole_area,
            lats_whole_area,
            asset_ids_whole_area,
            interpolation_method,
        )
    )

    """Can it be like:??? to not store full_ground_motion_field?
    losslib.get_fullGMF_map
    (
    losslib.get_full_GMF(
        ground_motion_field,
        lons_whole_area,
        lats_whole_area,
        asset_ids_whole_area,
        interpolation_method)
    )
    """

    # Creating an empty dictionary to later fill with ground-motion types and their column
    # numbers (as they appear in the ground-motion-field file) as its key and value.
    ground_motion_type_index_map = {}
    with open(ground_motion_field_filepath) as gmf:
        # Extracting the ground-motion types available in the ground-motion-field file. Note
        # the ground-motion-field file format:
        # `[lon, lat, gmValueofType1, ..., gmValueofTypeN]`
        gm_types = gmf.readline().strip().split(",")[2:]
    for i in range(len(gm_types)):
        # Appending each `gm_type` and its column number (as it appears in the
        # ground-motion-field file) to the `ground_motion_type_index_map` as the dictionary
        # key and value, respectively.
        ground_motion_type_index_map[gm_types[i]] = i + 2
    cell_ids = exposure.tile_id.unique()
    """print('cell-ids = ', cell_ids)"""
    with open(result_filepath, mode="w") as write_obj:
        field_names = [
            "asset_id",
            "lon",
            "lat",
            "taxonomy",
            "number",
            "structural",
            "night",
            "occupancy",
            "admin_name",
            "admin_ID",
            "tile_id",
            "tile_geometry",
            "building_id",
            "building_geometry",
            "gm_value",
            "gm_type",
            "PoEs",
            "PoOs",
            "structural_no_damage",
            "structural_slight",
            "structural_moderate",
            "structural_extensive",
            "structural_complete",
        ]
        writer = csv.DictWriter(write_obj, fieldnames=field_names, delimiter=";")
        writer.writeheader()
    """print('len(cell_ids) = ',len(cell_ids))"""
    for i in range(len(cell_ids)):
        """print('cell_ids[i] = ',cell_ids[i])"""
        # exposure_per_tile = exposure.loc[exposure[tile_id] == cell_id[i]]
        exposure_per_tile = exposure.loc[exposure["tile_id"] == cell_ids[i]]

        """print(
            #'full_GMF_2 = ', full_ground_motion_field,
            'result_filepath = ',result_filepath,
            'fragility_pathname = ',fragility_pathname,
            'exposure_per_tile = ', exposure_per_tile,
            'taxonomy_conversion_filepath = ', taxonomy_conversion_filepath,
            'ground_motion_field_filepath = ',ground_motion_field_filepath,
            'ground_motion_type_index_map = ',ground_motion_type_index_map,
            'interpolation_method = ',interpolation_method,
        )"""

        damageCalculator_TileVersion(
            full_ground_motion_field_map,
            result_filepath,
            fragility_pathname,
            exposure_per_tile,
            taxonomy_conversion_filepath,
            ground_motion_field_filepath,
            ground_motion_type_index_map,
            interpolation_method,
        )


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="This program computes the probabilities of occurence of different "
        + "damage states for a scenario earthquake, given a ground-motion field "
        + "for the area, an exposure model representing the assets in the region "
        + "of interest and fragility functions that show the probability of "
        + "exceeding a set of damage states, given an intensity measure level."
    )
    parser.add_argument(
        "-i",
        "--interpolation-method",
        required=False,
        type=str,
        default="linear",
        choices=["linear", "cubic", "nearest"],
        help="method used to interpolate the input ground-motion values over all "
        + "the exposure locations (asset locations). "
        + "Options: [‘linear’, ‘nearest’, ‘cubic’] (default set to linear)",
    )
    parser.add_argument(
        "-f",
        "--fragilities",
        required=True,
        type=str,
        help="path to the directory that includes all the fragility csv file functions "
        + "(Required)",
    )
    parser.add_argument(
        "-t",
        "--taxonomy-map",
        required=True,
        type=str,
        help="path to the file that includes the taxonomy names and their respective "
        + "fragility function names (Required)",
    )
    parser.add_argument(
        "-g",
        "--ground-motion-field",
        required=True,
        type=str,
        help="path to the ground-motion values file. This file should include all the "
        + " intensity measure types that you have in your fragility functions (Required)",
    )
    parser.add_argument(
        "-e",
        "--exposure",
        required=True,
        type=str,
        help="path to the file that includes the exposure assets (Required)",
    )
    parser.add_argument(
        "-r",
        "--results",
        required=False,
        type=str,
        default="damage_result.csv",
        help="path to the file that we want to write the results to (default set to"
        + "damage_result.csv) ",
    )
    parser.add_argument(
        "-o",
        "--overwrite",
        required=False,
        action="store_true",
        help="to overwrite the existing result file if this option is mentioned in "
        + "the command line",
    )
    args = parser.parse_args()

    # read arguments from command line
    interpolation_method = args.interpolation_method
    fragility_pathname = args.fragilities
    taxonomy_conversion_filepath = args.taxonomy_map
    ground_motion_field_filepath = args.ground_motion_field
    exposure_filepath = args.exposure
    result_filepath = args.results
    overwrite_result_file = args.overwrite

    if os.path.exists(result_filepath):
        if not overwrite_result_file:
            raise ValueError(
                "result_filepath exists. Choose another name or use "
                + "--overwrite set to True if you want to "
                + "overwrite the results."
            )
        else:
            os.remove(result_filepath)
    startTime = datetime.datetime.now()
    print(startTime)
    get_exposure_per_tile(
        exposure_filepath,
        fragility_pathname,
        taxonomy_conversion_filepath,
        ground_motion_field_filepath,
        interpolation_method,
        result_filepath,
    )
    print("Execution time of the script", (datetime.datetime.now() - startTime))
