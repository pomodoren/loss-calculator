#!/usr/bin/python3

# Copyright (c) 2021-2025:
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
import h5py
import re
from scipy.interpolate import griddata
from shapely.geometry import MultiPoint, Point
import pandas as pd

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
    im_types: list[str]
    header: list[str]

    def save_to_csv(self, out_filepath: str, delimiter: str = ",") -> None:
        """
        Save ground-motion field to CSV file.

        Args:
            out_filepath (str):
                Filepath to store result
            delimiter (str, optional, default: ','):
                Delimiter character for the CSV file
        """

        header_line = delimiter.join(self.header)
        np.savetxt(
            out_filepath,
            self.data,
            header=header_line,
            delimiter=delimiter,
            comments="",
        )
        logger.info(f"Stored ground motion field at {out_filepath}.")

    @classmethod
    def load_openquake_gmf(cls, in_filepath: str, delimiter=","):
        """
        Loads a ground-motion field from a csv file.

        Args:
            in_filepath (str):
                Filepath to a CSV file containing header information and ground-motion data.
            delimiter (str):
                Delimiter character for the CSV file.

        Returns:
            GMField:
                An instance of the GMField data class containing PGA and SA values at multiple
                periods in a 2D NumPy array, along with associated metadata (intensity measure
                types and headers).
        """

        with open(in_filepath) as gmf:
            header = gmf.readline().strip().split(delimiter)
            header = [h.replace("gmv_", "") for h in header]
            im_types = header[2:]

        data = np.loadtxt(in_filepath, delimiter=delimiter, skiprows=1)

        return cls(data=data, im_types=im_types, header=header)

    @staticmethod
    def interpolate_avg_sa(
        shakemap_ln_sa_values_flat: dict[float, np.ndarray],
        target_period: float,
        available_periods: list[float],
        number_of_rows: int,
    ) -> np.ndarray:
        """
        Computes the average spectral acceleration (SA) at the `target_period`.
        The method follows the definition of average SA as used in the vulnerability functions
        by Iacoletti et al. (2023). This averaging method uses 10 logarithmically spaced
        subperiods (`t_sub`) between 0.2×`target_period` and 1.5×`target_period`. As a result,
        average SA is only computed for `target_period` values of 1.5 & 2.0, as the ShakeMap
        provides SA data only within the period range of 0.3 to 3.0 seconds, in the natural
        logarithm of g unit. Since the interpolation is performed in log-log space (i.e., both
        period and SA values are in the logarithmic scale), the final result is converted back
        to linear space.

        Args:
            shakemap_ln_sa_values_flat (dict[float, np.ndarray]):
                Dictionary mapping period of each available SA (float) to a 1D array of ln(SA)
                values (shape: number_of_rows,) at that period. The naming indicates the unit
                of SAs provided by the ShakeMap which is the natural logarithm of g.
            target_period (float):
                Target period at which the average SA is to be computed.
            available_periods (list[float]):
                List of available periods in the ShakeMap data.
            number_of_rows (int):
                Number of spatial locations/grid points for which SA is provided.

        Returns:
            np.ndarray:
                Array of average spectral acceleration (SA) values (in units of g) at the
                `target_period` for each spatial location in the shape of `(number_of_rows,)`.
        """

        t_sub = np.geomspace(0.2 * target_period, 1.5 * target_period, 10)
        log_available_periods = np.log(available_periods)
        interpolated_ln_sa_values = []
        for single_t_sub in t_sub:
            log_t = np.log(single_t_sub)
            y_vals = [shakemap_ln_sa_values_flat[p] for p in available_periods]
            interpolated = np.array(
                [
                    np.interp(log_t, log_available_periods, [y[i] for y in y_vals])
                    for i in range(number_of_rows)
                ]
            )
            interpolated_ln_sa_values.append(interpolated)
        avg_ln_sa = np.mean(interpolated_ln_sa_values, axis=0)
        return np.exp(avg_ln_sa)

    @staticmethod
    def extrapolate_sa(
        ln_target_period: float,
        p1: float,
        p2: float,
        y1: np.ndarray,
        y2: np.ndarray,
        number_of_rows: int,
    ) -> np.ndarray:
        """
        Extrapolates spectral acceleration (SA) values for a given period. The input SA values
        are in the natural logarithm of g units, and extrapolation is performed in log-log space
        (i.e., both period and SA values are in logarithmic scale). The final result is
        converted back to linear space.

        This function is used when the target period lies outside the range of available
        periods provided by the ShakeMap. It performs linear extrapolation on the logarithm
        of spectral acceleration values (ln(SA)) versus the logarithm of periods (ln(T)).

        Args:
            ln_target_period (float):
                Natural logarithm of the target period at which SA is required.
            p1 (float):
                First period used for extrapolation (either lowest or highest available).
            p2 (float):
                Second period used for extrapolation (adjacent to p1).
            y1 (np.ndarray):
                Flattened array of ln(SA) values at period p1 (length = number_of_rows).
            y2 (np.ndarray):
                Flattened array of ln(SA) values at period p2 (length = number_of_rows).
            number_of_rows (int):
                Total number of spatial grid points (rows) for which SA values are computed.

        Returns:
            np.ndarray:
                Extrapolated SA values at the target period, in linear units (g), as a flattened
                array of shape `(number_of_rows,)`.
        """
        ln_p1, ln_p2 = np.log(p1), np.log(p2)
        extrapolated = np.array(
            [
                # Linear extrapolation in log-log space using np.interp (extrapolates if the
                # target period is outside [p1, p2])
                np.interp(ln_target_period, [ln_p1, ln_p2], [y1[i], y2[i]])
                for i in range(number_of_rows)
            ]
        )
        return np.exp(extrapolated)

    @staticmethod
    def interpolate_sa(
        ln_target_period: float,
        lower: float,
        upper: float,
        y_lower: np.ndarray,
        y_upper: np.ndarray,
        number_of_rows: int,
    ) -> np.ndarray:
        """
        Interpolates spectral acceleration (SA) values for a given period. The input SA values
        are in the natural logarithm of g units, and interpolation is performed in log-log
        space (i.e., both period and SA values are in logarithmic scale).
        The final result is converted back to linear space.

        This function is used when the target period lies between two available periods for
        which its SA is provided by the ShakeMap. It performs linear interpolation on the
        logarithm of spectral acceleration values (ln(SA)) versus the logarithm of periods
        (ln(T)).

        Args:
            ln_target_period (float):
                Natural logarithm of the target period at which SA is required.
            lower (float):
                Lower bounding period, SA of which is available in the ShakeMap data.
            upper (float):
                Upper bounding period, SA of which is available in the ShakeMap data.
            y_lower (np.ndarray):
                Flattened array of ln(SA) values at the lower period (length = number_of_rows).
            y_upper (np.ndarray):
                Flattened array of ln(SA) values at the upper period (length = number_of_rows).
            number_of_rows (int):
                Total number of spatial grid points (rows) for which SA values are computed.

        Returns:
            np.ndarray:
                Interpolated SA values at the target period, in linear units (g), as a flattened
                array of shape `(number_of_rows,)`.
        """

        ln_lower, ln_upper = np.log(lower), np.log(upper)
        interpolated = np.array(
            [
                np.interp(ln_target_period, [ln_lower, ln_upper], [y_lower[i], y_upper[i]])
                for i in range(number_of_rows)
            ]
        )
        return np.exp(interpolated)

    @classmethod
    # TODO: currently only from hdf Iacolleti's all SA periods can be interpolated. should make
    #  sure from the csv the same interpolation can also run.
    def load_usgs_shakemap(cls, in_filepath: str, use_avg_sa: bool = False):
        """
        Loads a ground-motion field from a USGS ShakeMap (in HDF5 format) and computes spectral
        acceleration (SA) values at a set of target periods.

        ShakeMap typically provides SA values at periods 0.3, 0.6, 1.0 and 3.0 seconds. To
        support additional periods (e.g., 0.05, 0.2, 0.4, 0.8, 1.5, 2.0), this function either:

        - Performs linear log-log interpolation between available SA periods (default), or
        - If `use_avg_sa=True`, computes the geometric mean over 10 logarithmically spaced
          subperiods between 0.2*T and 1.5*T. This averaging is only performed for target
          periods where both 0.2*T and 1.5*T fall within the range of available ShakeMap SA
          periods. This ensures that subperiods used for averaging can be interpolated from the
          provided SA values. Typically, this allows averaging for target periods such as 1.5
          and 2.0 seconds. For other target periods, log-log interpolation is applied.
          This averaging method is used to support compatibility with cumulative vulnerability
          functions from Iacoletti et al. (2023), which require average SA values over a period
          range.

        Args:
            in_filepath (str):
                Path to the input ShakeMap HDF5 file.
            use_avg_sa (bool, optional, default: False):
                If True, compute average SA using geometric mean of subperiods. If False, use
                log-log interpolation.

        Returns:
            GMField:
                An instance of the GMField dataclass containing PGA and SA values at multiple
                periods in a 2D NumPy array, along with associated metadata (intensity measure
                types and headers).
        """

        # Required target periods. Other than 0.3, 0.6 & 1.0, other target periods are required
        # when using the Iacoletti's cumulative vulnerability functions.
        target_periods = [0.05, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0, 3.0]
        # Periods for which the SA value is provided by the ShakeMap.
        provided_periods = []
        # Will contain the 2D grid of SA values directly from ShakeMap.
        shakemap_ln_sa_values_flat = {}

        with h5py.File(in_filepath, "r") as hdf:
            # Load PGA data and associated spatial grid metadata from ShakeMap HDF5.
            pga_mean = np.array(hdf["arrays/imts/GREATER_OF_TWO_HORIZONTAL/PGA/mean"])
            xmin = hdf["arrays/imts/GREATER_OF_TWO_HORIZONTAL/PGA/mean"].attrs["xmin"]
            ymin = hdf["arrays/imts/GREATER_OF_TWO_HORIZONTAL/PGA/mean"].attrs["ymin"]
            xmax = hdf["arrays/imts/GREATER_OF_TWO_HORIZONTAL/PGA/mean"].attrs["xmax"]
            ymax = hdf["arrays/imts/GREATER_OF_TWO_HORIZONTAL/PGA/mean"].attrs["ymax"]

            # Attempt to load SA data for each target period. If not available, it will be
            # interpolated later.
            for target_period in target_periods:
                dataset_path = f"arrays/imts/GREATER_OF_TWO_HORIZONTAL/SA({target_period})/mean"
                try:
                    # Flattening the 2D grid of SA values directly from ShakeMap as 1D array.
                    shakemap_ln_sa_values_flat[target_period] = np.array(
                        hdf[dataset_path]
                    ).flatten(order="F")
                    provided_periods.append(target_period)
                    logger.info(f"SA({target_period}) is provided in the ShakeMap file.")
                except KeyError:
                    logger.info(f"SA({target_period}) was not found in the ShakeMap file.")

        gmf = pga_mean
        number_of_lats, number_of_lons = gmf.shape
        number_of_rows = number_of_lats * number_of_lons

        x_range = np.linspace(xmin, xmax, number_of_lons)
        y_range = np.linspace(ymin, ymax, number_of_lats)
        lon_vals = np.repeat(x_range, number_of_lats)
        lat_vals = np.tile(y_range[::-1], number_of_lons)

        # Initialize result dictionary with lon/lat and PGA values.
        result_data = {
            "lon": lon_vals,
            "lat": lat_vals,
            "PGA": np.exp(pga_mean.flatten(order="F")),
        }

        available_periods = sorted(shakemap_ln_sa_values_flat.keys())

        for target_period in target_periods:
            key = f"gmv_SA({target_period})"
            key = f"SA({target_period})"
            ln_target_period = np.log(target_period)

            # All the interpolations and extrapolations are linear in log-log space.
            # Case 1: SA is directly available in ShakeMap.
            if target_period in shakemap_ln_sa_values_flat:
                result_data[key] = np.exp(shakemap_ln_sa_values_flat[target_period])
                continue

            # Case 2: Use average SA if applicable,
            # In this case only SA(1.5) & SA(2.0) are computed by geometric mean over 10
            # logarithmically spaced subperiods ranging from 0.2*T to1.5*T, each of which is
            # computed by linear interpolation in log-log space from the provided SA values at
            # various periods (0.3,0.6,1.0 & 3.0) by the USGS ShakeMap.
            if use_avg_sa and (
                0.2 * target_period >= available_periods[0]
                and 1.5 * target_period <= available_periods[-1]
            ):
                result_data[key] = cls.interpolate_avg_sa(
                    shakemap_ln_sa_values_flat,
                    target_period,
                    available_periods,
                    number_of_rows,
                )
                continue

            # Case 3: Extrapolate below available period range.
            if target_period < available_periods[0]:
                p1, p2 = available_periods[:2]
                y1, y2 = shakemap_ln_sa_values_flat[p1], shakemap_ln_sa_values_flat[p2]
                result_data[key] = cls.extrapolate_sa(
                    ln_target_period, p1, p2, y1, y2, number_of_rows
                )
                continue

            # Case 4: Extrapolate above available period range.
            if target_period > available_periods[-1]:
                p1, p2 = available_periods[-2:]
                y1, y2 = shakemap_ln_sa_values_flat[p1], shakemap_ln_sa_values_flat[p2]
                result_data[key] = cls.extrapolate_sa(
                    ln_target_period, p1, p2, y1, y2, number_of_rows
                )
                continue

            # Case 5: Interpolate between two available periods.
            lower = max([p for p in available_periods if p < target_period], default=None)
            upper = min([p for p in available_periods if p > target_period], default=None)

            if lower is not None and upper is not None:
                y_lower = shakemap_ln_sa_values_flat[lower]
                y_upper = shakemap_ln_sa_values_flat[upper]
                result_data[key] = cls.interpolate_sa(
                    ln_target_period, lower, upper, y_lower, y_upper, number_of_rows
                )
            else:
                logger.warning(
                    f"Cannot interpolate/extrapolate SA({target_period}): "
                    f"insufficient surrounding periods."
                )

        # Assemble output data array and headers for the GMField instance.
        header = list(result_data.keys())
        data_array = np.column_stack([result_data[k] for k in header])
        # Ground motion types.
        im_types = header[2:]

        return cls(data=data_array, im_types=im_types, header=header)

    @classmethod
    def find_all_sa_periods(cls, hdf_filepath: str) -> list[float]:
        """
        Scans the ShakeMap HDF5 file and returns all available SA periods found under
        'arrays/imts/GREATER_OF_TWO_HORIZONTAL/'.

        Args:
            hdf_filepath (str):
                Path to the ShakeMap HDF5 file.

        Returns:
            list[float]:
                Sorted list of available SA periods.
        """

        sa_periods = []
        # Regex to match SA(period).
        pattern = re.compile(r"SA\(([\d\.]+)\)")

        with h5py.File(hdf_filepath, "r") as hdf:
            imt_group = hdf.get("arrays/imts/GREATER_OF_TWO_HORIZONTAL", None)
            if imt_group is None:
                print("No `GREATER_OF_TWO_HORIZONTAL` group found in HDF5 file.")
                return []

            for key in imt_group.keys():
                match = pattern.match(key)
                if match:
                    period_str = match.group(1)
                    try:
                        period = float(period_str)
                        sa_periods.append(period)
                    except ValueError:
                        # Skip if period cannot be converted to float value.
                        pass

        return sorted(sa_periods)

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
            np.array:
                Numpy array of centroid longitudes and latitudes (and IDs) of entities inside
                the hull.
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

    @staticmethod
    def filter_csv_exposure_to_gmf(exposure_df: pd.DataFrame, gm_field) -> pd.DataFrame:
        """
        Filters a pandas DataFrame of exposure points to only keep rows inside the GMField
        convex hull.

        Args:
            exposure_df (pd.DataFrame):
                DataFrame of exposure data with at least 'lon' and 'lat' columns.
            gm_field (GMField):
                Ground-motion field object containing .data[:,0] (longitude) and .data[:,1]
                (latitude).

        Returns:
            pd.DataFrame:
                Subset of exposure_df that falls inside the GMField convex hull, with the index
                reset.
        """
        gm_points = MultiPoint([tuple(pt) for pt in gm_field.data[:, 0:2]])
        gm_hull = gm_points.convex_hull
        mask_inside = exposure_df.apply(
            lambda row: gm_hull.covers(Point(row["lon"], row["lat"])), axis=1
        )
        # filtered_filepath = "filtered_exposure_func.csv"  # or any path you want
        # exposure_df.to_csv(filtered_filepath, index=False)
        return exposure_df[mask_inside].reset_index(drop=True)


def get_full_gm_field(gm_field, entity_data, method="linear"):
    """
    Creates an extended array of interpolated ground-motion values at all locations of the
    provided entities given an initial (coarse) ground-motion field. The values at the
    additional locations are computed using a two-dimensional interpolation, which by default
    is set to be linear. If the ground-motion field contains values for more than one
    intensity-measure type, this function will run the interpolation for each of the
    ground-motion intensity-measure types.

    Args:
        gm_field (GMField):
            Ground-motion field data object with an attribute `data` containing a Numpy array of
            longitudes, latitudes, and one or more ground-motion intensity values for different
            ground-motion intensity-measure types.
        entity_data (np.ndarray):
            Numpy array with columns containing values for longitude, latitude, and entity_id.
        method (str, optional, default: 'linear'):
            Interpolation method passed to `scipy.interpolate.griddata`. Options are: 'linear',
            'nearest', or 'cubic'.

    Returns:
        np.ndarray:
            A NumPy array of shape (n_entities, n_columns), where each row contains:
            [longitude, latitude, entity_id, gm_type_1, gm_type_2, ..., gm_type_n].
            The ground-motion values are interpolated at the entity locations.
    """
    # TODO  Interpolation Behavior Note
    #  In an experiment, when I reduced the shakemap to only 4 corner points, the interpolated
    #  result changed, confirming griddata was using other nearby points in the full dataset. If
    #  I want interpolation to behave as if only the 4 closest points were used (like inside a
    #  square), I need to switch to bilinear interpolation, which always uses just those 4
    #  surrounding grid points, but this requires the shakemap to be on a regular grid.

    # Prepare the input locations for interpolation.
    input_locations = np.vstack((gm_field.data[:, 0], gm_field.data[:, 1])).transpose()
    # Create an array from all locations of the given entities.
    output_locations = np.vstack((entity_data[:, 0], entity_data[:, 1])).transpose()
    # Initialize the return variable.
    full_gm_field = np.column_stack(
        (
            np.array(entity_data[:, 0]),
            np.array(entity_data[:, 1]),
            np.array(entity_data[:, 2]),
        )
    )
    # The loop iterates over all columns of the ground-motion field and computes interpolated
    # values for each given ground-motion type. The first two columns are longitude, latitude.
    for gm_type in range(2, gm_field.data.shape[1], 1):
        # The input ground-motion values for interpolation for gm_type.
        gm_values_input = gm_field.data[:, gm_type]
        # Triangular interpolation using Delaunay triangulation, meaning it may use points other
        # than the 4 closest, depending on how triangles are formed from all the ground-shaking.
        # points.
        gm_values_interpolated = griddata(
            input_locations, gm_values_input, output_locations, method=method
        )
        # Add the interpolated values to the return variable.
        full_gm_field = np.column_stack((full_gm_field, gm_values_interpolated))
    return full_gm_field
