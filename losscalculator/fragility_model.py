#!/usr/bin/python3

# Copyright (c) 2021-2024:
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

import csv
import glob
import xml.etree.ElementTree as ETree
from pathlib import Path

import numpy as np
from scipy.stats import lognorm
from typing import Dict
import logging

import losslib

logger = logging.getLogger()

DEFAULT_INTENSITY_TYPE_MAP = {
    "SA(0.05)": "gmv_SA(0.05)",
    "SA(0.2)": "gmv_SA(0.2)",
    "SA(0.3)": "gmv_SA(0.3)",
    "SA(0.4)": "gmv_SA(0.4)",
    "SA(0.6)": "gmv_SA(0.6)",
    "SA(0.8)": "gmv_SA(0.8)",
    "SA(1.0)": "gmv_SA(1.0)",
    "SA(1)": "gmv_SA(1.0)",
    "SA(2.0)": "gmv_SA(2.0)",
    "SA(3.0)": "gmv_SA(3.0)",
    "PGA": "gmv_PGA",
    "MMI": "gmv_MMI",
}


class FragilityModel:
    """
    General class to handle a complete fragility model as a set of fragility functions
    for different structural types
    """

    def __init__(
        self,
        fragility_source: str,
        im_types: list[str],
        intensity_type_map_filepath: str = None,
        taxonomy_map_filepath: str = None,
    ):
        """
        Initializing the fragility model by importing either an XML file with fragility
        functions or a set of fragility functions stored in CSV files from a directory
        and creating the intensity-measure map that maps intensity-measure types as given in
        the fragility functions to the ones in the ground-motion field file. It then creates
        a mapping dictionary between the intensity measure types and their respective
        column number in the ground-motion field file for faster access to data.
        This function is limited to one fragility function per building taxonomy.

        Dictionary structure for discrete functions (XML or CSV):
        'CR/LFINF+CDL/HBET:7-20/0.0':
            {'imv': array([2.225000e-03, 2.397000e-03, 2.581000e-03]),
             'slight': array([0.00000e+00, 0.00000e+00, 0.00000e+00]),
             'moderate': array([0.00000e+00, 0.00000e+00, 0.00000e+00]),
             'extensive': array([0.00000e+00, 0.00000e+00, 0.00000e+00]),
             'complete': array([0.00000e+00, 0.00000e+00, 0.00000e+00]),
             'format': 'discrete',
             'imt': 'SA(1)'}

        Dictionary structure for a continuous function:
        'CR/LFINF+CDL/HBET:7-20/0.0':
            {'slight': {'mean': "1.692", 'stddev': "1.179"},
             'moderate': {'mean': "1.692", 'stddev': "1.179"},
             'extensive': {'mean': "1.692", 'stddev': "1.179"},
             'complete': {'mean': "1.692", 'stddev': "1.179"},
             'format': 'continuous',
             'imt': 'SA(1)',
             'maxIML': "5",
             'minIML': "1e-10",
             'noDamageLimit': "0.05",
             'function': function object}

        Mapping dictionary example:
        {'PGA': 2, 'SA(0.3)': 3, 'SA(0.6)': 4, 'SA(1)': 5}

        Args:
            fragility_source (str):
                File path of an XML file containing fragility functions in NRML as
                provided by the Global Earthquake Model or a file search pattern
                for CSV files containing fragility functions (e.g.: 'csvfiles/*.csv')

            im_types (list[str]):
                intensity-measure types used in the ground-motion field.

            intensity_type_map_filepath (str):
                File path to a CSV file mapping the intensity types from the
                ground-motion field to intensity types as given in the fragility functions.
                If `None`, a default mapping will be applied.

                File example extract:

                in_fragility_function, in_ground_motion_field
                SA(0.3),gmv_SA(0.3)
                SA(0.6),gmv_SA(0.6)
                SA(1),gmv_SA(1.0)
                SA(1.0),gmv_SA(1.0)
                PGA,gmv_PGA

            taxonomy_map_filepath (str):
                File path to the mapping of taxonomy strings to their relevant
                fragility function names.

                File example extract:

                taxonomy,conversion
                CR+PC/LFM+CDN/H:1,CR_LFM-CDN_H1_0
                CR/LFM+CDN/H:1,CR_LFM-CDN_H1_0
                ...

        """

        self.fragility_functions = {}
        self.gm_type_column_map = {}
        self.taxonomy_map = {}
        self.limit_states = None
        self.num_limit_states = 0
        self.asset_category = None
        self.loss_category = None
        self.description = ""
        self.im_types = im_types

        # Load fragility functions from XML or CSV.
        if fragility_source.endswith(".xml"):
            logger.debug("The vulnerability source is in XML format.")
            self.load_from_xml(fragility_source)
        else:
            logger.debug("The vulnerability source is a Not in XML format.")
            self.load_from_csv_dir(fragility_source)

        # Load intensity type mapping.
        if intensity_type_map_filepath:
            self.intensity_type_map = losslib.read_mapping_file(intensity_type_map_filepath)
        else:
            logger.debug("`intensity_type_map_filepath` NOT given, using the default.")
            self.intensity_type_map = DEFAULT_INTENSITY_TYPE_MAP

        logger.debug("Loading taxonomy string to vulnerability/fragility function name map.")
        if taxonomy_map_filepath:
            self.taxonomy_map = losslib.read_mapping_file(taxonomy_map_filepath)

        # Building GM column index map from vulnerability model's expected intensity measure
        # types (e.g., 'PGA', 'SA(0.1)', etc.) to the corresponding column index in the ground
        # motion dataset. This is later used to extract the correct intensity value for each
        # asset from the list of available intensity types.
        self.gm_type_column_map = {
            model_im_type: im_types.index(gm_column_name)
            for model_im_type, gm_column_name in self.intensity_type_map.items()
            if gm_column_name in im_types
        }

    # @staticmethod
    def load_from_xml(self, xml_fragilities_filepath: str):
        counter = 0
        expected_limit_states_order = ["slight", "moderate", "extensive", "complete"]
        # Use XML file
        # if use_xml_fragilities:
        tree = ETree.parse(xml_fragilities_filepath)
        root = tree.getroot()[0]
        assert (
            "fragilityModel" in root.tag
        ), f"{xml_fragilities_filepath} does not contain a recognized fragility model"

        self.asset_category = root.attrib["assetCategory"]
        self.loss_category = root.attrib["lossCategory"]
        for child in root:
            if "description" in child.tag:
                self.description = child.text
            elif "limitStates" in child.tag:
                self.limit_states = child.text.split()
                self.num_limit_states = len(self.limit_states)
                # Ensure limit states order is consistent; throw error if not, to keep
                # `ImpactRatio` table insertion later correct. Counter makes sure that only
                # the first row in the fragility model is checked to reduce time cost.
                if counter == 0 :
                    if self.limit_states != expected_limit_states_order:
                        raise ValueError(
                            f"FragilityModel limit states are {self.limit_states}, but the expected order "
                            f"is {expected_limit_states_order}. This order is required to match the ImpactRatio table."
                        )
                counter += 1
            elif "fragilityFunction" in child.tag:
                limit_states = []
                # Intensity-measure type
                im_type = None
                parameters = {}
                # Import a discrete function
                if child.get("format") == "discrete":
                    # Intensity-measure values and probabilities of exceedance
                    for ichild in list(child):
                        key, value = ichild.items()[0]
                        if key == "imt":
                            im_type = value
                            im_value = np.array(list(map(float, ichild.text.split())))
                            parameters["imv"] = im_value
                        if key == "ls":
                            ls = value
                            values = np.array(list(map(float, ichild.text.split())))
                            parameters[ls] = values
                            limit_states.append(value)
                    parameters["format"] = child.get("format")
                    parameters["imt"] = im_type
                    if im_type is None:
                        raise ValueError(
                            "No intensity measure given for fragility function "
                            + f"{child.get('id')}"
                        )
                    if not (limit_states == self.limit_states):
                        raise ValueError(
                            f"Limit states for fragility function {child.get('id')} "
                            + f"differ from global limit states {self.limit_states}"
                        )

                # Import a continuous function
                elif child.get("format") == "continuous":
                    parameters["format"] = child.get("format")
                    if child.get("shape") == "logncdf":
                        for ichild in list(child):
                            if "imls" in ichild.tag:
                                for key, value in ichild.items():
                                    parameters[key] = value
                                    if key == "imt":
                                        im_type = value
                            elif "params" in ichild.tag:
                                ls_params = {}
                                limit_state = None
                                for key, value in ichild.items():
                                    if key == "ls":
                                        limit_state = value
                                        limit_states.append(value)
                                    else:
                                        ls_params[key] = float(value)
                                variance = ls_params["stddev"] ** 2.0
                                sigma = np.sqrt(
                                    np.log((variance / (ls_params["mean"] ** 2.0)) + 1.0)
                                )
                                mu = (ls_params["mean"] ** 2.0) / np.sqrt(
                                    variance + ls_params["mean"] ** 2.0
                                )
                                ls_params["function"] = lognorm(sigma, scale=mu)

                                parameters[limit_state] = ls_params
                    else:
                        raise ValueError(
                            f"Unknown function form {child.get('shape')} of fragility "
                            + f"function {child.get('id')}"
                        )

                # Final checks to make sure the fragility function is valid
                if im_type is None:
                    raise ValueError(
                        "No intensity measure given for fragility function "
                        + f"{child.get('id')}"
                    )
                if not (limit_states == self.limit_states):
                    raise ValueError(
                        f"Limit states for fragility function {child.get('id')}"
                        + f" differ from global limit states {self.limit_states}"
                    )
                self.fragility_functions[child.get("id")] = parameters

    # @staticmethod
    def load_from_csv_dir(self, csv_fragility_dir: str):
        """
        Load fragility functions from CSV files in a directory.

        Each CSV file corresponds to one fragility function for a taxonomy.
        The CSV must have the first row as IMT and intensity measure values,
        followed by rows for each limit state.

        Args:
            csv_fragility_dir (str): Directory or glob pattern pointing to fragility CSV files.
        """

        counter = 0
        # Matches Martins & Silva
        expected_limit_states_order = ["Slight_damage", "Moderate_damage", "Extensive_damage",
                                       "Complete_damage"]

        self.asset_category = "buildings"
        # TODO: see where these are used
        self.loss_category = "structural"
        self.description = ""

        for ff_filepath in Path(csv_fragility_dir).glob("*.csv"):
            limit_states = []
            parameters = {"format": "discrete"}
            taxonomy = Path(ff_filepath).stem

            with open(ff_filepath, newline="") as f:
                reader = csv.DictReader(f)
                fieldnames = reader.fieldnames
                # line = f.readline().strip()
                # line_list = line.strip().split(",")
                parameters["imt"] = fieldnames[0]
                limit_states = fieldnames[1:]

                # values = np.array([float(x) for x in line_list[1:]], dtype=float)
                # parameters["imv"] = values
                im_values = []
                ls_values = {ls: [] for ls in limit_states}
                for row in reader:
                    im_values.append(float(row[parameters["imt"]]))
                    for ls in limit_states:
                        ls_values[ls].append(float(row[ls]))

                parameters["imv"] = np.array(im_values)
                for ls in limit_states:
                    parameters[ls] = np.array(ls_values[ls])

            # Final checks to make sure the fragility function is valid
            if self.limit_states is None:
                self.limit_states = limit_states
                self.num_limit_states = len(self.limit_states)
                # Ensure limit states order is consistent; throw error if not, to keep
                # `ImpactRatio` table insertion later correct. Counter makes sure that only
                # the first row in the fragility model is checked to reduce time cost.
                if counter == 0:
                    if self.limit_states != expected_limit_states_order:
                        raise ValueError(f"""
                            FragilityModel limit states are {self.limit_states}, but the
                            expected order is {expected_limit_states_order}. This order is
                            required to match the ImpactRatio table."""
                        )
                counter += 1
            else:
                if not (limit_states == self.limit_states):
                    raise ValueError(
                        f"Limit states for fragility function {taxonomy} differ from "
                        + f"global limit states {self.limit_states}"
                    )
            self.fragility_functions[taxonomy] = parameters

        # # Read the intensity measure map into a dictionary
        # if self.intensity_type_map_filepath is None:
        #     self.intensity_measure_map = DEFAULT_INTENSITY_TYPE_MAP
        # else:
        #     self.intensity_measure_map = self.read_mapping_file(self.intensity_type_map_filepath)
        #
        # # Read the taxonomy map if filename provided
        # if self.taxonomy_map_filepath is not None:
        #     self.taxonomy_map = self.read_mapping_file(self.taxonomy_map_filepath)

        im_types_dict = {}
        for index, value in enumerate(self.im_types):
            im_types_dict[value] = index
        # Add for each intensity measure from the fragility functions the respective
        # column number to the dictionary. Hereby, using the intensity-measure map to
        # translate between the name in the fragility functions and the name in
        # ground-motion field.
        for im_ff in self.intensity_type_map:
            column = im_types_dict.get(self.intensity_type_map[im_ff], None)
            if column is not None:
                self.gm_type_column_map[im_ff] = column

    def __repr__(self):
        # Informative string representation
        return (
            f"Fragility Model: {self.description}\nLimit States: {' '.join(self.limit_states)}"
        )

    def __len__(self):
        # Return the number of fragility functions in the model
        return len(self.fragility_functions)

    def __call__(self, taxonomy, intensity_measure_values):
        """
        Computing PoE values for all the different damage states available in the
        fragility functions, considering the ground-motion value.

        Args:
            taxonomy (str):
                Taxonomy string of an asset
                Example:
                >>> taxonomy
                'CR/LDUAL+CDM/HBET:6-/11.0'
            intensity_measure_values (list):
                Complete row of the ground-motion field for one asset represented as a list
                containing the longitude, latitude, and all available intensity-measure
                values.
                Example:
                >>> intensity_measure_values
                [22.89028,36.31806,4.822530E-03,1.255729E-02,8.736364E-03,5.612176E-03]

        Returns:
            poes (list):
                A list with element as probabilities of exceedance.
                Example:
                >>> poes
                [0.73, 0.52, 0.32, 0.18]
            poos (list):
                A list with element as probabilities of occurence.
                Example:
                >>> poos
                [0.27, 0.21, 0.2 , 0.14, 0.18]
            im_value (float):
                Intensity-measure value used to compute the PoEs.
            im_type (str):
                Intensity-measure type used to compute the PoEs.
        """

        # Apply the taxonomy mapping
        tax = self.taxonomy_map.get(taxonomy, taxonomy)
        # Retrieve the fragility function matching the taxonomy
        ff = self.fragility_functions[tax]
        # Retrieve the necessary intensity-measure type and value for the given taxonomy
        im_type = ff["imt"]
        column = self.gm_type_column_map.get(im_type, None)
        if column is None:
            raise ValueError(
                f"Necessary intensity measure type {im_type} not given in ground-motion file."
            )
        im_value = intensity_measure_values[column]

        if ff["format"] == "discrete":
            if im_value <= ff["imv"][0]:
                # The intensity-measure value is smaller than or equal to the minimum
                # intensity-measure value of the fragility function
                poes = [1.0]
                poes.extend([0.0] * self.num_limit_states)
                poos = list(poes)
            elif im_value >= ff["imv"][-1]:
                # The intensity-measure value is larger than or equal to the maximum
                # intensity-measure value of the fragility function
                poes = [1.0]
                for ls in self.limit_states:
                    poes.append(ff[ls][-1])
                poos = list(-1 * np.diff(poes))
                poos.append(poes[-1])
            else:
                # The intensity-measure value is in the range of defined
                # intensity-measure values of the fragility function
                # Determining  iml that is smaller than the given ground-motion value
                iml_min = ff["imv"][ff["imv"] < im_value].max()
                # Finding index of the iml_min
                index_iml_min = np.searchsorted(ff["imv"], iml_min, side="left")
                # Smallest iml that is larger than the given ground-motion value
                iml_max = ff["imv"][ff["imv"] > im_value].min()
                # Finding index of the iml_max
                index_iml_max = np.searchsorted(ff["imv"], iml_max, side="left")
                # Two bounds of the interpolation
                x = [iml_min, iml_max]
                # Prepare return value
                poes = [1.0]
                # Looping over all limit states
                #TODO: later check limit_State has same order as when you enter the impactratio table
                for ls in self.limit_states:
                    y = [ff[ls][index_iml_min], ff[ls][index_iml_max]]
                    # Interpolating PoE values for the given gm-value between x and y
                    # range (using interpolation)
                    poes.append(np.interp(im_value, x, y))

        # Process a continuous fragility function
        else:
            # If the minimum, maximum and no-damage limit intensity measures are defined
            # then retrieve them and clip in input ground motion intensity measure
            min_iml = float(ff.get("minIML", 0.0))
            max_iml = float(ff.get("maxIML", np.inf))
            # no_damage_limit = float(ff.get("noDamageLimit", 0.0))
            if im_value < min_iml:
                im_value = min_iml
            if im_value > max_iml:
                im_value = max_iml
            # Prepare return value
            poes = [1.0]
            # Get the PoEs
            for ls in self.limit_states:
                # Interpolating PoE values for the given gm-value between x and y
                # range (using interpolation)
                poes.append(ff[ls]["function"].cdf(im_value))
                # print('limit state is: ', ls)
                # print('poes are now : ', poes)

        # Calculating PoOs
        # pylint: disable=E1130
        poos = list(-1 * np.diff(poes))
        poos.append(poes[-1])
        # print('poes[1:5], poos, im_value, im_type', poes[1:5], poos, im_value, im_type)
        return poes[1:5], poos, im_value, im_type

    @staticmethod
    def read_mapping_file(filepath: str) -> Dict[str, str]:
        """Reads a mapping table from `filepath` into a dictionary."""
        with open(filepath, mode="r") as input_file:
            reader = csv.reader(input_file)
            next(reader)
            return {rows[0]: rows[1] for rows in reader}
