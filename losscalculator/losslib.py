#!/usr/bin/env python3

# Copyright (c) 2020-2024:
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

from scipy.interpolate import griddata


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
        entity_data (Numpy array):
            Numpy array with columns containing values for longitude, latitude, and entity_id.
        method (str, optional, default: `linear'):
            Interpolation method used by the `griddata` function of SciPy. Possible values are
            ‘linear’, ‘nearest’, ‘cubic’.

    Returns:
        Numpy array with n columns: longitude, latitude, entity_id, ground-motion intensity of
        type 1, ground-motion intensity of type 2, ..., ground-motion intensity of type n-3.
    """

    # Prepare the input locations for interpolation
    input_locations = np.vstack((gm_field.data[:, 0], gm_field.data[:, 1])).transpose()
    # Create an array of all locations of the given entities
    output_locations = np.vstack((entity_data[:, 0], entity_data[:, 1])).transpose()
    # Initialize the return variable
    full_gm_field = np.column_stack(
        (np.array(entity_data[:, 0]), np.array(entity_data[:, 1]), np.array(entity_data[:, 2]))
    )
    # Interpolation of ground-motion intensity values
    # The loop iterates over all columns of the ground-motion field and computes interpolated
    # values for each given ground-motion type.
    # The data array in GMField stores the data as longitude, latitude, ground-motion intensity
    # of type 1, ground-motion intensity of type 2, etc.; thus the range of ground-motion
    # intensity values starts at the third column.
    for gm_type in range(2, gm_field.data.shape[1], 1):
        # The input ground-motion values for interpolation.
        gm_values_input = gm_field.data[:, gm_type]
        # Interpolate values for the given ground-motion type.
        gm_values_interpolated = griddata(
            input_locations, gm_values_input, output_locations, method=method
        )
        # Add the interpolated values to the return variable
        full_gm_field = np.column_stack((full_gm_field, gm_values_interpolated))
    return full_gm_field
