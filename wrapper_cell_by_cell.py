#!/usr/bin/env python3

import numpy as np
import pandas as pd
import csv
import losslib
import os
from damagecalculator_tile_version import damageCalculator_TileVersion


def getExposuresPerTile(
    Result_path, exposures_path, fragilityFileDir, taxonomy_conversion_path,
    shakemap_path, polygonSource_path, cellIdSource_path, exposureType,method):

    """
    Returns exposure file as assets in each tile and also passes all the inputs to the damage calculator.

    Input:
    ------
    - Result_path: (str)
        Result file address.
        Example extract:
        >>> Result_path
        "/home/TileCalculations/DamageResult.csv"

    - exposures_path: (str)
        Address to the directory including all the fragility functions.
        Example extract:
        >>> exposures_path
        "/home/TileCalculations/M008_exposure_Attica_GDE_OBMpart_v001_sat_27f_Ind.csv"

    - fragilityFileDir: (str)
        Address to the directory including all the fragility functions.
        Example extract:
        >>> fragilityFileDir
        "/home/TileCalculations/Fragilities"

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

    - cellIdSource_path: (str)
        Address to the file including the unique ids of the tiles (same as the origin-ids of the cell exposure files or simpy cell-ids).
        Example extract:
        >>> polygonSource_path
        "/home/TileCalculations/exposure_uniq_cellids.csv"

    - polygonSource_path: (str)
        Address to the file including the origin-ids and thir respecive polygins (Could be whether each tile oan OSM building).
        Example extract:
        >>> polygonSource_path
        "/home/TileCalculations/M008_exposure_Attica_GDE_visual_v001_sat_27f_by_cell_reOrder.csv"

    - exposureType: (string), optional
        {‘cell’, ‘OBM’}, optional'. cell by default.

    - method: (string), optional
        {‘linear’, ‘nearest’, ‘cubic’}, optional'. Linear by default.

    Output:
    -------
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

    - exposuresPerTile: (pandas.DataFrame(series))
        informaion of the assets of each tile of the region of interest.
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

    - polygonSource_path: (str)
        Address to the file including the origin-ids and thir respecive polygins (Could be whether each tile oan OSM building).
        Example extract:
        >>> polygonSource_path
        "/home/TileCalculations/M008_exposure_Attica_GDE_visual_v001_sat_27f_by_cell_reOrder.csv"

    - exposureType: (string), optional
        {‘cell’, ‘OBM’}, optional'. cell by default.

    - method: (string), optional
        {‘linear’, ‘nearest’, ‘cubic’}, optional'. Linear by default.

    """

    exposures=pd.read_csv(exposures_path)
    lons_wholeArea=exposures.lon
    lats_wholeArea=exposures.lat
    groundMotionField = np.loadtxt(shakemap_path,delimiter=',',skiprows=1)
    fullGroundMotionField = losslib.Get_Full_GMF(groundMotionField,lons_wholeArea,lats_wholeArea,method)
    allCellIds=np.loadtxt(cellIdSource_path,dtype='str',skiprows=1)

    def append_list_as_row(file_name, list_of_elem):
        with open(file_name, 'a+', newline='') as write_obj:
            csv_writer = csv.writer(write_obj)
            csv_writer.writerow(list_of_elem)

    if exposureType == 'OBM':
        title = ['polygon', '', 'origin_id', '',  'RespectiveCellid', '', 'asset_id', \
            '', 'lon', '', 'lat', '', 'taxonomy', '', 'gmfValue', '', 'PoEs', \
            '', 'PoOs', '', 'tot_num_buildings', '', 'structural_No-damage', '', \
            'structural_Slight', '', 'structural_Moderate', '', 'structural_Extensive'\
            , '', 'structural_Complete']
        tileId = 'respectiveCellId'
    else:
        title = ['polygon', '', 'origin_id', '', 'asset_id', '', 'lon', '',
            'lat', '', 'taxonomy', '', 'gmfValue', '', 'PoEs', '', 'PoOs', '',
            'tot_num_buildings', '', 'structural_No-damage', '',
            'structural_Slight', '', 'structural_Moderate', '',
            'structural_Extensive', '', 'structural_Complete']
        tileId = 'origin_id'
    append_list_as_row(Result_path, title)

    for i in range(allCellIds.shape[0]):
        cellId = allCellIds[i]

        exposuresPerTile = exposures.loc[exposures[tileId] == cellId]

        damageCalculator_TileVersion(
            fullGroundMotionField, Result_path, fragilityFileDir,
            exposuresPerTile, taxonomy_conversion_path, shakemap_path,
            polygonSource_path, exposureType, method)


pjoin = os.path.join


if __name__ == '__main__':
    method = "linear"
    exposureType = "cell"

    base_path = os.environ.get('LOSS_PATH')

    cellIdSource_path = pjoin(base_path, "Inputs/exposure_uniq_cellids_cell.csv")
    fragilityFileDir = pjoin(base_path, "Inputs/Fragilities")
    taxonomy_conversion_path = pjoin(base_path, "Inputs/taxonomy_mapping_Europe.csv")
    shakemap_path = pjoin(base_path, "Inputs/shakemap_92_3_reOrder.csv")

    exposures_path = pjoin(base_path, "Inputs/Exposure_M008_3tiles_cell.csv")
    polygonSource_path = pjoin(base_path, "Inputs/M008_exposure_Attica_GDE_visual_v001_sat_27f_by_cell_reOrder.csv")
    Result_path = pjoin(base_path, "DamageResult_M008_3tiles_cell.csv")

    getExposuresPerTile(Result_path,exposures_path,fragilityFileDir,taxonomy_conversion_path,shakemap_path,polygonSource_path,cellIdSource_path,exposureType,method)
