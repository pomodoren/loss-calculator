# losscalculator

This program computes the probabilities of occurrence of damage states for scenario
earthquakes, given a ground-motion field, an exposure model representing the assets in the
region of interest and fragility functions that model the probability of exceeding different damage states given an intensity measure level.
For more information and input examples, please read the [manual](docs/manual.md).

## Prerequisites

* `python3`
* `pandas`
* `numpy`
* `scipy`
* `pyproj`
* `pygeotile`
* `shapely`
* `geopandas`
* `GDAL` header files. (can be installed with `apt-get install libgdal-dev`)

# How to install on Linux systems

Please clone the repository:   
`git clone git@git.gfz-potsdam.de:dynamicexposure/globaldynamicexposure/loss-calculator.git`  
Enter the local repository:
`cd loss-calculator`  
Install the loss calculator:  
`pip install .` or `pip3 install .`  

## Usage

To run the program please call:

`losscalculator damage [OPTIONS] -e filepath -f pathname -g filepath -t filepath -w`

or

`python3 main.py damage [OPTIONS] -e filepath -f pathname -g filepath -t filepath -w`

The execution command above is an example and could be changed to fit other available inputs and needs.  
Please note that as of now this program only computes damage. Thus it can only be used with the command `damage` as shown above.  

To check the version please execute: `losscalculator version`

### Required Parameters

`-c`, `--csv-directory=pathname`

Defines the file search pattern for fragility functions as CSV files (e.g. `pathname/*.csv`).

`-e`, `--exposure=filepath`

Defines the file path to the exposure model (only CSV or Spatialite database are allowed).  

`-f`, `--fragility-file=filepath`

Defines the filepath to the XML fragility-function file.   

`-g`, `--ground-motion-field=filepath`

Defines the file path of the ground-motion field file.  

`-t`, `--taxonomy-map=filepath`

File path of the file containing the mapping from complex taxonomy strings to the simpler taxonomy string as provided by the fragility functions. If not provided, taxonomy strings will be used as is requiring matching fragility functions.

### Optional Parameters

`-a`, `--aggregation`

Defines the type of the result aggregation. Options: [`no`, `building`, `tile`]. Default is `building`.
`no` provides detailed results, best used for debugging, and does not work with the output in Geopackage format. Options `building`/`tile` result in aggregation of the results per `building`/`tile`.

`-E`, `--exposure-format`

Defines format of the exposure model file. Options: [`spatialite`, `csv`]. Default is `csv`. 

`-h`, `--help`

Provides information on the inputs and terminates the program.

`-i`, `--interpolation-method={linear, nearest, cubic}`

Defines the method for interpolating ground-motion values. Default is `linear`.

`-m`, `--intensity-measure-map=filepath` 

Defines the path to the file that maps the intensity-measure names in the ground-motion field file to the intensity-measure names used in the fragility functions. If not provided, a default set will be used 
The default set is defined as follows:  
`DEFAULT_INTENSITY_MEASURE_MAP = {  
    "SA(0.3)": "gmv_SA(0.3)",  
    "SA(0.6)": "gmv_SA(0.6)",  
    "SA(1.0)": "gmv_SA(1.0)",  
    "SA(1)": "gmv_SA(1.0)",  
    "PGA": "gmv_PGA",  
    "MMI": "gmv_MMI",  
}`

`-o`, `--output-format`

Defines format of the result output, either Geopackage or CSV. Options: [`gpkg`, `csv`]. Default is `gpkg`.
Output to Geopackage only works WITHOUT option `-a`.

`-r`, `--results=filepath`

Defines the result file path. Default is `damage_result.gpkg`. 

`-s`, `--spatialite-extension=filepath`

Defines the file path of the Spatialite extension. Default is `mod_spatialite`. 

`-w`, `--overwrite`

If set, an existing result file will be overwritten, otherwise the program will terminate.

## Copyright and copyleft

Copyright (C) 2020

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

