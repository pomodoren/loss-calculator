# Cell and building damage calculation example

This example provides both preprocessing and damage calculation for a scenario earthquake including both tile and building assets in 10-arcsec cells.  

## Run the example

Please refer to [README.md](../../README.md) for information on the program requirements and how to install the `losscalculator`.  

To run the example calculation, please execute the script  

`run_example_cell.sh`.  

Use   

`losscalculator --help`   

for information on how to use the program input options.   

## Input files  
 
`exposure.csv`: Represents the exposure model with each row providing information for one asset. Each asset in the exposure model is represented by its location, a taxonomy string describing the structural properties of the asset and the number of buildings representing the asset. This specific exposure file is defined per 10-arcsec cells.

`reference_exposure.db`: Represents the exposure model with the geometries as database. This file is generated after being imported by the `preprocessor`.

`reference_exposure_aug.csv`: Represents the augmented exposure model. This file is generated after being imported and then exported by the `preprocessor`.
 
`geometries.csv`: Contains the geometries of the buildings of the exposure model.
 
`ground_motion_values.csv`: Contains the ground-motion values for the example area.

`taxonomy_mapping.csv`: Contains the mapping between the taxonomies of the exposure assets and the names of the fragility functions. The mapping is courtesy of Dr. Helen Crowley (Eucentre, Pavia, Italy).  

`intensity_measure_map.csv`: Contains the mapping between the ground-motion types as named in the ground-motion file header and in the fragility functions.  

`global_fragility_vulnerability-2018.0.0`: This folder contains all fragility functions needed for the taxonomies given in the exposure model, according to the mapping in `taxonomy_mapping.csv`. The fragility functions used in this example have been authored by [L. Martins and V. Silva (2020): Development of a fragility and vulnerability model for global seismic risk analyses, Bulletin of Earthquake Engineering](https://doi.org/10.1007/s10518-020-00885-1). Downloaded from [here](https://github.com/lmartins88/global_fragility_vulnerability) on 13 January 2021.  

## Output files

The example script writes the damage calculations into `reference_example_cell_and_building_damage_result.csv`, `reference_example_cell_and_building_damage_result_agg_building.gpkg` and `reference_example_cell_and_building_damage_result_agg_tile.gpkg`. Your outputs can be compared with pre-computed reference outputs in the same directory, showing the expected result of the example calculations.  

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

