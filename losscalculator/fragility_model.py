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

import csv
import re
import xml.etree.ElementTree as ETree
from pathlib import Path
import logging

import numpy as np
import pandas as pd
from scipy.stats import lognorm

DEFAULT_INTENSITY_TYPE_MAP = {
    "SA(0.05)": "SA(0.05)",
    "SA(0.2)": "SA(0.2)",
    "SA(0.3)": "SA(0.3)",
    "SA(0.4)": "SA(0.4)",
    "SA(0.6)": "SA(0.6)",
    "SA(0.8)": "SA(0.8)",
    "SA(1.0)": "SA(1.0)",
    "SA(1)": "SA(1.0)",
    "SA(1.5)": "SA(1.5)",
    "SA(2.0)": "SA(2.0)",
    "SA(3.0)": "SA(3.0)",
    "PGA": "PGA",
    "MMI": "MMI",
}
logger = logging.getLogger()


class FragilityModel:
    """
    General class to handle a complete fragility model as a set of fragility functions
    for different structural types.
    """

    def __init__(
        self,
        fragility_functions: dict,
        gm_type_column_map: dict,
        intensity_type_map: dict,
        taxonomy_map: dict,
        asset_category: str = None,
        loss_category: str = None,
        description: str = None,
        limit_states: list[str] = None,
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
            fragility_functions (dict):
                A mutil-level dictionary that includes all the fragility functions with all
                their information.

            gm_type_column_map (dict):
                intensity-measure types used in the ground-motion field.

            intensity_type_map (str):
                A dictionary mapping the intensity types from the ground-motion field to
                intensity types as given in the fragility functions.
                If `None`, a default mapping will be applied.

                example extract:

                {"SA(0.05)": "gmv_SA(0.05)",
                "SA(0.3)": "gmv_SA(0.3)",
                "SA(0.4)": "gmv_SA(0.4)",
                "SA(0.6)": "gmv_SA(0.6)",
                "PGA": "gmv_PGA",
                "MMI": "gmv_MMI"}

            taxonomy_map (dict):
                A dictionary mapping taxonomy strings to their relevant fragility function
                names.

            asset_category (str):
                A piece of information included mainly in the available XML-format fragility
                models; It points to the type of the assets that are targeted by the model;
                e.g. "buildings"

            loss_category (str):
                A piece of information included mainly in the available XML-format fragility
                models; It points to the type of the loss assessment that is targeted by the
                model; e.g. "structural"

            description (str):
                A piece of information included mainly in the available XML-format fragility
                models; It gives information about the fragility model.

            limit_states (list[str]):
                A piece of information included mainly in the available XML-format fragility
                models; it points out to the limit states the fragility model is designed with;
                e.g. ['slight', 'moderate', 'extensive', 'complete']
        """
        self.fragility_functions = fragility_functions
        self.gm_type_column_map = gm_type_column_map
        self.taxonomy_map = taxonomy_map
        self.limit_states: list[str] = limit_states or []
        self.num_limit_states = len(self.limit_states)
        self.asset_category = asset_category
        self.loss_category = loss_category
        self.description = description
        self.intensity_type_map = intensity_type_map or DEFAULT_INTENSITY_TYPE_MAP

    # -------------------- Loaders -------------------- #
    @classmethod
    def load_from_xml(
        cls,
        xml_filepath: str,
        im_types: list[str],
        intensity_type_map_filepath: str | None = None,
        taxonomy_map_filepath: str | None = None,
    ):
        """
        Load a fragility model from an XML file (continuous functions).
        Returns a FragilityModel instance.
        """
        tree = ETree.parse(xml_filepath)
        root = tree.getroot().find("*")  # finds first child (fragilityModel)
        assert (
            "fragilityModel" in root.tag
        ), f"{xml_filepath} does not contain a recognized fragility model"

        # Checking the limit states order. This is important as later it is inserted into the
        # `ImpactRatio` table with the same order.
        limit_states_elem = root.find("{http://openquake.org/xmlns/nrml/0.5}limitStates")
        if limit_states_elem is not None:
            limit_states_global = limit_states_elem.text.split()
        else:
            limit_states_global = []

        asset_category = root.attrib.get("assetCategory")
        loss_category = root.attrib.get("lossCategory")
        description = ""
        counter = 0
        expected_limit_states_order = ["slight", "moderate", "extensive", "complete"]
        fragility_functions = {}

        for child in root:
            tag = child.tag.split("}", 1)[-1]  # strip namespace
            if tag == "description":
                description = child.text
            elif tag == "limitStates":
                limit_states_global = child.text.split()  # limitstates in the fragilitymodel
                if limit_states_global != expected_limit_states_order:
                    raise ValueError(
                        f"""FragilityModel limit states are {limit_states_global}, but the
                        expected order is {expected_limit_states_order}"""
                    )
                counter += 1
            elif "fragilityFunction" in child.tag:
                limit_states_ff = []
                # Intensity-measure type
                im_type = None
                parameters = {}
                # Import a continuous function
                if child.get("format") == "continuous":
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
                                        limit_states_ff.append(value)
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
                                # print("2 : limit_states_ff : ", limit_states_ff)
                    else:
                        raise ValueError(
                            f"""Unknown function form {child.get('shape')} of fragility
                            function {child.get('id')}"""
                        )
                fragility_functions[child.get("id")] = parameters
        intensity_type_map = cls.load_intensity_map(intensity_type_map_filepath)
        taxonomy_map = cls.load_taxonomy_map(taxonomy_map_filepath)
        gm_type_column_map = cls.map_im_to_columns(im_types, intensity_type_map)

        return cls(
            fragility_functions=fragility_functions,
            gm_type_column_map=gm_type_column_map,
            taxonomy_map=taxonomy_map,
            intensity_type_map=intensity_type_map,
            asset_category=asset_category,
            loss_category=loss_category,
            description=description,
            limit_states=limit_states_global,
        )

    @classmethod
    def load_from_csv_dir(
        cls,
        csv_dir: str,
        im_types: list[str],
        intensity_type_map_filepath: str | None = None,
        taxonomy_map_filepath: str | None = None,
    ):
        # asset_category = "buildings"
        # loss_category = "structural"
        # description = ""
        fragility_functions = {}
        # the limit states order in the fragility model
        limit_states_global = None
        expected_limit_states_order = [
            "Slight_damage",
            "Moderate_damage",
            "Extensive_damage",
            "Complete_damage",
        ]

        for ff_filepath in Path(csv_dir).glob("*.csv"):
            limit_states = []
            parameters = {"format": "discrete"}
            taxonomy = Path(ff_filepath).stem
            with open(ff_filepath, newline="") as f:
                reader = csv.DictReader(f)
                fieldnames = reader.fieldnames
                if not fieldnames or len(fieldnames) < 2:
                    raise ValueError(
                        f"CSV file {ff_filepath} must have at least IMT + 1 limit state column."
                    )

                imt_raw = fieldnames[0]
                imt = cls.reformat_imt_from_csv(imt_raw)
                limit_states = fieldnames[1:]

                im_values = []
                ls_values_dict = {ls: [] for ls in limit_states}

                for row in reader:
                    im_values.append(float(row[imt_raw]))
                    for ls in limit_states:
                        ls_values_dict[ls].append(float(row[ls]))

                parameters = {"format": "discrete", "imt": imt, "imv": np.array(im_values)}
                for ls in limit_states:
                    parameters[ls] = np.array(ls_values_dict[ls])

                fragility_functions[taxonomy] = parameters

                if any(hdr.startswith("DS") for hdr in limit_states):
                    # For Iacolleti's fragiltiy functions
                    # Map DSx|Und headers to canonical names if needed
                    ds_mapping = {
                        "DS1|Und": "Slight_damage",
                        "DS2|Und": "Moderate_damage",
                        "DS3|Und": "Extensive_damage",
                        "DS4|Und": "Complete_damage",
                    }

                    mapped_limit_states = [
                        ds_mapping[ls] for ls in limit_states if ls in ds_mapping
                    ]

                    # Determine global limit states
                    if limit_states_global is None:
                        limit_states_global = mapped_limit_states
                    else:
                        if mapped_limit_states != limit_states_global:
                            raise ValueError(
                                f"""Limit states in {taxonomy} differ from global limit states
                                {limit_states_global}."""
                            )
                    # Update the parameters dict to use mapped names
                    for old_ls, new_ls in zip(limit_states, mapped_limit_states):
                        if old_ls != new_ls:
                            parameters[new_ls] = parameters.pop(old_ls)

                else:
                    # For Martins & Silva fragility functions
                    # Determine global limit states
                    if limit_states_global is None:
                        limit_states_global = limit_states
                        if limit_states_global != expected_limit_states_order:
                            raise ValueError(
                                f"""Global limit states {limit_states_global} do not match
                                expected order {expected_limit_states_order}"""
                            )
                    else:
                        if limit_states != limit_states_global:
                            raise ValueError(
                                f"Limit states in {taxonomy} differ from global limit states."
                            )

        # Load intensity type map and taxonomy map
        intensity_type_map = cls.load_intensity_map(intensity_type_map_filepath)
        taxonomy_map = cls.load_taxonomy_map(taxonomy_map_filepath)

        # Map intensity measure types to column indices
        gm_type_column_map = cls.map_im_to_columns(im_types, intensity_type_map)

        return cls(
            fragility_functions=fragility_functions,
            gm_type_column_map=gm_type_column_map,
            taxonomy_map=taxonomy_map,
            intensity_type_map=intensity_type_map,
            limit_states=limit_states_global,
        )

    @staticmethod
    def reformat_imt_from_csv(raw_imt_string: str) -> str:
        imt = raw_imt_string.strip()
        imt = imt.replace("gmv_", "")
        imt = imt.replace("[g]", "").strip()
        imt = imt.replace("Avg", "")
        imt = re.sub(r"s\)", ")", imt)
        # Remove trailing unit in parentheses, e.g. " (G)" or " (g)"
        imt = re.sub(r"\s*\([A-Z]+\)$", "", imt, flags=re.IGNORECASE)
        return imt.strip().upper()

    # -------------------- Mapping helpers -------------------- #
    @staticmethod
    def load_intensity_map(filepath: str | None) -> dict:
        if filepath is None:
            return DEFAULT_INTENSITY_TYPE_MAP
        with open(filepath, "r") as f:
            reader = csv.reader(f)
            next(reader)
            return {rows[0]: rows[1] for rows in reader}

    @staticmethod
    def load_taxonomy_map(filepath: str | None) -> dict:
        if filepath is None:
            return {}
        with open(filepath, "r") as f:
            reader = csv.reader(f)
            next(reader)
            return {rows[0]: rows[1] for rows in reader}

    @staticmethod
    def map_im_to_columns(im_types: list[str], intensity_map: dict) -> dict:
        im_types_dict = {v: i for i, v in enumerate(im_types)}
        return {
            im_ff: im_types_dict[mapped_name]
            for im_ff, mapped_name in intensity_map.items()
            if mapped_name in im_types_dict
        }

    # -------------------- Core methods -------------------- #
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
        # print('taxonomy', taxonomy)
        # Retrieve the fragility function matching the taxonomy
        ff = self.fragility_functions[tax]
        # Retrieve the necessary intensity-measure type and value for the given taxonomy
        im_type = ff["imt"]
        # print('im_type', im_type)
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
                poes.extend([0.0] * len(self.num_limit_states))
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

        # Calculating PoOs
        # pylint: disable=E1130
        poos = list(-1 * np.diff(poes))
        poos.append(poes[-1])
        # Ensure length 5
        expected_len = 5
        if len(poos) < expected_len:
            poos += [0.0] * (expected_len - len(poos))
        elif len(poos) > expected_len:
            poos = poos[:expected_len]
        # Convert to NumPy array so that arithmetic works
        poos = np.array(poos, dtype=float)

        return np.array(poes[1:5], dtype=float), poos, im_value, im_type

    def compute_loss_ratio_from_consequence(
        self,
        standard_taxonomy: str,
        damage_probs_exceed: list,
        consequence_model_df: pd.DataFrame,
    ):
        """
        Compute expected loss from a consequence model given PoE probabilities.

        Args:
            standard_taxonomy (str): taxonomy string of the asset
            damage_probs_exceed (list): probability of occurrence for each damage state
            consequence_model_df (pd.DataFrame): the loaded consequence model CSV

        Returns:
            float: expected loss ratio
        """
        row = consequence_model_df[consequence_model_df["Taxonomy"] == standard_taxonomy].iloc[
            0
        ]
        loss_ratio = sum(
            damage_probs_exceed[i] * row[f"DS{i}"] for i in range(len(damage_probs_exceed))
        )
        return loss_ratio
