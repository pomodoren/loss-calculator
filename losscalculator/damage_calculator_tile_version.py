#!/usr/bin/env python3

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
import csv
import datetime
import losslib


def damageCalculator_TileVersion(
    fullGroundMotionField,
    Result_path,
    fragilityFileDir,
    exposures,
    taxonomy_conversion_path,
    shakemap_path,
    geometry_source_path,
    exposureType="cell",
    method="linear",
):

    """
    Returns a file "Result_path" including damage results of a scenario earthquake using the
    "losslib" functions.

    Input:
    ------
    - fullGroundMotionField: (Numpy nd-array of shape(m,n); m records with long,
        lat, and n-2 gm-types)
        contains locations and the ground-motion values of each location
        in the format of lon, lat, gmValueofType1, gmValueofType2, ...,
        gmValueofTypeN.
        Please note that if the groundMotionField contains values for
        more than one ground motion type, This function will do
        interpolation multiple times and each time using one of the
        gmValueTypes with the format as below:
        [lon, lat, gmValueofType1, gmValueofType2, ..., gmValueofTypeN]
        As an example:
        [23.6875,38.3402777778,'PGA','SA(0.3)','SA(0.6)','SA(1.0)']
        Example extract:
        >>> fullGroundMotionField
        array([[
            [23.687   , 38.340,  0.179,  0.362 ,  0.252,
         0.152],
            ...,
            [23.690, 38.340,  0.177,  0.359,  0.25,
         0.151],
            ...,
            [23.693, 38.340,  0.176,  0.356,  0.248,
         0.149]
            ]])

    - Result_path: (str)
        Result file address.
        Example extract:
        >>> Result_path
        "/home/TileCalculations/DamageResult.csv"

    - fragilityFileDir: (str)
        Address to the directory including all the fragility functions.
        Example extract:
        >>> fragilityFileDir
        "/home/TileCalculations/Fragilities"

    - exposures: (pandas.DataFrame(series))
        informaion of the assets of the region of interest under hazard.
        Example extract:
        >>> exposures
                    id        lon        lat  ... admin_name    admin_ID        origin_id
        0    GDE_Ind_0  23.687500  38.340278  ...     Oropos  GR_3514913  cell_2410244527
        1    GDE_Ind_1  23.687500  38.340278  ...     Oropos  GR_3514913  cell_2410244527
        ...
        8    GDE_Ind_8  23.690278  38.340278  ...     Oropos  GR_3514913  cell_2410244528
        9    GDE_Ind_9  23.690278  38.340278  ...     Oropos  GR_3514913  cell_2410244528
        ...
        22  GDE_Ind_22  23.693056  38.340278  ...     Oropos  GR_3514913  cell_2410244529
        23  GDE_Ind_23  23.693056  38.340278  ...     Oropos  GR_3514913  cell_2410244529

    - taxonomy_conversion_path: (str)
        Address of the file including old and new taxonomy names.
        Example extract:
        >>> taxonomy_conversion_path
        "/home/TileCalculations/taxonomy_mapping_Europe.csv"

    - shakemap_path: (str)
        Address to the ground-motion values file.
        Example extract:
        >>> shakemap_path
        "/home/TileCalculations/shakemap1381_2.csv"

    - geometry_source_path: (str)
        Address to the file including the origin-ids and their respecive polygons
        (Could be whether each tile oan OSM building).
        Example extract:
        >>> geometry_source_path
        "/home/TileCalculations
        /M008_exposure_Attica_GDE_visual_v001_sat_27f_by_cell_reOrder.csv"

    - exposureType: (string), optional
        {‘cell’, ‘OBM’}, optional'. cell by default.

    - method: (string), optional
        {‘linear’, ‘nearest’, ‘cubic’}, optional'. Linear by default.

    Output:
    -------
    - Result_path: (arrays written to file)
        file containing the damage elements for each asset of the exposure.
        Example extract of the result file:
        geometry,,origin_id,,asset_id,,lon,,lat,,taxonomy,,gmfValue,,PoEs,,PoOs,,
        tot_num_buildings,,structural_No-damage,,structural_Slight,,structural_Moderate,,
        structural_Extensive,,structural_Complete
        "POLYGON ((23.68611111111113 38.3388888888889, 23.6888888888889 38.3388888888889,
        23.6888888888889 38.34166666666667, 23.68611111111113 38.34166666666667,
        23.68611111111113 38.3388888888889))",,cell_2410244527,,GDE_Ind_0,,23.6875,,
        38.340277777800004,,CR/LFINF+CDM/H:2,,0.3623185006574049,,"[0.2495074860984066,
        0.008729386056721225, 0.0010441231376296645, 0.00021103727864033706]",,
        "[0.7504925139015934, 0.24077810004168537, 0.007685262919091561, 0.0008330858589893275,
        0.00021103727864033706]",,0.000629094517209,,0.0004721307257018916,,
        0.00015147218260022435,,4.834756765710135e-06,,5.24089746254536e-07,,
        1.3276239491934405e-07
    """

    # Show the time the script begins running
    startTime = datetime.datetime.now()
    print(startTime)

    # Read inputs as Numpy arrays or Pandas data-frames
    taxonomyToFragilitySource = csv.reader(open(taxonomy_conversion_path))
    # Skip the header
    next(taxonomyToFragilitySource, None)
    geometry_source = csv.reader(open(geometry_source_path), delimiter=";")
    # Skip the header
    next(geometry_source, None)

    # Read each column of the input "exposure"
    taxonomies = exposures.taxonomy
    tot_num_buildings_row = exposures.number
    lons = exposures.lon
    lats = exposures.lat
    assetids = exposures.id
    originids = exposures.origin_id

    # Prepare Result File
    def append_list_as_row(file_name, list_of_elem):
        with open(file_name, "a+", newline="") as write_obj:
            csv_writer = csv.writer(write_obj)
            csv_writer.writerow(list_of_elem)

    # Begin Computation
    # Define a dictionary with keys as the ground-motion type and value as the column
    # number of the ground-motion type in the shakemap file.
    gmDict = {"PGA": 2, "SA(0.3)": 3, "SA(0.6)": 4, "SA(1.0)": 5, "SA(1)": 5}
    # Calling the function "Taxonomy_to_Fragility" to get a dictionary with keys as the
    # taxonomy and the values as both the fragility function name (excluding ".csv" part)
    # and column of ground-motion_type in ground-motion_field file.
    taxonomyToFragilityMap = losslib.Taxonomy_to_Fragility(
        gmDict, taxonomyToFragilitySource, fragilityFileDir
    )
    # Calling the function "origin_id_to_geometry" to get a dictionary with keys as the
    # origin_id and the value as the respective polygon.
    origin_id_to_geometry_map = losslib.origin_id_to_geometry(geometry_source, exposureType)
    # Define number of columns that contain the data in the fragiliy function files.
    cls = range(1, 101)
    # Just a trick to have multiple commas between each result element, since we do
    # not want a single comma as the delimiter due to having ploygons as a result element.
    a = [0, 2, 4, 6, 8]
    # Looping through each line of the exposure file to do the computations line by line.
    for asset in range(exposures.shape[0]):
        taxonomy = taxonomies.iloc[asset]
        fragilityFileName = taxonomyToFragilityMap[taxonomy][0] + ".csv"
        tot_num_buildings = tot_num_buildings_row.iloc[asset]
        lon = lons.iloc[asset]
        lat = lats.iloc[asset]
        asset_id = assetids.iloc[asset]
        origin_id = originids.iloc[asset]
        # Since for the OBM exposure files we also need to know the cell-id that the
        # building is located in, referred as "RespectiveCellid" and the polygon of
        # the buiding.
        if exposureType == "OBM":
            [geometry, RespectiveCellid] = origin_id_to_geometry_map[origin_id]
        else:
            geometry = origin_id_to_geometry_map[origin_id]

        # Read fragility functions as numpy arrays.
        fragility_function = np.loadtxt(
            fragilityFileDir + "/" + fragilityFileName, delimiter=",", usecols=cls
        )
        # Achieve the ground-motion value from the fullGroundMotionField. Please note
        # that the "fullGroundMotionField" contains many identical lines (since so many
        # assets have same locations (same location leads to same ground-motion value))
        # because we want it to have same number of lines and same orders as the exposure file,
        # so that in this line we read the same line number as the exposure file.
        gm_value = fullGroundMotionField[asset, taxonomyToFragilityMap[taxonomy][1]]
        # Achieve Probabilities of exceedance and occurance.
        [PoEs, PoOs] = losslib.get_PoEs(fragility_function, gm_value)

        # Compute damage by assets
        dmg_by_asset = [i * tot_num_buildings for i in PoOs]
        for h in a:
            dmg_by_asset.insert(h, "")
        # Append results
        if exposureType == "OBM":
            arr0 = [
                geometry,
                "",
                origin_id,
                "",
                "cell_" + RespectiveCellid,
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
                geometry,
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
