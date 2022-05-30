# Cell and building damage calculation example

This example provides both preprocessing and damage calculation for a scenario earthquake including both tile and building assets in 10-arcsec cells.  

## Run the example

Please refer to [README.md](../../README.md) for information on the program requirements and how to install the `losscalculator`.  

To run the example, please first execute the [run_preprocessor_import_and_export.sh](preprocessor/run_preprocessor_import_and_export.sh) and then [run_example_cell_and_building.sh](damage_calculation/run_example_cell_and_building.sh).

Use   

`losscalculator --help`   

for information on how to use the program input options.   

## Input and output files  
 
This example is made up of two parts. First, preprocessing the OPenQuake format CSV exposure file and use the output as the input for damage calculation using the `losscalculator`.  
The OpenQuake format CSV exposure model file(`exposure.csv`) is first preprocessed through the `preprocessor.py` (after application of `import` and `export` commands) and the output of the `preprocessor` (`exposure_aug.csv`) is then used as the input eposure model for the damage calculation using the `losscalculator`. 

## Preprocessor

### Input files 

`exposure.csv`: Represents the exposure model with each row providing information for one asset. Each asset in the exposure model is represented by its location, a taxonomy string describing the structural properties of the asset and the number of buildings representing the asset. This specific exposure file is defined per 10-arcsec cells. This file in located in the (preprocessor)[preprocessor/data/] section.

`geometries.csv`: Contains the geometries of the buildings of the exposure model.
 
### Output files

`exposure.db`: Represents the exposure model with the geometries as database. This file is generated after being imported by the `preprocessor`.

`exposure_aug.csv`: Represents the augmented exposure model. This file is generated after being imported and then exported by the `preprocessor`. 

Please note that the `exposure.db` is created after the `import` command execution and the `exposure_aug.csv` is created after the `export` command execution in the `run_preprocessor_import_and_export.sh` file.

## Damage calculation

### Input files

`exposure_aug.csv`: Represents the augmented exposure model. This file is generated after being imported and then exported by the `preprocessor`.

`ground_motion_values.csv`: Contains the ground-motion values for the example area.

`taxonomy_map.csv`: Contains the mapping between the taxonomies of the exposure assets and the names of the fragility functions. The mapping is courtesy of Dr. Helen Crowley (Eucentre, Pavia, Italy).

`global_fragility_vulnerability-2018.0.0`: This folder contains all fragility functions authored by [L. Martins and V. Silva (2020): Development of a fragility and vulnerability model for global seismic risk analyses, Bulletin of Earthquake Engineering](https://doi.org/10.1007/s10518-020-00885-1). They are developed for taxonomies present in the exposure model. Also, used in `taxonomy_map.csv`. You will automatically clone the fragility function files after executing the [run_example_cell_and_building.sh](damage_calculation/run_example_cell_and_building.sh)

### Output files

`example_cell_and_building_damage_result_agg_building.gpkg`: Damage assessment result aggregated per building in GeoPackage format.

`example_cell_and_building_damage_result_agg_tile.gpkg`: Damage assessment result aggregated per tile in GeoPackage format.

`example_cell_and_building_damage_result.csv`: Damage assessment result per asset in CSV format.



Your outputs(of both `preprocessor` and the `losscalculator`) can be compared with pre-computed reference outputs in the same directory, showing the expected result of the example calculations.  


The tree of the `example_cell_and_building` directory structure is shown below:  

```
.  
├── ...   
├── example_cell_and_building
│   ├── preprocessor  
│   │   ├── run_preprocessor_import_and_export.sh  
│   │   └── data  
│   │       ├── exposure.csv 
│   │       ├── geometries.csv
│   │       ├── reference_exposure_aug.csv
│   │       └── reference_exposure.db
│   ├── damage_calculation
│   │   ├── run_example_cell_and_building.sh
│   │   ├── reference_example_cell_and_building_damage_result_agg_building.gpkg  
│   │   ├── reference_example_cell_and_building_damage_result_agg_tile.gpkg  
│   │   ├── reference_example_cell_and_building_damage_result.csv  
│   │   └── data             
│   │       ├── ground_motion_values.csv             
│   │       ├── taxonomy_map.csv       
│   │       └── global_fragility_vulnerability-2018.0.0  (created after executing the script)      
│   └── README.md

```

