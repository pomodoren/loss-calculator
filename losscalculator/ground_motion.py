#!/usr/bin/python3

# Copyright (c) 2021-2022:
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
from dataclasses import dataclass

import numpy as np
from typing import List

logger = logging.getLogger(__name__)


@dataclass
class GMField:
    """
    Dataclass containing a ground-motion field.

    Attributes:
        self.data:
            Ground-motion data as 2D numpy array
        self.im_types:
            Header information associated with ground-motion data only
        self.header:
            Full header information
    """

    data: np.array
    im_types: List[str]
    header: List[str]

    def save_to_csv(self, out_filepath: str, delimiter=",") -> None:
        """
        Save ground-motion field to CSV file.

        Args:
            out_filepath (str):
                Filepath to store result
            delimiter (str):
                Delimiter character for the CSV file
        """
        header_line = delimiter.join(self.header)
        np.savetxt(out_filepath, self.data, header=header_line, delimiter=delimiter)
        logger.info(f"Stored ground motion field at {out_filepath}")

    @classmethod
    def load_from_csv(cls, in_filepath: str, delimiter=","):
        """
        Loads a ground-motion field from a csv file

        Args:
            in_filepath (str):
                Filepath to a CSV file containing header information and ground-motion data
            delimiter (str):
                Delimiter character for the CSV file

        Returns:
            GMField instance
        """

        with open(in_filepath) as gmf:
            header = gmf.readline().strip().split(delimiter)
            im_types = header[2:]

        data = np.loadtxt(in_filepath, delimiter=delimiter, skiprows=1)

        return cls(data=data, im_types=im_types, header=header)

    def get_extent(self):
        """
        Gets the extent (bounding box) of the ground-motion field as minimum and maximum values
        over longitude and latitude

        Returns:
            Tuple of lon-min, lon-max, lat-min, lat-max
        """

        return (
            np.amin(self.data[:, 0]),
            np.amax(self.data[:, 0]),
            np.amin(self.data[:, 1]),
            np.amax(self.data[:, 1]),
        )

    @staticmethod
    def get_entity_in_gmf_hull(exposure_database, gm_field):
        """
        Gets the hull of the ground-motion field and returns the entities whose centroids are
        located inside the hull.

        Args:
            exposure_database (SpatiaLiteExposure):
                Exposure model database with `Entity` table containing the geometries
                named as `geom`.
            gm_field (GMField):
                Ground-motion field as GMField instance.

        Returns:
            Numpy array of entity's centroid locations (and id) which are inside the hull.
        """

        gm_locations_multipoint = ",".join(
            [f"({gmf_lon} {gmf_lat})" for gmf_lon, gmf_lat in gm_field.data[:, 0:2]]
        )
        gm_locations_multipoint_wkt = f"MULTIPOINT({gm_locations_multipoint})"
        sql_statement = f"""
                SELECT X(ST_Centroid(geom)) AS lon, Y(ST_Centroid(geom)) AS lat, id
                FROM Entity
                WHERE
                    ST_Contains(
                        ST_ConvexHull(ST_GeomFromText('{gm_locations_multipoint_wkt}', 4326)),
                        centroid(geom)
                    )
                """
        exposure_database.cursor.execute(sql_statement)
        entity_locations = np.array(exposure_database.cursor.fetchall())
        return entity_locations
