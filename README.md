# losscalculator

This program computes the probabilities of occurrence of damage states for scenario
earthquakes, given a ground-motion field, a database exposure model representing the assets in the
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

`losscalculator damage [OPTIONS] -e filepath -f pathname (or -c pathname/searchpattern) -g filepath -t filepath -S string`

or

`python3 main.py damage [OPTIONS] -e filepath -f pathname (or -c pathname/searchpattern) -g filepath -t filepath -S string`

The execution command above is an example and could be changed to fit other available inputs and needs.  
Please note that as of now this program only computes damages, therefore it can only be used with the command `damage` as shown above.  

To check the version please execute: `losscalculator version`

### Required Parameters

`-c`, `--csv-directory=pathname/search-pattern`

Defines the file search pattern for CSV format fragility function files (e.g. `pathname/*.csv`). Please note that the fragility functions should be given in either XML (through `-f` option) or CSV (through `-c` option) format.

`-e`, `--exposure=filepath`

Defines the path to the exposure database file. Please use the [preprocessor.py](utils/preprocessor.py) to import CSV exposure models into the database with correct structure.  

`-f`, `--fragility-file=filepath`

Defines the filepath to the XML fragility-function file. Please note that the fragility functions should be given either in XML (through `-f` option) or CSV (through `-c` option) format. 

`-g`, `--ground-motion-field=filepath`

Defines the filepath of the ground-motion field file.  

`-S`, `--assessment-source=string`

Defines the source of the damage assessment (e.g. `loss-calculator` or `crowd-sourcing_13-08-2020_2389745`). Please note that the `assessment_source` needs to be unique for every single execution of the damage assessment, even if the source remains the same. The preferred format is Source_Date_Time_FurtherNote such as `crowdsourcing_22052022_0835_EMS98`.

`-t`, `--taxonomy-map=filepath`

Filepath of the file containing the mapping from complex taxonomy strings to the simpler taxonomy string as provided by the fragility functions. If not provided, taxonomy strings will be used as they appear in the exposure model file.

`-a`, `--avg-sa`

Currently only used with option `-u`. If enabled, SA(1.5) & SA(2.0) are computed by geometric mean over 10 logarithmically spaced subperiods ranging from 0.2*T to 1.5*T,
each of which is computed by linear interpolation in log-log space from the provided SA values at various periods (0.3,0.6,1.0 & 3.0) by the S=USGS ShakeMap.
The SA value for other periods (0.05, 0.2, 0.4, 0.8) is computed using the method as if the option --avg-sa is not used, by simply either a linear interpolation or
extrapolation from the provided SA values from ShakeMap. The reason only SA(1.5) & SA(2.0) are computed using averaging method with this option is that this averaging
method requires computing SA values at 10 intermediate subperiods (Iacoletti's method), which are derived via interpolation from ShakeMap inputs. If the full range
(0.2×T to 1.5×T) is not covered by the available ShakeMap periods, it would require multiple extrapolations, which are generally less reliable. Therefore, the averaging is
only applied to SA(1.5) and SA(2.0), where interpolation across the full subperiod range is possible.

### Optional Parameters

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

`-s`, `--spatialite-extension=filepath`

Defines the file path of the Spatialite extension. Default is `mod_spatialite`. 


## Releases

| Version | Description                                         |
|---------|-----------------------------------------------------|
| 1.0.0   | First published version of the the loss-calculator. |

## How to install
First, the package registry needs to be added to the pip index urls, so the package (and its dependencies) can be found.
Afterwards, `loss-calculator` can be installed with pip.

```
pip config set global.extra-index-url https://git.gfz-potsdam.de/api/v4/projects/2940/packages/pypi/simple
pip install losscalculator
```

## Copyright and copyleft

Copyright (C) 2020-2022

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

