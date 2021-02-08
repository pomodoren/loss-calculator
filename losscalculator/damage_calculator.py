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


def get_exposure_per_tile(
    exposure_filepath,
    fragility_pathname,
    taxonomy_conversion_filepath,
    ground_motion_field_filepath,
    geometry_source_filepath,
    cell_id_source_filepath,
    exposure_type="cell",
    interpolation_method="linear",
    result_filepath="damage_result.csv",
):

    exposure = pd.read_csv(exposure_filepath)
    lons_whole_area = exposure.lon
    lats_whole_area = exposure.lat
    ground_motion_field = np.loadtxt(ground_motion_field_filepath, delimiter=",", skiprows=1)
    full_ground_motion_field = losslib.get_full_GMF(
        ground_motion_field, lons_whole_area, lats_whole_area, interpolation_method
    )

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
    cell_ids = pd.read_csv(cell_id_source_filepath)
    with open(result_filepath, "a+", newline="") as write_obj:
        csv_writer = csv.writer(write_obj)
        if exposure_type == "building":
            title = [
                "geometry",
                "",
                "origin_id",
                "",
                "respective_cell_id",
                "",
                "asset_id",
                "",
                "lon",
                "",
                "lat",
                "",
                "taxonomy",
                "",
                "gm_value",
                "",
                "PoEs",
                "",
                "PoOs",
                "",
                "num_buildings",
                "",
                "structural_no_damage",
                "",
                "structural_slight",
                "",
                "structural_moderate",
                "",
                "structural_extensive",
                "",
                "structural_complete",
            ]
            tile_id = "respective_cell_id"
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
                "gm_value",
                "",
                "PoEs",
                "",
                "PoOs",
                "",
                "num_buildings",
                "",
                "structural_no_damage",
                "",
                "structural_slight",
                "",
                "structural_moderate",
                "",
                "structural_extensive",
                "",
                "structural_complete",
            ]
            tile_id = "origin_id"
        csv_writer.writerow(title)

    for i in range(cell_ids.shape[0]):
        cell_id = cell_ids.loc[i][0]

        exposure_per_tile = exposure.loc[exposure[tile_id] == cell_id]

        damageCalculator_TileVersion(
            full_ground_motion_field,
            result_filepath,
            fragility_pathname,
            exposure_per_tile,
            taxonomy_conversion_filepath,
            ground_motion_field_filepath,
            geometry_source_filepath,
            ground_motion_type_index_map,
            exposure_type,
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
        "-x",
        "--exposure-type",
        required=False,
        type=str,
        default="cell",
        choices=["cell", "building"],
        help="exposure type. 'cell' if your assets belong to a tile and 'building' if "
        + "your assets are buildings. Options = [‘cell’, ‘building’] (default set to cell)",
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
        "-c",
        "--cell-ids",
        required=True,
        type=str,
        help="path to the file that includes all the unique cell-ids you have in your "
        + "exposure file (same as the origin-ids of the cell parts of the exposure "
        + "files or simpy cell-ids) (Required)",
    )
    parser.add_argument(
        "-e",
        "--exposure",
        required=True,
        type=str,
        help="path to the file that includes the exposure assets (Required)",
    )
    parser.add_argument(
        "-p",
        "--geometry",
        required=True,
        type=str,
        help="path to the file that includes the origin-ids of either your tiles "
        + "(in case exposure-type = 'cell'. As an example of the origin-id: "
        + "cell_92258412) "
        + "or the buildings (in case exposure-type = 'building'. As an example of the "
        + "origin-id: OSM_529613252) and their respective polygons. (Required)",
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
    exposure_type = args.exposure_type
    fragility_pathname = args.fragilities
    taxonomy_conversion_filepath = args.taxonomy_map
    ground_motion_field_filepath = args.ground_motion_field
    cell_id_source_filepath = args.cell_ids
    exposure_filepath = args.exposure
    geometry_source_filepath = args.geometry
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

    get_exposure_per_tile(
        exposure_filepath,
        fragility_pathname,
        taxonomy_conversion_filepath,
        ground_motion_field_filepath,
        geometry_source_filepath,
        cell_id_source_filepath,
        exposure_type,
        interpolation_method,
        result_filepath,
    )
