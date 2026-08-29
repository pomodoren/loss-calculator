# losscalculator

The `losscalculator` is able to compute fatalities (number of people), structural loss (monetary values) and damage (the probabilities of occurrence of damage states) for earthquakes.
These computations are done for scenario
earthquakes, given a ground-motion field, a database exposure model representing the assets in the
region of interest and vulnerability/fragility functions.  
Fragility functions model the probability of exceeding different damage states given an intensity measure level and are used in damage calculations.  
Vulnerability functions model the ratio of loss given an intensity measure value.  
For installation, concepts, runnable examples, and the detailed reference, read the
[documentation](docs/index.md). Build the MkDocs site with `make docs` or preview it with
`make docs-serve`.

## Prerequisites

* `GDAL` header files (can be installed with `apt-get install libgdal-dev`).
* Python package dependencies are listed in the [setup.py](setup.py) file.

# How to install on Linux systems

Please clone the repository:   
`git clone git@git.gfz-potsdam.de:dynamicexposure/globaldynamicexposure/loss-calculator.git`  
Enter the project directory locally:
`cd loss-calculator`  
Install the loss calculator:  
`pip install .` or `pip3 install .`  

## Usage
The `losscalculator` is able to compute fatalities, structural loss and damage for earthquakes 
with the commands `humanloss`, `buildingloss` and `damage` respectively.  
To run the program, please call:  
For practical examples and detailed usage, see the
[Exposure Playground](exposure-playground/README.md).
To check the version, please execute: `losscalculator --version`

### Required Parameters
* Either of the commands:
    
    `humanloss` for fatality computation.  
    `buildingloss` for computing structural loss.  
    `damage` for damage computation.


* `-e`, `--exposure` `<FILE>`

    Defines the path to the exposure database file.
    

* `-o`, `--output-filepath` `<FILE>`

    Defines the path to the file that includes the loss/damage assessment results.
    

* `-g`, `--ground-motion-field` `<FILE>`

    Defines the filepath of the ground-motion field file. This file can be either in "CSV" or "HDF format.    
    -"CSV" format with headers `lon,lat,intensity type 1, intensity type 2, intensity type 3, ...`  
    -"HDF" format provided by the USGS ShakeMap. When using this format, the `-u` flag must also be specified.  

* `-r`, `--resistance-source` `<FILE|DIR>`  

    Filepath to a either a fragility or vulnerability source as either an XML file or a folder containing CSV file functions.


The vulnerability/fragility sources with which this program is compatible are:
Martins and Silva (2020) CSV vulnerability functions:
https://github.com/lmartins88/global_fragility_vulnerability
`ESRM20` offers various vulnerability/fragility models in XML format, therefore one is able to choose the model that best matches their scenario:
https://gitlab.seismo.ethz.ch/efehr/esrm20/-/tree/b2368bee1f992a0db9f4db69b42143c19f5486c7/Vulnerability
Iacoletti (2023) offers both CSV fragility and vulnerability functions for cumulative scenarios. `losscalculator` however, currently only uses the loss ratios for undamaged buildings and is not able to compute cumulative loss/damage. When using this source, it is best to also use the flag `-a`:
https://github.com/SalvIac/sequence_frag_vuln/tree/main/database
Please note that the `Martins & Silva` (2020) and `Iacoletti` (2023) offer a set of functions with identical names. In these repositories, each function's name refers to a simplified taxonomy string (building type) whose behavior the function is expressing.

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


* `-t`, `--taxonomy-map=filepath`

    Path of the file containing the mapping from complex taxonomy strings to the simpler taxonomy string as provided by the fragility/vulnerability functions. This mapping is needed to connect each taxonomy string to its relevant vulnerability/fragility function.
    When using the `ESRM20` vulnerability/fragility source, a mapping file is already provided in the same repository.
    If not provided, taxonomy strings will be used as they appear in the exposure model file.
                File example extract:

                taxonomy,conversion
                CR+PC/LFM+CDN/H:1,CR_LFM-CDN_H1_0
                CR/LFM+CDN/H:1,CR_LFM-CDN_H1_0
                ...

* `-S`, `--assessment-source=string`  

    Defines the source of the damage assessment (e.g. `loss-calculator` or `crowd-sourcing_13-08-2020_2389745`). Please note that the `assessment_source` needs to be unique for every single execution of the damage assessment, even if the source remains the same. The preferred format is Source_Date_Time_FurtherNote such as `crowdsourcing_22052022_0835_EMS98`.

### Optional Parameters

* `-i`, `--interpolation-method={linear, nearest, cubic}`

    Defines the method for interpolating ground-motion values. Default is `linear`.

* `-m`, `--intensity-type-map` `<FILE>` 

    Defines the path to the file that maps the intensity-measure names in the ground-motion field file to the intensity-measure names used in the fragility functions. If not provided, a default set will be used 
The default set is defined as follows:  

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


* `-u`, `--usgs-shakemap`  

    Set this flag to indicate using a USGS HDF ShakeMap. 


* `-a`, `--avg-sa`  

    Currently only used with option `-u`. If enabled, SA(1.5) & SA(2.0) are computed by geometric mean over 10 logarithmically spaced subperiods ranging from 0.2*T to 1.5*T,
each of which is computed by linear interpolation in log-log space from the provided SA values at various periods (0.3,0.6,1.0 & 3.0) by the S=USGS ShakeMap. 
The SA value for other periods (0.05, 0.2, 0.4, 0.8) is computed using the method as if the option `--avg-sa` is not used, by simply either a linear interpolation or
extrapolation from the provided SA values from ShakeMap. The reason only SA(1.5) & SA(2.0) are computed using averaging method with this option is that this averaging
method requires computing SA values at 10 intermediate subperiods (Iacoletti's method), which are derived via interpolation from ShakeMap inputs. If the full range
(0.2×T to 1.5×T) is not covered by the available ShakeMap periods, it would require multiple extrapolations, which are generally less reliable. Therefore, the averaging is
only applied to SA(1.5) and SA(2.0), where interpolation across the full subperiod range is possible.


* `-s`, `--spatialite-extension` <FILE>

    Defines the file path of the Spatialite extension. Default is `mod_spatialite`. 


* `-d`, `--debug`
    Increases output verbosity from info messages to debug messages. Useful for troubleshooting.


* `-h`, `--help`

    Provides information on the inputs and terminates the program.


* `--version`
    Outputs the version of the tool and exits.


## Releases

| Version   | Description                                                                          |
|-----------|--------------------------------------------------------------------------------------|
| 1.0.0     | First published version of the the loss-calculator.                                  |
| --------- | -----------------------------------------------------------------------------------  |
| 1.0.1     | Added the ability to store the ground-motion information in the exposure database.   |
|-----------| ------------------------------------------------------------------------------------ |

## How to install
First, the package registry needs to be added to the pip index urls, so the package (and its dependencies) can be found.
Afterwards, `loss-calculator` can be installed with pip.

```
pip config set global.extra-index-url https://git.gfz-potsdam.de/api/v4/projects/2940/packages/pypi/simple
pip install losscalculator
```

## Process of  human loss calculation:   

- Loss_calculator first reads the ground-motion file regarding its format.  
- If the GMF is a CSV file, it uses `load_openquake_gmf` and if it is an HDF the function `load_usgs_shakemap` from the `groud_motion.py` is called.  

- Checking whether the command is correct. It should be either of the `humanloss` or `buildingloss`.  
- Loads the `VulnerabilityModel`.  
    -  The`VulnerabilityModel` initializes the `gm_type_column_map`, `vulnerability_functions` and `taxonomy_map`.  
        - The `VulnerabilityModel` uses either of `load_from_csv_dir` or `load_from_xml` to read in the functions based on the `vulnerability_source`.   
            - CSV format: Takes only the files within the directory that end with `.csv`. Then for each file, cuts off the last 4 characters and keeps the rest as the `vulnerability_function_name`.
            Reads the function into a reader dictionary `csv_vulnerability_reader`. Takes the header of the first column as `raw_imt` and reformats it
            (to match e.g. PGA, SA(0.6),... ). Looks for either of `Mean|Und` (stands for the loss ratio when buildings
            are assumed previously undamaged; used in Iacoletti's cumulative vulnerabilities (2023)) or the `Loss_ratio` (used in the Martins & Silva (2020) CSV functions).
            and throws an error if none is found. It then reads each line of the `csv_vulnerability_reader` and stores the ground-shaking intensity and 
            its corresponding loss ratio in two lists (`im_values` & `loss_ratios`). 
            Finally, the instance `vulnerability_functions` of the `VulnerabilityModel` is populated with `imt`, `imv` & `meanLR`.  

            - XML format: Accepts a single XML file formatted according to the ESRM20 vulnerability model specification. IIt iterates through each <vulnerabilityFunction> element in the file.
            For each such function, it extracts:   
            The building type (a simplified taxonomy string, e.g. `CR_LFM-CDL-0_H2`) (named `vf_id`) whose behavior the function describes, from the tag `<id>`,
            The intensity measure type (named `imt`, e.g., SA(0.6)), found in the imType attribute of the <imls> element,            
            The intensity measure values (named `imv`), listed as space-separated values inside the `<imls>` element and 
            the corresponding mean loss ratios, extracted from the `<meanLRs>` element.
            All numeric values are parsed into NumPy arrays. The parsed data is stored in the internal dictionary `vulnerability_functions`, using the function ID as the key.  
            Each entry in `vulnerability_functions` instance contains the following fields:  
            imt: the intensity measure type (string),  
            imv: the intensity measure values (NumPy array),  
            meanLR: the mean loss ratios (NumPy array).  

        - The file that maps the GEM-style taxonomy strings to their corresponding fragility or vulnerability function names. 
        The `taxonomy_map` is created using the function `read_mapping_file`. This is the second instance.  

        - Builds GM column index map from vulnerability model's expected intensity measure
        types (e.g., 'PGA', 'SA(0.1)', etc.) to the corresponding column index in the ground
        motion dataset. This is later used to extract the correct intensity value for each
        asset from the list of available intensity types. This is the third instance.
        e.g. {'SA(0.05)': 1, 'SA(0.2)': 2, 'SA(0.3)': 3, ... 'SA(3.0)': 10, 'PGA': 0}

- The `loss_calculator` connects to the exposure database.  

- The loss_calculator inserts the assessment source given as the option `-s` `--assessment-source`
  using the function `insert_assessment_source` after made sure it is not already in the database.  

- The loss_calculator then inserts the hazard source info into the database using the function 
  `insert_hazard_source` with default values of `("name", "earthquake")` and this returns the 
  `hazard_source_id`.  

- Then for each of the ground motion types presented by `gm_field.im_types`:
  Assigns an ID, making sure the ground motion type does not already exist in the database. Then
  Inserts the intensity type (e.g. PGA) into the `IntensityType` table along with its ID using the function `insert_intensity_type`.  

-  The same information (`[intensity_type_id, intensity_type]`) is stored in the `intensity_type_map[intensity_type_index]`.  
   e.g. {0: [1, 'gmv_PGA'], 1: [2, 'gmv_SA(0.05)'], 2: [3, 'gmv_SA(0.2)']..}  

-  The loss_calculator then extracts the entities (building or tile) which fall inside the ground-motion field hull
    using the `GMField.get_entity_in_gmf_hull`.  

-  Then it interpolates the ground-motion values of all types for all the assets (assets are grouped into an entity,
   with each group sharing a similar taxonomy string) of the exposure model using `get_full_gm_field`.

   the interpolation function is `scipy.interpolate.griddata`.  The 
   interpolation method can be introduced with the option `-i`, `--interpolation-method` otherwise linear interpolation will be done by default.
   The `linear` method in `griddata` is a triangulation-based interpolation. `SciPy` uses `Delaunay triangulation` of the input points (in 2D space), forming triangles from the input locations.
   For each output location (each entity point), it finds the triangle (from Delaunay) that contains that point and interpolates linearly using the values at the 3 vertices of that triangle.

- For each entity:  and its interpolated values 
  first the `HazardFieldNode` table is filled with longitude, latitude and the `hazard_source_id`
  (using the function `insert_hazard_field_node`).    
- And for each `hazard_field_node`, the table `hazard_field_intensity` table in the database is filled
  with the ground-motion values of all types. Each ground-motion type is assigned and ID.    

- Then, a query is executed, the output of which will look like:   

    `entity_id,	asset_count,	id,	taxonomy_string,	night,	type1,	type2,	...`  
    `9,	60,	4268,	#/CR/LDUAL+CDH+LFC:13.0/HBET:1-3//COM////////,	0.0002467252,	0.0431727127033924	0.0925500439127274 ...`

- Going through each line of the query:   

  -The `taxonomy_string` which the `expanded_taxonomy` is converted into a GEM-style taxonomy string 
  (where the slashes without information can be collapsed).
  -The `loss_ratio`, `im_value` and the `im_type` are accessed by calling the initialized `VulnerabilityModel` as a function.
   Having the intensity measure values of all types and the taxonomy string, the `vulnerability_model`
   returns the intensity measure value (`im_value`) of the specific type `im_type` that the vulnerability function of the
   taxonomy string is based on. It then interpolates the `loss_ratio` from the `meanLR`s.
  -Having al this information, fatality is computed by `loss_ratio`*`night` (nighttime population).


## Copyright and copyleft

Copyright (C) 2020-2025

* Helmholtz-Zentrum Potsdam Deutsches GeoForschungsZentrum GFZ

This program is free software: you can redistribute it and/or modify it
under the terms of the GNU Affero General Public License as published by
the Free Software Foundation, either version 3 of the License, or (at
your option) any later version.
  
This program is distributed in the hope that it will be useful, but
WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
General Public License for more details.

You should have received a copy of the GNU Affero General Public License
along with this program. If not, see http://www.gnu.org/licenses/.

Also add information on how to contact you by electronic and paper mail.

If your software can interact with users remotely through a computer
network, you should also make sure that it provides a way for users to
get its source. For example, if your program is a web application, its
interface could display a "Source" link that leads users to an archive
of the code. There are many ways you could offer source, and different
solutions will be better for different programs; see section 13 for the
specific requirements.

See the [LICENSE](./LICENSE) for the full license text.
