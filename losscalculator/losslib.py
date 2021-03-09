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
from scipy.interpolate import griddata
import csv
from scipy import interpolate
import re


def get_full_gm_field(gm_field, lons, lats, method="linear"):

    """
    Returns ground-motion values using 2-dimensional interpolation for the
    given longitudes and latitudes. The deafult interpolation method is linear.

    Input:
    ------
    - gm_field: (Numpy nd-array of shape(m,n); m records with long,
        lat, and n-2 gm-types)
        contains locations and the ground-motion values of each location
        in the format of lon, lat, gmValueofType1, gmValueofType2, ...,
        gmValueofTypeN.
        Please note that if the gm_field contains values for
        more than one ground-motion type, This function will do
        interpolation multiple times and each time using one of the
        gmValueTypes with the format as below:
        [lon, lat, gmValueofType1, gmValueofType2, ..., gmValueofTypeN]
        As an example:
        [23.6875,38.3402777778,'PGA','SA(0.3)','SA(0.6)','SA(1.0)']
        Example extract:
        >>> gm_field
        array([
            [2.289e+01, 3.631e+01, 4.822e-03, 1.255e-02, 8.736e-03, 5.612e-03],
            [2.289e+01, 3.632e+01, 4.830e-03, 1.257e-02, 8.748e-03, 5.619e-03],
            ...,
            [2.410e+01, 3.818e+01, 4.961e-02, 1.078e-01, 7.710e-02, 4.852e-02]
            ])

    - lons: (pandas.DataFrame(series) OR numpy-1darray of len a)
        longitudes of the locations we want to interpolate over.
        Example extract:
        >>> lons
        23.6875
        ...
        24.0264

    - lats: (pandas.DataFrame(series) OR numpy-1darray of len a)
        latitudes of the locations we want to interpolate over.
        Example extract:
        >>> lats
        38.340278
        ...
        37.651389

    - method: (string), optional
        {‘linear’, ‘nearest’, ‘cubic’}, optional'. Linear by default.

    Output:
    -------
    - full_gm_field: (numpy-ndarray of shape(a,n))
        an array of logitudes and latitudes along with their interpolated values
        Example extract:
        >>> full_gm_field
        array([
        [2.36e+01, 3.83e+01, 1.79e-01, 3.62e-01, 2.52e-01, 1.52e-01],
        ...,
        [2.40e+01, 3.76e+01, 2.03e-02, 4.61e-02, 3.07e-02, 1.81e-02]
        ])
    """

    # points_given: the input points for interpolation
    points_given = np.vstack((gm_field[:, 0], gm_field[:, 1])).transpose()
    # points_todo: points to do interpolation over
    points_todo = np.vstack((lons, lats)).transpose()
    full_gm_field = np.vstack((np.array(lons), np.array(lats))).transpose()
    # Griddata Interpolation
    # The loop changes over the columns of the ground motion field and enables
    # us to have interpolation for all different given ground-motion types.
    # Please note that the columns follow the order below:
    # lon,lat,gmValueofType1,gmValueofType2,etc. We want to do the interpolation
    # over all the ground motion types. Thus the range begins from third column
    # to the last column of the gm_field.
    for gm_type in range(2, gm_field.shape[1], 1):
        # gmvs_given: the input ground-motion values for interpolation.
        gmvs_given = gm_field[:, gm_type]
        # gm_value_griddata : interpolated values for each ground motion type.
        gm_value_griddata = griddata(points_given, gmvs_given, points_todo, method=method)
        full_gm_field = np.column_stack((full_gm_field, gm_value_griddata))
    return full_gm_field


def find_SA_frequency(SA_gm):
    """
    Among the ground-motion types, SA-type naming includes an additional number
    in parentheses indicating the frequency. This function extracts this
    number as float from the given SA ground-motion as a string. The number is given as a list
    of a single string, so it is extracted using the index ([o]) and then converted to float.

    Input:
    ------
    - SA_gm: (string)
        Example extract:
        >>> SA_gm
        'SA(1)'

    Output:
    ------
    - SA_frequency: (float)
        Example extract:
        >>> SA_frequency
        1.0
    """
    SA_frequency = float(re.findall(r"\d+\.\d+|\d+", SA_gm)[0])
    return SA_frequency


def taxonomy_to_fragility(gm_type_index_map, taxonomy_to_fragility_source, fragility_pathname):
    """
    Creates an extended map of taxonomies to fragility function.
    The input map 'taxonomy_to_fragility_source' contains the mapping for each
    taxonomy to a fragility function file from which the ground-motion type is
    read to be written to the extended map 'taxonomy_to_fragility_map'.

    Input:
    ------
    - gm_type_index_map: (dictionary)
        key: ground-motion type; value: column number in the ground-motion
        field file
        Example extract:
        >>> gm_type_index_map
        {'gmv_PGA': 2, 'gmv_SA(0.3)': 3, 'gmv_SA(0.6)': 4, 'gmv_SA(1)': 5}

    - taxonomy_to_fragility_source: (csv.reader)
        taxonomy to fragility-function file map following the format:
        [taxonomy_string, fragility-function_filename, 'weight'], [...]
        Example file extract:
        ['CR/LDUAL+CDM/HBET:6-/11.0', 'CR_LDUAL-DUM_H6', '1']
        ['CR/LDUAL+CDM/HBET:6-/5.0', 'CR_LDUAL-DUL_H6', '1']
        ['CR/LDUAL+CDM/HBET:6-/SOS/11.0', 'CR_LDUAL-DUL_H6', '1']
        ...

    - fragility_pathname: (string)
        directory of fragility-function files
        Example extract:
        >>> fragility_pathname
        '/home/laptop/fragilities'


    Output:
    ------
    - taxonomy_to_fragility_map: (Dictionary)
        containing the taxonomy to fragility function map considering the
        ground-motion types. It follows the format:
        {taxonomy_string: [fragility-function_filename, column of
        ground-motion_type in ground-motion_field file]}
        Example extract:
        {'CR/LDUAL+CDM/HBET:6-/11.0': ['CR_LDUAL-DUM_H6', 4],
         'CR/LDUAL+CDM/HBET:6-/5.0': ['CR_LDUAL-DUL_H6', 4],
         'CR/LDUAL+CDM/HBET:6-/SOS/11.0': ['CR_LDUAL-DUL_H6', 4], ... }
    """

    # Prepare return variable
    taxonomy_to_fragility_map = {}

    # List of ground-motion types in the ground-motion field file
    gm_types_from_gm_field = list(gm_type_index_map.keys())
    # List of ground-motion types column numbers in the groun-motion field file
    gm_type_column_number_from_gm_field = list(gm_type_index_map.values())

    # Loop through the taxonomy-to-fragility-function map
    for map_entry in taxonomy_to_fragility_source:
        # Open the fragility-function file corresponding to the taxonomy in 'map_entry[1]'
        fragility_function = list(
            csv.reader(open(fragility_pathname + "/" + map_entry[1] + ".csv"))
        )
        # Check if already one fragility function for a given GM type has been selected
        if map_entry[0] in taxonomy_to_fragility_map:
            # Ignore the additional fragility function to keep everything unambiguous
            continue
        fragility_function_gmt = fragility_function[0][0]
        # Detecting if the ground-motion type in the fragility functions is of type `SA`.
        if re.search("SA", fragility_function_gmt):
            # Extracting the SA frequency of the fragility function).
            SA_type_in_fragility_function = find_SA_frequency(fragility_function_gmt)
            # Looping through the gm_type_index_map dictionary keys which are
            # the ground-motion types of the ground-motion field file
            for gm_type in gm_type_index_map:
                # Considering only ground-motion types of SA kind.
                if gm_type.startswith("gmv_SA("):
                    SA_type_in_gm_type_index_map = find_SA_frequency(gm_type)
                    # Checking if the SA frequency is the same in both
                    # fragility function and the ground-motion field file
                    if SA_type_in_gm_type_index_map == SA_type_in_fragility_function:
                        # Taking the column number of the ground-motion type (of the fragility
                        # function) in the ground-motion field file.
                        gm_type_column_number = gm_type_index_map[gm_type]
                        fragility_function_gm_type = gm_types_from_gm_field[
                            gm_type_column_number_from_gm_field.index(gm_type_column_number)
                        ]
                        break
        else:
            # The header of the ground-motion-field file contains a `gmv_` prefix which
            # is kept to stay compatible with `OpenQuake`.
            gm_type_column_number = gm_type_index_map["gmv_" + fragility_function_gmt]
            fragility_function_gm_type = gm_types_from_gm_field[
                gm_type_column_number_from_gm_field.index(gm_type_column_number)
            ]

        taxonomy_to_fragility_map[map_entry[0]] = [
            map_entry[1],
            gm_type_column_number,
            fragility_function_gm_type,
        ]
    return taxonomy_to_fragility_map


def get_PoEs(fragility_function, gm_value):
    """
    This function interpolates PoE values (for slight,moderate,extensive and
    complete damages (Lines 2, 3, 4 and 5 of the fragility function
    respectively)), considering the ground-motion value (in the first line of
    the fragility function).

    Input:
    ------
    - gm_value : (int OR float)
        value of the ground-motion.
        Example extract:
        >>> gm_value
            2.152E-02

    - fragility_function: (Numpy nd-array of shape (5,100) in our case;
        An array with different levels of a ground_motion type as its first record
        and probabilities of exceeding slight, moderate, extensive and complete damage states
        corresponding to each level as the 2nd to 5th record.

        Example extract:
        >>> fragility_function
        array([
            [5.0e-02, 5.2-02, 5.4-02, 5.6e-02, ..., 3.414451e+00],
            [0.0e+00, 0.0e+00, 0.0e+00, 0.0e+00, ..., 8.878820e-01],
            [0.0e+00, 0.0e+00, 0.0e+00, 0.0e+00, ..., 4.696100e-01],
            [0.0e+00, 0.0e+00, 0.0e+00, 0.0e+00, ..., 2.454840e-01],
            [0.0e+00, 0.0e+00, 0.0e+00, 0.0e+00, ..., 1.368970e-01]
            ])

    Output:
    ------
    - PoEs: (list)
        A list with element as probabilities of exceedance.
        Example extract:
        >>> PoEs
        [0.73, 0.52, 0.32, 0.18]

    - PoOs: (list)
        A list with element as probabilities of occurence.
        Example extract:
        >>> PoOs
        [0.27, 0.21, 0.2 , 0.14, 0.18]
    """
    # Define and extract intensity measure level values, slight, moderate,
    # extensive and complete damage probabilities of exceedance from the
    # fragility function
    imls = fragility_function[0]
    PoEs_slight = fragility_function[1]
    PoEs_moderate = fragility_function[2]
    PoEs_extensive = fragility_function[3]
    PoEs_complete = fragility_function[4]
    # If the ground-motion value is smaller than the smallest intesity measure
    # level defined in the fragility-funtion, we have no damages, therefore the
    # Probability of exceeding any of the damage states is zero and the
    # probaility of occurence for no-damage, slight-damage, moderate-damage,
    # extensive-damage, complete-damage is equal to 1,0,0,0,0 respectively.
    if gm_value < imls[0]:
        PoEs = [1, 0, 0, 0, 0]
        PoOs = [1, 0, 0, 0, 0]

    # in the case where our ground-motion value is bigger than the largest iml
    elif gm_value > imls[-1]:

        iml_min = imls[-2]
        index_iml_min = -2
        iml_max = imls[-1]
        index_iml_max = -1
        x = [iml_min, iml_max]
        PoEs = [1]

        for Poes in [PoEs_slight, PoEs_moderate, PoEs_extensive, PoEs_complete]:
            y = [Poes[index_iml_min], Poes[index_iml_max]]
            f = interpolate.interp1d(x, y, fill_value="extrapolate")
            PoEs.append(f(gm_value))
        # Calculating PoOs
        # pylint: disable=E1130
        PoOs = list(-np.diff(PoEs))
        PoOs.append(PoEs[-1])

    # In the case where our ground-motion value is in the range of defined imls
    else:
        # Largest iml that is smaller than the given ground-motion value
        iml_min = imls[imls < gm_value].max()
        # Finding index of the iml_min
        index_iml_min = np.searchsorted(imls, iml_min, side="left")
        # Smallest iml that is larger than the given ground-motion value
        iml_max = imls[imls > gm_value].min()
        # Finding index of the iml_max
        index_iml_max = np.searchsorted(imls, iml_max, side="left")

        # Two bounds of the interpolation
        x = [iml_min, iml_max]
        # Prepare return value
        PoEs = [1]
        # Looping over all damage states
        for Poes in [PoEs_slight, PoEs_moderate, PoEs_extensive, PoEs_complete]:
            y = [Poes[index_iml_min], Poes[index_iml_max]]
            # interpolating PoE values for the given gm-value between x and y
            # range (using interpolation)
            PoEs.append(np.interp(gm_value, x, y))
        # Calculating PoOs
        # pylint: disable=E1130
        PoOs = list(-np.diff(PoEs))
        PoOs.append(PoEs[-1])
    return (PoEs[1:5], PoOs)
