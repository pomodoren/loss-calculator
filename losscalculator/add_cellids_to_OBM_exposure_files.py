#!/usr/bin/env python3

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

    def append_list_as_row(file_name, list_of_elem):
        with open(file_name, "a+", newline="") as write_obj:
            csv_writer = csv.writer(write_obj)
            csv_writer.writerow(list_of_elem)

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
    append_list_as_row(Result_path, title)

    OSMIdToCellId = {}
    for MappingItem in OSMSource:
        if MappingItem[0] in OSMIdToCellId:
            # Ignore the additional polygon to keep everything unambiguous
            pass
        OSMIdToCellId[MappingItem[0]] = MappingItem[2]

    for asset in range(exposureSource.shape[0]):
        exposureArr = list(exposureSource.loc[asset])
        origin_id = originids[asset]
        respectiveCellId = OSMIdToCellId[origin_id]
        exposureArr.append(respectiveCellId)
        append_list_as_row(Result_path, exposureArr)

    print("Execution time of the script", (datetime.datetime.now() - startTime))
