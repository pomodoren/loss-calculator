import csv
import numpy as np
import xml.etree.ElementTree as ET


class FragilityModel:
    """
    General class to handle a complete fragility model as a set of fragility functions
    for different structural types
    """

    def __init__(self, fragility_functions_filepath, intensity_measure_map_filepath):
        """
        Initializing the fragility model by importing the XML file with fragility functions
        and creating the intensity-measure map that maps intensity types from the
        ground-motion field to intensity types as given in the fragility functions.

        This function currently only supports `discrete` fragility functions.
        Another limitation is that for a building taxonomy only one fragility function
        can be used.

        Args:
            fragility_functions_filepath (str):
                File path to the XML file containing fragility functions in NRML as
                provided by the Global Earthquake Model.
            intensity_measure_map_filepath (str):
                File path to a CSV file mapping the intensity types from the
                ground-motion field to intensity types as given in the fragility functions.
                If `None`, a default mapping will be applied.
        """

        tree = ET.parse(fragility_functions_filepath)
        root = tree.getroot()[0]
        assert "fragilityModel" in root.tag, (
            "%s does not contain a recognized fragility model" % fragility_functions_filepath
        )

        self.asset_category = root.attrib["assetCategory"]
        self.loss_category = root.attrib["lossCategory"]
        self.fragility_functions = {}
        self.gm_type_column_map = {}
        self.limit_states = None
        self.num_limit_states = 0
        for child in root:
            if "description" in child.tag:
                self.description = child.text
            elif "limitStates" in child.tag:
                self.limit_states = child.text.split()
                self.num_limit_states = len(self.limit_states)
            elif "fragilityFunction" in child.tag:
                limit_states = []
                # Intensity-measure values and probabilities of exceedance
                imv_poe = {}
                # Intensity-measure type
                im_type = None
                for ichild in list(child):
                    key, value = ichild.items()[0]
                    if key == "imt":
                        im_type = value
                        im_value = np.array(list(map(float, ichild.text.split())))
                        imv_poe["imv"] = im_value
                    if key == "ls":
                        ls = value
                        values = np.array(list(map(float, ichild.text.split())))
                        imv_poe[ls] = values
                        limit_states.append(value)
                imv_poe["format"] = child.get("format")
                imv_poe["imt"] = im_type
                if im_type is None:
                    raise ValueError(
                        "No intensity measure given for fragility function %s"
                        % (child.get("id"))
                    )
                if not (limit_states == self.limit_states):
                    raise ValueError(
                        "Limit states for fragility function"
                        + "%s differ from global limit states %s"
                        % (child.get("id"), self.limit_states)
                    )
                self.fragility_functions[child.get("id")] = imv_poe

        # Read the intensity measure map into a dictionary
        if intensity_measure_map_filepath is not None:
            with open(intensity_measure_map_filepath, mode="r") as input_file:
                reader = csv.reader(input_file)
                next(reader)
                self.intensity_measure_map = {rows[0]: rows[1] for rows in reader}
        else:
            self.intensity_measure_map = {
                "gmv_SA(0.3)": "SA(0.3)",
                "gmv_SA(0.6)": "SA(0.6)",
                "gmv_SA(1.0)": "SA(1)",
                "gmv_PGA": "PGA",
            }

    def __repr__(self):
        # Informative string representation
        return "Fragility Model: %s\nLimit States: %s" % (
            self.description,
            " ".join(self.limit_states),
        )

    def __len__(self):
        # Return the number of fragility functions in the model
        return len(self.fragility_functions)

    def get_imt(self, taxonomy):
        return self.fragility_functions[taxonomy]

    def create_gmf_column_map(self, gmf_filepath):
        """
        Creates a mapping dictionary between the intensity measure types and their respective
        column number in the ground-motion field file.

        Mapping dictionary example:
        {'PGA': 2, 'SA(0.3)': 3, 'SA(0.6)': 4, 'SA(1)': 5}

        Args:
            gmf_filepath (str):
                File path to the ground-motion field
                (Header line contains the intensity-measure names)

                File example extract:

                lon,lat,gmv_PGA,gmv_SA(0.3),gmv_SA(0.6),gmv_SA(1.0)
                22.89028,36.31806,4.822530E-03,1.255729E-02,8.736364E-03,5.612176E-03
                22.89028,36.32083,4.830462E-03,1.257595E-02,8.748890E-03,5.619673E-03
                ...
        """

        # Extracting the ground-motion types available in the ground-motion field.
        with open(gmf_filepath) as gmf:
            im_types = gmf.readline().strip().split(",")[2:]
        # Add for each intensity measure from the ground-motion field the respective
        # column number to the dictionary. Hereby, using the intensity-measure map to
        # translate between the name in the ground-motion field and the name in
        # the fragility functions.
        for i in range(len(im_types)):
            self.gm_type_column_map[self.intensity_measure_map[im_types[i]]] = i + 2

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
                Full row of the ground-motion field for one asset represented as a list
                containing the lognitude, latitude, and all avaialble intensity measure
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

        # Retrieve the fragility function matching the taxonomy
        ff = self.fragility_functions[taxonomy]
        if ff["format"] == "discrete":
            # Process a discrete fragility function
            im_type = ff["imt"]
            column = self.gm_type_column_map.get(im_type, None)
            if column is None:
                raise ValueError(
                    "Necessary intensity measure type %s not given in ground-motion file."
                    % (im_type)
                )
            im_value = intensity_measure_values[column]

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
                for ls in self.limit_states:
                    y = [ff[ls][index_iml_min], ff[ls][index_iml_max]]
                    # Interpolating PoE values for the given gm-value between x and y
                    # range (using interpolation)
                    poes.append(np.interp(im_value, x, y))
                # Calculating PoOs
                # pylint: disable=E1130
                poos = list(-1 * np.diff(poes))
                poos.append(poes[-1])
            return poes[1:5], poos, im_value, im_type
