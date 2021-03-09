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


import os
import argparse
import csv
import numpy as np
import pandas as pd
import losslib
import datetime


def damage_calculator(
    exposure_filepath,
    fragility_pathname,
    taxonomy_conversion_filepath,
    gm_field_filepath,
    interpolation_method="linear",
    result_filepath="damage_result.csv",
):

    """
    This function computes the probabilities of occurrence (PoE) of damage states for a scenario
    earthquakes, given a ground-motion field, an exposure model representing the assets in the
    region of interest and fragility functions that model the probability of exceeding defined
    damage states given a set of ground-motion values of a specific type.
    Please read the manual for more information on the inputs.
    """

    # Read inputs.
    taxonomy_to_fragility_source = csv.reader(open(taxonomy_conversion_filepath))
    # Skipping the header.
    next(taxonomy_to_fragility_source)
    gm_field = np.loadtxt(gm_field_filepath, delimiter=",", skiprows=1)
    exposure = pd.read_csv(exposure_filepath)

    # Interpolate the ground-motion values for all the assets of the exposure model.
    full_gm_field = losslib.get_full_gm_field(
        gm_field, exposure.lon, exposure.lat, interpolation_method
    )

    # Creating an empty dictionary to later fill with ground-motion types and their column
    # numbers (as they appear in the ground-motion-field file) as its key and value.
    gm_type_index_map = {}
    with open(gm_field_filepath) as gmf:
        # Extracting the ground-motion types available in the ground-motion-field file. Note
        # the ground-motion-field file format:
        # `[lon, lat, gmValueofType1, ..., gmValueofTypeN]`
        gm_types = gmf.readline().strip().split(",")[2:]
    for i in range(len(gm_types)):
        # Appending each `gm_type` and its column number (as it appears in the
        # ground-motion-field file) to the `gm_type_index_map` as the dictionary
        # key and value, respectively.
        gm_type_index_map[gm_types[i]] = i + 2

    # Calling the function "taxonomy_to_fragility" to get a dictionary with keys as the
    # taxonomy and the values as both the fragility function name (excluding the ".csv" part)
    # and the column number of the respective ground-motion type in `ground-motion-field` file.
    taxonomy_to_fragility_map = losslib.taxonomy_to_fragility(
        gm_type_index_map, taxonomy_to_fragility_source, fragility_pathname
    )

    gm_values = []
    all_gm_types = []
    all_PoEs = []
    all_PoOs = []
    damage_by_assets = []

    # Going through each asset to do the damage calculation.
    for asset in range(exposure.shape[0]):
        taxonomy = exposure["taxonomy"][asset]
        fragilityfunction_filename = taxonomy_to_fragility_map[taxonomy][0] + ".csv"
        gm_type = taxonomy_to_fragility_map[taxonomy][2]
        num_buildings = exposure["number"][asset]

        # Read fragility functions as numpy arrays.
        fragility_function = np.loadtxt(
            fragility_pathname + "/" + fragilityfunction_filename,
            delimiter=",",
            usecols=range(1, 101),
        )

        # Computing the ground motions for each asset (also for duplicate locations).
        gm_value = full_gm_field[asset, taxonomy_to_fragility_map[taxonomy][1]]
        gm_values.append(gm_value)

        all_gm_types.append(gm_type)

        # Computing probabilities of exceedance and occurrence.
        [PoEs, PoOs] = losslib.get_PoEs(fragility_function, gm_value)

        all_PoEs.append(PoEs)
        all_PoOs.append(PoOs)

        # Compute damage by assets
        damage_by_asset = [i * num_buildings for i in PoOs]
        damage_by_assets.append(damage_by_asset)

    # Append results
    exposure["gm_value"] = gm_values
    exposure["gm_type"] = all_gm_types

    exposure["PoES"] = [all_PoEs for i in exposure.index][i]
    exposure["PoOS"] = [all_PoOs for i in exposure.index][i]

    exposure["structural_no_damage"] = [row[0] for row in damage_by_assets]
    exposure["structural_slight"] = [row[1] for row in damage_by_assets]
    exposure["structural_moderate"] = [row[2] for row in damage_by_assets]
    exposure["structural_extensive"] = [row[3] for row in damage_by_assets]
    exposure["structural_complete"] = [row[4] for row in damage_by_assets]

    exposure.to_csv(result_filepath, index=False)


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
        help="Result file exists. Choose another name or set --overwrite"
        + "to overwrite the existing result file.",
    )
    args = parser.parse_args()

    # read arguments from command line
    interpolation_method = args.interpolation_method
    fragility_pathname = args.fragilities
    taxonomy_conversion_filepath = args.taxonomy_map
    gm_field_filepath = args.ground_motion_field
    exposure_filepath = args.exposure
    result_filepath = args.results
    overwrite_result_file = args.overwrite

    if os.path.exists(result_filepath):
        if not overwrite_result_file:
            raise ValueError(
                "result_filepath exists. Choose another name or set "
                + "--overwrite to overwrite existing result file."
            )
        else:
            os.remove(result_filepath)

    startTime = datetime.datetime.now()
    print(startTime)

    damage_calculator(
        exposure_filepath,
        fragility_pathname,
        taxonomy_conversion_filepath,
        gm_field_filepath,
        interpolation_method,
        result_filepath,
    )
    print("Execution time of the script", (datetime.datetime.now() - startTime))
