#!/usr/bin/env python3

# Copyright (C) 2020-2022:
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

import logging


# Initialize log
logger = logging.getLogger(__name__)


# class PreProcessorDatabase(ExposureDatabase):
#     """
#     The PreProcessorDatabase class extends the ExposureDatabase class by a function
#     to import exposure from CSV files.
#     """
#
#     def __init__(self, database_filepath, spatialite_filepath="mod_spatialite"):
#         ExposureDatabase.__init__(self, database_filepath, spatialite_filepath)
#
#     def import_exposure(
#         self,
#         import_search_pattern,
#         building_geometries_filepath,
#         table_name="buildings",
#         osm_id_field_name="osm_id",
#     ):
#         """
#         Import an exposure model given as OpenQuake-type exposure CSV files to the database.
#         In case the model contains assets describing buildings, the building polygons
#         need to be provided in an extra GeoPackage file.
#
#         Args:
#             import_search_pattern (str):
#                 The pattern of the exposure model files to import (e.g. 'data/*.csv').
#             building_geometries_filepath (str):
#                 File path of the building geometries (in EPSG:4326) as GeoPackage file.
#                 The geometries should be given in a table with name as given by `table_name`,
#                 the building IDs in the field with name as given by 'osm_id_field_name
#                 and the geometries in the field named `geom`.
#             table_name (str):
#                 Name of the table in the GeoPackage containing the building data
#                 (default: 'buildings')
#             osm_id_field_name (str):
#                 Name of the field in the table (`table_name`) containing the building IDs
#                 (default: 'osm_id')
#         """
#
#         self.create_tables()
#         # Create temporary storage for taxonomy strings, districts, entities, and quadkeys
#         taxonomy_list = []
#         district_list = []
#         entity_list = []
#         quadkey_list = []
#
#         if building_geometries_filepath:
#             self.import_buildings_from_gpkg(
#                 building_geometries_filepath,
#                 table_name,
#                 osm_id_field_name,
#             )
#             logger.info("Buildings imported")
#         else:
#             print(
#                 "Please provide the input `-g`,`--building-geometries` if there are any "
#                 + "building assets in the input exposure file(s)."
#             )
#
#         # Open input exposure file
#         file_list = glob.glob(import_search_pattern)
#         for exposure_filepath in file_list:
#             logger.info("Processing %s" % exposure_filepath)
#             with open(exposure_filepath) as csv_file:
#                 reader = csv.reader(csv_file, delimiter=",")
#                 next(reader)
#                 line_number = 0
#                 for asset in reader:
#                     taxonomy = asset[3]
#                     if taxonomy not in taxonomy_list:
#                         taxonomy_list.append(taxonomy)
#                     taxonomy_id = taxonomy_list.index(taxonomy)
#                     district = [asset[9], asset[8]]
#                     if district not in district_list:
#                         district_list.append(district)
#                     district_id = district_list.index(district)
#
#                     if asset[10].startswith("OSM_"):
#                         building_id = int(asset[10][4:])
#                         quadkey = self.get_quadkey(building_id)
#                     else:
#                         building_id = None
#                         quadkey = asset[10][5:]
#
#                     if [quadkey, district_id, building_id] not in entity_list:
#                         entity_list.append([quadkey, district_id, building_id])
#                     entity_id = entity_list.index([quadkey, district_id, building_id])
#                     self.insert_asset(
#                         entity_id,
#                         taxonomy_id,
#                         float(asset[4]),
#                         float(asset[5]),
#                         float(asset[6]),
#                         asset[7],
#                     )
#                     if quadkey not in quadkey_list:
#                         quadkey_list.append(quadkey)
#
#                     line_number += 1
#                     if line_number % 100000 == 0:
#                         logger.info("Imported asset %d" % line_number)
#                 logger.info("Assets imported")
#                 self.connection.commit()
#
#         for taxonomy in taxonomy_list:
#             self.insert_taxonomy(taxonomy_list.index(taxonomy), taxonomy)
#         self.connection.commit()
#         logger.debug("Taxonomies stored")
#
#         for district in district_list:
#             self.insert_district(district_list.index(district), district[0], district[1])
#         self.connection.commit()
#         logger.debug("Districts stored")
#
#         for entity in entity_list:
#             self.insert_entity(entity[0], entity[1], entity[2])
#         self.connection.commit()
#         logger.debug("Entities stored")
#
#         for quadkey in quadkey_list:
#             self.insert_tile_from_quadkey(quadkey)
#         self.connection.commit()
#         logger.debug("Tiles generated and stored")
#
#     def export_exposure(self, export_filepath):
#         """
#         Exports an exposure CSV file.
#
#         Export file example extract:
#         "id","lon","lat","taxonomy","number","structural","night","occupancy",
#             "admin_name","admin_id","tile_id","tile_geometry","building_id",
#             "building_geometry"
#         "GDE_Ind_64",23.71122313388688,37.97458194956127,"CR/LFINF+CDM/H:2",
#             0.225532,402838.427402,0.0,"Ind","GR_3514501","Athens",2427351736,
#             "POLYGON((23.711111 37.972222, 23.711111 37.972222))",458630414,
#             "MULTIPOLYGON(((23.711173 37.974563, 23.711236 37.974539, 23.71117 37.974563)))"
#
#         Args:
#             export_filepath (str):
#                 File path to the augmented exposure model CSV file.
#         """
#
#         export_file = open(export_filepath, mode="w")
#         fieldnames = [
#             "id",
#             "lon",
#             "lat",
#             "taxonomy",
#             "number",
#             "structural",
#             "night",
#             "occupancy",
#             "admin_name",
#             "admin_id",
#             "tile_id",
#             "tile_geometry",
#             "building_id",
#             "building_geometry",
#         ]
#         writer = csv.writer(
#             export_file,
#             delimiter=",",
#             quoting=csv.QUOTE_NONNUMERIC,
#         )
#         writer.writerow(fieldnames)
#
#         # Building asset exposure output
#         sql_statement = "SELECT Asset.entity_id, "
#         sql_statement += "X(ST_Centroid(Building.geom)), "
#         sql_statement += "Y(ST_Centroid(Building.geom)), "
#         sql_statement += "Taxonomy.taxonomy_string, "
#         sql_statement += "Asset.number, "
#         sql_statement += "Asset.structural, "
#         sql_statement += "Asset.night, "
#         sql_statement += "Asset.occupancy, "
#         sql_statement += "District.admin_name, "
#         sql_statement += "District.admin_id, "
#         sql_statement += "Tile.quadkey, "
#         sql_statement += "ST_AsText(Tile.geom), "
#         sql_statement += "Building.id, "
#         sql_statement += "ST_AsText(Building.geom) "
#         sql_statement += "FROM Asset INNER JOIN Building "
#         sql_statement += "ON Asset.building_id = Building.id "
#         sql_statement += "INNER JOIN Tile ON Building.quadkey = Tile.quadkey "
#         sql_statement += "INNER JOIN Taxonomy ON Asset.taxonomy_id = Taxonomy.id "
#         sql_statement += "INNER JOIN District ON Asset.district_id = District.id"
#         self.cursor.execute(sql_statement)
#         logger.debug("Output statement executed")
#
#         line_number = 0
#         for asset in self.cursor:
#             write_asset = [
#                 asset[0],
#                 asset[1],
#                 asset[2],
#                 asset[3],
#                 asset[4],
#                 asset[5],
#                 asset[6],
#                 asset[7],
#                 asset[8],
#                 asset[9],
#                 asset[10],
#                 asset[11],
#                 asset[12],
#                 asset[13],
#             ]
#             writer.writerow(write_asset)
#             line_number += 1
#             if line_number % 10000 == 0:
#                 logger.info("Exported line " + str(line_number))
#         logger.info("Exposure exported")
