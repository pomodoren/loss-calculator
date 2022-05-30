# Simple cell damage calculation example

This example provides a small damage calculation for a scenario earthquake. The example is limited to one 10-arcsec cell.  

## Run the example

Please refer to [README.md](../../README.md) for information on the program requirements and how to install the `losscalculator`.  

To run the example calculation, please execute the script  

`run_example_cell.sh`.  

Use   

`losscalculator --help`   

for information on how to use the program input options.   

## Input files  
 
`exposure.csv`: Represents the exposure model with each row providing information for one asset. Each asset in the exposure model is represented by its location, a taxonomy string describing the structural properties of the asset and the number of buildings representing the asset. This specific exposure file is defined per 10-arcsec cells.
 
`ground_motion_values.csv`: Contains the ground-motion values for the example area.

`taxonomy_mapping.csv`: Contains the mapping between the taxonomies of the exposure assets and the names of the fragility functions. The mapping is courtesy of Dr. Helen Crowley (Eucentre, Pavia, Italy).  

`intensity_measure_map.csv`: Contains the mapping between the ground-motion types as named in the ground-motion file header and in the fragility functions.  

`fragilities.xml`: This XML file contains all fragility functions needed for the taxonomies given in the exposure model, according to the mapping in `taxonomy_mapping.csv`. The fragility functions used in this example have been authored by [L. Martins and V. Silva (2020): Development of a fragility and vulnerability model for global seismic risk analyses, Bulletin of Earthquake Engineering](https://doi.org/10.1007/s10518-020-00885-1). Downloaded from [here](https://github.com/lmartins88/global_fragility_vulnerability) on 13 January 2021.  

## Output files

The example script writes the damage calculations into `example_cell_damage_result_agg.csv`, `example_cell_damage_result.csv` and `damage_result.gpkg`. Your outputs can be compared with pre-computed reference outputs in the same directory, showing the expected result of the example calculations.  

The tree of the `example_cell` directory structure is shown below:  

```
.  
├── ...   
├── example_cell     
│   ├── reference_damage_result.gpkg  
│   ├── reference_example_cell_damage_result.csv  
│   ├── reference_example_cell_damage_result_agg.csv 
│   ├── run_example_cell.sh
│   ├── README.md
│   └── data
│       ├── exposure.csv             
│       ├── ground_motion_values.csv             
│       ├── taxonomy_mapping.csv    
│       ├── intensity_measure_map.csv    
│       └── fragilities.xml        

```

