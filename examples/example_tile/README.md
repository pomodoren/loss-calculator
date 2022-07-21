# Cell and building damage calculation example

This example provides both preprocessing and damage calculation for a scenario earthquake including a few level-18 Quadtree tiles and buildings in the tiles. Please note that the complete tiles (tiles in which all the building's geometries are available. Tiles can also be considered complete in the case no building exists in them) do not have any data in their centroid, as the assets can be located at their exact positions (building centroids).  

## Run the example

Please refer to [README.md](../../README.md) for information on the program requirements and how to install the `losscalculator`.  

To run the damage calculation example, please execute [run_example_cell_and_building.sh](damage_calculation/run_example_tile.sh).
For further information on how the input exposure database is prepared for use in a damage calculation, please check out the [preprocessing](preprocessing) folder and execute
[run_preprocessor_example_tile.sh](preprocessing/run_preprocessor_example_tile.sh). 

`losscalculator --help`   

for information on how to use the program input options.   

## Input and output files  
 
This example is made up of two parts. First, preprocessing the OpenQuake-format CSV exposure file and use the output file as the input for damage calculation using the `losscalculator`.  
The OpenQuake format CSV exposure model file ([exposure_tile.csv](preprocessing/data/exposure_tile.csv)) is first preprocessed through the [preprocessor.py](../../utils/preprocessor.py) (we only use the `import` command) and the output file (`reference_exposure_tile.db`) is then used as the input exposure model for the damage calculation using the `losscalculator`. 

## Preprocessing

### Input files 

`exposure_tile.csv`: Represents the exposure model with each row providing information for one asset. Each asset in the exposure model is represented by its location, a taxonomy string describing the structural properties of the asset and the number of buildings representing the asset. This specific exposure file is defined on level-18 Quadtree tiles.

`OSM_buildings_tile`: Contains the `OpenStreetMap` IDs and geometries of the buildings present in the input CSV exposure file in GeoPackage format given in the WGS84 coordinate reference system (EPSG:4326) .
 
### Output files

`reference_exposure-tile.db`: Represents the exposure model along with the geometries as database. The exposure database has a built-in damage structure that can be easily filled with damage assessment values using the `losscalculator`. 

## Damage calculation

### Input files

`reference_exposure_tile.db`: Represents the exposure model database. This database will be copied to the `damage_calculation` folder every time the user executes the [run_example_cell_and_building.sh](damage_calculation/run_example_tile.sh) script. This is to preserve the output created after preprocessing, due to the fact that the damage calculation values are written to the same input exposure database after running the damage calculation.

`ground_motion_field.csv`: Contains the ground-motion values for the example area.

`esrm20_exposure_vulnerability_mapping.csv`: Contains the mapping between the taxonomies of the exposure assets and the names of the fragility functions. The mapping is courtesy of Dr. Helen Crowley (Eucentre, Pavia, Italy), downloaded from [here](https://gitlab.seismo.ethz.ch/efehr/esrm20/-/blob/main/Vulnerability/esrm20_exposure_vulnerability_mapping.csv) on 21st July 2022.

`fragility_ESRM20_various_IM.xml`: This file contains all fragility functions authored by [L. Martins and V. Silva (2020): Development of a fragility and vulnerability model for global seismic risk analyses, Bulletin of Earthquake Engineering](https://doi.org/10.1007/s10518-020-00885-1). Downloaded from [here](https://github.com/lmartins88/global_fragility_vulnerability) on 13 January 2021.

### Output files

`reference_exposure_tile.db`: Damage assessment results in the database. Please note that this file includes damage assessment values while the `reference_exposure_tile.db` in the `preprocessing` folder does not. This means that your input exposure database will be overwritten after damage calculation. 


User's outputs(of both `preprocessor` and the `losscalculator`) can be compared with pre-computed reference outputs in the same directory, showing the expected result of the example calculations.  


The tree of the `example_tile` directory structure is shown below:  

```
.  
├── ...   
├── example_tile
│   ├── preprocessing  
│   │   ├── run_preprocessor_import_and_export.sh  
│   │   ├── reference_exposure_tile.db
│   │   └── data  
│   │       ├── exposure_tile.csv 
│   │       └── OSM_buildings_tile.gpkg
│   ├── damage_calculation
│   │   ├── run_example_tile.sh
│   │   ├── reference_exposure_tile.db *  
│   │   └── data             
│   │       ├── ground_motion_field.csv             
│   │       ├── esrm20_exposure_vulnerability_mapping.csv 
│   │       ├── esrm20_exposure_vulnerability_mapping.csv      
│   │       └── fragility_ESRM20_various_IM.xml       
│   └── README.md

Please note that the `reference_exposure_tile.db` in the `damage_calculation` folder includes more data than the `reference_exposure_tile.db` in the `preprocessing` folder. 
```
