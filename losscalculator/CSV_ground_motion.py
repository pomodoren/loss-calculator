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
import h5py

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
        np.savetxt(
            out_filepath, self.data, header=header_line, delimiter=delimiter, comments=""
        )
        logger.info(f"Stored ground motion field at {out_filepath}")

    @classmethod
    def load_openquake_gmf(cls, in_filepath: str, delimiter=","):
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

    @classmethod
    def load_usgs_shakemap(cls, in_filepath: str):
        """
        Loads a ground-motion field from a USGS ShakeMap (in HDF5 format).
        Only PGA, SA(0.3) and SA(1.0) are used. Because SA(0.6) is not provided in the USGS
        ShakeMap, it is interpolated from the logarithm of SA(0.3) and SA(1.0).
        Intensity values in USGS ShakeMap file are given in units of ln(g) and converted to g.

        Args:
            in_filepath (str):
                Filepath to a USGS ShakeMap file.

        Returns:
            GMField instance
        """

        # Paths to PGA, SA(0.3) & SA(1.0) in the HDF5 file
        pga_mean_path = "arrays/imts/GREATER_OF_TWO_HORIZONTAL/PGA/mean"
        sa03_mean_path = "arrays/imts/GREATER_OF_TWO_HORIZONTAL/SA(0.3)/mean"
        sa10_mean_path = "arrays/imts/GREATER_OF_TWO_HORIZONTAL/SA(1.0)/mean"
        with h5py.File(in_filepath, "r") as hdf:
            # Extracting the min and max values of the latitude and longitude for which the
            # intensities are measured
            xmin = hdf.get(pga_mean_path).attrs["xmin"]
            ymin = hdf.get(pga_mean_path).attrs["ymin"]
            xmax = hdf.get(pga_mean_path).attrs["xmax"]
            ymax = hdf.get(pga_mean_path).attrs["ymax"]
            gmf = np.array(hdf.get(pga_mean_path))
            pga_mean = np.array(hdf.get(pga_mean_path))
            sa03_mean = np.array(hdf.get(sa03_mean_path))
            data_sa10_mean = np.array(hdf.get(sa10_mean_path))

        number_of_lats = gmf.shape[0]
        number_of_lons = gmf.shape[1]
        # Computing the number of grid points
        number_of_rows_result_array = number_of_lats * number_of_lons

        x_range = np.linspace(xmin, xmax, number_of_lons)
        y_range = np.linspace(ymin, ymax, number_of_lats)

        # Initializing the resulting ground-motion field array with the six needed columns:
        # lon, lat, gmv_PGA, gmv_SA(0.3), gmv_SA(0.6), gmv_SA(1.0)
        result_array = np.zeros((number_of_rows_result_array, 6))
        header = ["lon", "lat", "gmv_PGA", "gmv_SA(0.3)", "gmv_SA(0.6)", "gmv_SA(1.0)"]

        # Add latitudes and longitudes
        result_array[:, 0] = np.repeat(x_range, number_of_lats)
        result_array[:, 1] = np.tile(y_range[::-1], number_of_lons)

        # All the intensity measures types have the shape of (number of latitudes, number of
        # longitudes). Considering the order of longitudes and latitudes in the result_array,
        # the intensity measure arrays needs to be flattened in a column-major order.
        # Intensities are given in units of ln(g) and are converted to g.
        sa03_mean_flattened = sa03_mean.flatten(order="F")
        sa10_mean_flattened = data_sa10_mean.flatten(order="F")
        result_array[:, 2] = np.exp(pga_mean.flatten(order="F"))
        result_array[:, 3] = np.exp(sa03_mean_flattened)
        result_array[:, 5] = np.exp(sa10_mean_flattened)

        sa_range = np.array([0.3, 1.0])
        sa_06 = 0.6
        ip_matrix = np.vstack([sa03_mean_flattened, sa10_mean_flattened])
        result_array[:, 4] = np.exp(
            [
                np.interp(sa_06, sa_range, ip_matrix[:, i])
                for i in range(number_of_rows_result_array)
            ]
        )

        return cls(data=result_array, im_types=header[2:], header=header)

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
    def get_entity_in_gmf_hull(exposure_data, gm_field, exposure_format="db"):
        """
        Gets the hull of the ground-motion field and returns the entities whose centroids are
        located inside the hull.

        Args:
            exposure_data (SpatiaLiteExposure):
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

        if exposure_format == "csv":
            # gmf_locations_zipped = zip(db['lon'], db['lat'])
            # gmf_locations = []
            # for gmf_location in gmf_locations_zipped:
            #     gmf_locations.append(tuple(gmf_location))
            #
            from shapely.geometry import Point
            # from shapely.geometry.polygon import Polygon
            #
            from shapely.geometry import Polygon
            #
            # # Create polygon from lists of points
            # x = [0.0, 0.0, 1.0, 1.0, 0.0]
            # y = [0.0, 1.0, 1.0, 0.0, 0.0]
            #
            # poly = Polygon(zip(x, y))
            print('CSV exposure in GMF')

            gm_field.data[:, 0:2]
            # exposure_data['point'] = exposure_data.apply(lambda row: Point(row['x'], row['y']), axis=1)
            # polygon = f"POLYGON({zip(exposure_data['lon'], exposure_data['lat'])})"
            # polygon = Polygon([(x1, y1), (x2, y2), (x3, y3), (x4, y4)])
            # gmf_hull = Polygon(zip(exposure_data['lon'], exposure_data['lat']))
            # gmf_hull = Polygon.orient(zip(gm_field.data[:, 0], gm_field.data[:, 1]))
            exposure_locations = zip(exposure_data['lon'], exposure_data['lat'])
            # print(tuple(exposure_data['lon'], exposure_data['lat']))
            # exposure_data['location'] = str(exposure_data['lon']).astype(str) + ',' + str(exposure_data['lat']).astype(str)
            exposure_data['location'] = exposure_data.apply(lambda row: Point(row['lon'], row['lat']), axis=1)
            # from shapely.geometry import Point


            # df['point'] = df.apply(lambda row: Point(row['x'], row['y']), axis=1)
            # polygon = Polygon([(x1, y1), (x2, y2), (x3, y3), (x4, y4)])
            # df_1 = df[df['point'].apply(polygon.contains)].copy()

            from scipy.spatial import ConvexHull, convex_hull_plot_2d

            import numpy as np

            # rng = np.random.default_rng()
            #
            # points = rng.random((30, 2))  # 30 random points in 2-D

            hull = ConvexHull(list(zip(gm_field.data[:, 0], gm_field.data[:, 1])))
            import pandas as pd
            df=pd.read_csv("/home/tara/Git_repositories/loss-calculator/loss-calculator-81f21d9ee362d01da22d0f584457d2cdbb7a80be/examples/example_cell/data/ground_motion_values.csv")
            arr = df[['lon','lat']].to_numpy()

            polylist = []
            for idx in hull.vertices:  # Indices of points forming the vertices of the convex hull.
                polylist.append(arr[idx])  # Append this index point to list
            # polylist[:2]
            # Out[61]: [array([ 757300.23175, 6432516.2335 ]), array([ 919182.325 , 7307516.6095])]

            p = Polygon(polylist)

            entity_locationss = exposure_data[exposure_data['location'].apply(p.contains)].copy()
            entity_locations=entity_locationss.to_numpy()
            print('manah')
            # A program to delete the lines whose location falls out of the hull

        else:
            sql_statement = f"""
                    SELECT X(ST_Centroid(geom)) AS lon, Y(ST_Centroid(geom)) AS lat, id
                    FROM Entity
                    WHERE
                        ST_Contains(
                            ST_ConvexHull(ST_GeomFromText('{gm_locations_multipoint_wkt}', 4326)),
                            centroid(geom)
                        )
                    """
            import numpy as np
            exposure_data.cursor.execute(sql_statement)
            entity_locations = np.array(exposure_data.cursor.fetchall())
        return entity_locations
