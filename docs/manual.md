# losscalculator

This program computes the probabilities of occurrence (PoO) of damage states for real or scenario
earthquakes, given a ground-motion field, an exposure model representing the assets in the
region of interest and fragility functions that model the probability of exceeding defined
damage states given a set of ground-motion values of a specific type.  

## Installation
To know more on how to install, please refer to the [README.md](../README.md) 

## Terminology

**Asset:**  
An asset is something of value, which can include buildings and population. For example, an asset can include an individual building at a given location, or a number of buildings that are grouped and co-located at a single location and are classified with the same taxonomy. Please note that, due to probabilistic assessment of building types, each building’s structural types can be represented by a different asset with the respective frequency.  

**Exposure model:**  
A set of assets grouped together, according to their geographical location, taxonomy and value. Each line of the exposure model file represents information for an asset.  

**Fragility function:**  
The probability of exceeding a set of damage states, given a set of ground-motion values of a specific type. These functions are defined in csv files.  

**Ground-motion field:**  
The geographic distribution of ground-motion values (of a real or scenario earthquake).  

**Damage states:**  
Damage states describe some predefined types and extent of damage which structures can experience after an earthquake. The damage states used in this program are defined by the fragility functions. Often, these are _slight_, _moderate_, _extensive_ and _complete_. Please note that this program computes damage for only four damage states (probabilities of exceeding four damage states is calculated regardless of the damage states names in the fragility functions, but the result file header for the number of buildings of each damage states remain as: structural_no_damage, structural_slight, structural_moderate, structural_extensive and structural_complete)  

**Taxonomy:**  
Schema used to classify assets. For buildings, the classification schema considers a number of attributes including lateral-load resisting system and the building’s material, height and year of construction. Please see the [GEM taxonomy](https://taxonomy.openquake.org/) for a good example.  

Definitions in this terminology section are taken from the `Glossary` section of the [OpenQuake documentation](https://docs.openquake.org/manuals/OpenQuake%20Manual%20%28latest%29.pdf).  

## Usage

To run the program please call:  

`losscalculator damage [OPTIONS] -e filepath -f filepath/-c pathname -g filepath -t filepath`  

Use `python3 damage_calculator.py --help` for information on how to use the program input options.  

## Program input parameters

### Required parameters 

**`-e`, `--exposure=filepath`**  
Defines the path to the exposure model file.  

A CSV exposure model file example extract:  

	"id","lon","lat","taxonomy","number","structural","night","occupancy","admin_name","admin_ID","tile_id","tile_geometry","building_id","building_geometry"
    "GDE_Ind_65386",23.6317973417,38.063296952,"CR/LFINF+CDM/H:2",0.224973135611,401840.352396,0.0,"Ind","Aspropyrgos","GR_3515002",2423204507,"POLYGON ((23.63055555555556 38.0611111111111, 23.63333333333335 38.0638888888889, 23.63055555555556 38.0611111111111))",222934686,"POLYGON ((23.63084695460133 38.06460056593416, 23.63101592770628 38.062811746918, 23.63084695460133 38.06460056593416))"
    "GDE_Com_940036",23.6319444444,38.0625,"CR/LDUAL+CDM/H:1/8.0",12.5,61.8328463283,0.0,"Com","Aspropyrgos","GR_3515002",2423204507,"POLYGON ((23.63055555555556 38.0611111111111, 23.63333333333335 38.0611111111111, 23.63333333333335 38.0638888888889, 23.63055555555556 38.0638888888889, 23.63055555555556 38.0611111111111))",-1,"POINT EMPTY"

Please note that in case of having an OpenQuake-compatible CSV exposure model file, the [preprocessor](../utils/preprocesspr.py) can be used. Please first use the `import` command to create the internal database format and then the `export` command to write to a CSV exposure file that has the same format as the example above. For this, you will need a file that contains geometries of the building assets if there are any in your exposure model. For further information on the `preprocessor`, please follow this manual.
    
Exposure items definition:  
Please note that the assets of the region of interest can be represented in two ways per tile. Either they are aggregated per tile (located in the center of the respective tile) or they are represented as single buildings at their respective location (building centroid) within the tile. A combination of both is possible too.	
    id:  
    Unique ID for each asset in the exposure model. It can consist of both letters and numbers. The ID relates each asset in the exposure model to the respective entries in the results. IDs can be freely defined as long as they contain numbers, letters and `_` only.  
    
    lon:  
    Longitude of the asset (centroid of either a building or a tile, depending on the exposure type).  
    
    lat:  
    Latitude of the asset (centroid of either a building or a tile, depending on the exposure type).  
    
    taxonomy:  
    Explained above in Section `Terminology`.

    number:  
    Number of buildings for the given asset (float). Due to the probabilistic assessment of building types, each building’s possible structural type is represented by a different asset with a respective frequency. Also, the distribution of aggregated exposure models to tiles can cause non-cardinal building numbers per tile.
    
    structural:  
    Reconstruction cost of the asset in an undefined currency. The user needs to make sure that only one currency is used. 
    
    night:  
    Number of people expected at night-time in the asset.  
    
    occupancy:  
    Occupancy type of the asset. Common types are _industrial_, _commercial_, and _residential_, but other types are possible.
    
    admin_name:  
    Name of the administrative unit of the asset location.  
    
    admin_ID:  
    ID of the administrative unit of the asset location.  
    
    tile_id: 
    An ID used to trace back each asset to the tile the asset is located in. An asset, regardless of being a building-type asset or a tile-type asset contains a tile ID. `tile_id`'s can be freely defined as long as they contain numbers, letters and `_` only. These IDs can refer to either a Quadkey or a 10-arsec cell.
    
    tile_geometry:  
    Geometry of each tile. Geometries of tiles (or 10-arcsec cells) are computed interally in the `preprocessor.py`.  
    
    building_id:  
    An ID code used to trace back each asset to its source building. In this case, if an asset originates from a tile (not coming from a building), `building_id` is set to `-1`. `building_id`s can be freely defined as long as they contain numbers, letters and `_` only.  
    
    building_geometry:  
    Geometry of each building asset. In case of `building_id` being `-1`, the geometry is defined as `"POINT EMPTY"`.  

**`-E`, `--exposure-format`**  
Defines the format of the exposure model file. Options: [`spatialite`, `csv`]. Default is `csv`.

**Fragility Functions**

Please note that one can use either the parameter `-f` or `-c` for introducing fragility functions into the `losscalculator`. But presence of at least one is required. Below, you can see the details on how to use either option.

**`-c` `--csv-directory=pathname`**  
Path to the directory with fragility-function files.  

Please note that this option points to a directory containing all the fragility-function files related to the taxonomies used in the computation.  

Fragility-function file example extract:  

	PGA,0.050000 ,0.052179 ,0.054454 ,0.056827 ,... ,3.271841 ,3.414451
	slight,0.000000 ,0.000000 ,0.000000 ,0.000000 ,... ,0.873138 ,0.887882
	moderate,0.000000 ,0.000000 ,0.000000 ,0.000000 ,... ,0.440287 ,0.469610
	extensive,0.000000 ,0.000000 ,0.000000 ,0.000000 ,... ,0.222803 ,0.245484
	complete,0.000000 ,0.000000 ,0.000000 ,0.000000 ,... ,0.121331 ,0.136897

In a fragility function, sets of probabilities of exceedance (one row per damage state) are defined for a set of ground-motion values (first row).
Each fragility function can be defined based on any ground-motion type such as `PGA`, `SA(0.3)`, `SA(0.6)`, `SA(1.0)` etc. 
    
**`-f` `--fragilities=filepath`**  
Path to the fragility-function XML file.  

This single file should contain all the fragility functions (either continuous or discrete) needed for the damage calculation.  

**`-t` `--taxonomy-map=filepath`**  
Filepath of the mapping file, defining the mapping from taxonomy strings in the exposure model to (usually simpler) taxonomy strings which are provided by the fragility functions. If not provided, taxonomy strings will be used as provided in the exposure model.  

File example extract:  
	
	taxonomy,fragility_function_conversion  
	CR/LDUAL+CDM/HBET:6-/11.0,CR_LDUAL-DUM_H6  
	CR/LDUAL+CDM/HBET:6-/5.0,CR_LDUAL-DUL_H6  
	CR/LDUAL+CDM/HBET:6-/SOS/11.0,CR_LDUAL-DUL_H6
	CR/LFINF+CDM/H:2, CR_LFINF-DUM_H2
	...  

**`-g` `--ground-motion-field=filepath`**  
Path to the file that contains the ground-motion field.  

The ground-motion field needs to include values for all ground-motion types present in all fragility functions used for a computation.  

File example extract:  

	lon,lat,gmv_PGA,gmv_SA(0.3),gmv_SA(0.6),gmv_SA(1.0)  
	23.62917,38.06528,0.1291617,0.2559737,0.1626296,0.08834055  
	...  
	23.63472,38.05972,0.1246124,0.2471472,0.1570672,0.08533953  

The ground-motion values at asset locations are estimated through interpolation, thus the ground-motion field needs to geographically extend further around the asset locations. 

## Optional Parameters

**`-m`, `--intensity-measure-map=filepath`** 
Defines the path to the file that maps the intensity-measure names in the ground-motion field file to the intensity-measure names used in the fragility functions. If not provided, the default set will be used. 
The default set is defined as follows:  
`DEFAULT_INTENSITY_MEASURE_MAP = {  
    "SA(0.3)": "gmv_SA(0.3)",  
    "SA(0.6)": "gmv_SA(0.6)",  
    "SA(1.0)": "gmv_SA(1.0)",  
    "SA(1)": "gmv_SA(1.0)",  
    "PGA": "gmv_PGA",  
    "MMI": "gmv_MMI",  
}`

**`-h`, `--help`**  
Provides information on the inputs and terminates the program.  

**`-i`, `--interpolation-method={linear, nearest, cubic}`**  
Defines the method for interpolating ground-motion values. Default is `linear`.  
The ground-motion values are interpolated at the asset locations using this method.  

**`-s`, `--spatialite-extension=filepath`**  
Defines the filepath of the Spatialite extension. Default is `mod_spatialite`.  

**`-w`, `--overwrite`**  
If set, an existing result file will be overwritten, otherwise the program will terminate.  

**`-r` `--results=filepath`**  
Result filepath. Default is `damage_result.gpkg`.  

**`-o`, `--output-format`**  
Defines format of the result output. Options: [`gpkg`, `csv`]. Default is `gpkg`.
Output to Geopackage ONLY works when option `-a` is set to either `building` or `tile.`  

**`-a`, `--aggregation`**  
Defines the type of the result aggregation. Options: [`no`, `building`, `tile`]. Default is `building`.  
`no` provides detailed results, best used for debugging, and does not work with the output in Geopackage format. Options `building`/`tile` result in aggregation of the results per `building`/`tile`.  

## Output

The `losscalculator` can return damage assessment files in different formats ('csv' or 'gpkg'). In case of CSV format, one can choose to either aggregate the results over tiles or buildings, or have detailed asset by asset results.  
In case of a GeoPackage result file, the program works only with either building or tile aggregation.  

An example extract of the information stored in the result file is as follows:  
    
    id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID,tile_id,tile_geometry,building_id,building_geometry,gm_value,gm_type,PoES,PoOS,structural_no_damage,structural_slight,structural_moderate,structural_extensive,structural_complete  
    GDE_Ind_65386,23.6317973417,38.063296951999995,CR/LFINF+CDM/H:2,0.224973135611,401840.352396,0.0,Ind,Aspropyrgos,GR_3515002,2423204507,"POLYGON ((23.63055555555556 38.0611111111111, 23.63333333333335 38.0638888888889, 23.63055555555556 38.0611111111111))",222934686,"POLYGON ((23.63084695460133 38.06460056593416, 23.63101592770628 38.062811746918, 23.63084695460133 38.06460056593416))",0.25303021062670217,gmv_SA(0.3),"[0.10903076520646712, 0.0016772034759250452, 0.00013973096336734918, 2.273581971606073e-05]","[0.8909692347935328, 0.10735356173054207, 0.001537472512557696, 0.00011699514365128846, 2.273581971606073e-05]",0.20044414248443435,0.0241516674015291,0.0003458900120658274,2.6320764318489743e-05,5.114948652208578e-06  
    GDE_Com_940019,23.631944444400002,38.0625,CR/LDUAL+CDH/H:1/15.0,28.3,61.8328463283,0.0,Com,Aspropyrgos,GR_3515002,2423204507,"POLYGON ((23.63055555555556 38.0611111111111, 23.63333333333335 38.0611111111111, 23.63333333333335 38.0638888888889, 23.63055555555556 38.0638888888889, 23.63055555555556 38.0611111111111))",28.299760160977932,0.00023983902206814323,0.0,0.0,0.0 
    ...  

### Output information definition
	
The output items (in case of a CSV damage assessment output file)  
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID,tile_id,tile_geometry,building_id,building_geometry,gm_value,gm_type,PoES,PoOS,structural_no_damage,structural_slight,structural_moderate,structural_extensive,structural_complete`
are explained above and the rest of the items are explained below.  

**`gm_value`:**  
	The ground-motion value at the asset location. 

**`gm_type`:**  
    Type of the ground-motion value assigned to the asset.
    Although the ground-motion-field file might contain more than one ground-motion type for each location, only one can be assigned to each asset in the result file. The type of the ground-motion value assigned to each asset matches the ground-motion type mentioned in the fragility-function relevant to the asset.

**`PoE`:**  
    Probability of exceeding (PoE) a particular damage state for an asset with a specific ground-motion value is calculated using linear interpolation on the PoE values of the same damage state given in the respective fragility function.  

**`PoO`:**  
    Probability of occurrence (PoO) of a damage state.   
As an example, using the PoEs for the four damage states _slight_, _moderate_, _extensive_ and _complete_,  the PoOs are computed as follows:

PoO[_no_damage_] = 1 – PoE[_slight_]

PoO[_slight_] = PoE[_slight_] - PoE[_moderate_]

PoO[_moderate_] = PoE[_moderate_] - PoE[_extensive_]

PoO[_extensive_] = PoE[_extensive_] - PoE[_complete_]

PoO[_complete_] = PoE[_complete_]

**`structural_no_damage`:**  
    Number of structural undamaged buildings for the given asset. 

**`structural_slight`:**  
    Number of structural slightly-damaged buildings for the given asset. 

**`structural_moderate`:**  
    Number of structural moderately-damaged buildings for the given asset. 

**`structural_extensive`:**  
    Number of structural extensively-damaged buildings for the given asset. 

**`structural_complete`:**  
    Number of structural completely-damaged buildings for the given asset. 
 
    
# Preprocessor

This program imports a CSV exposure model into a database for damage calculation using the `losscalculator`.
The `losscalculator` computes earthquake-related damage in a building-specific way. For a building-specific calculation, the exposure model needs to include both the geometries of tiles (As explained above in the section `-e` input, each asset in an exposure model can be represented either by their exact locations or in center of a tile.) and the buildings in addition to the data provided by
an OpenQuake-compatible exposure model (An OpenQuake-compatible exposure model CSV file, with minimum information provided, has the headers: `id,lon,lat,taxonomy,number,structural,night,occupancy`). In fact, this program puts the geometries of both tiles and buildings together along with the OpenQuake-compatible exposure model information in a database format.  
In addition to the `import` command (which use is explained above), the `preprocessor.py` provides an `export` command for exporting the database exposure model to a CSV file.  

## Usage 

As an example on how to import an input CSV exposure model file to a database, check out the [preprocesor import example](../examples/example_preprocessor/import) directory and execute the [run_preprocessor_import.sh](../examples/example_preprocessor/import/run_preprocessor_import.sh).  

To export a database to a CSV output exposure model, check out the [preprocesor export example](../examples/example_preprocessor/export) directory and execute the [run_preprocessor_export.sh](../examples/example_preprocessor/export/run_preprocessor_export.sh).  

## Program input parameters

**`-i`, `--import-search-pattern`**: str, optional  
Search pattern for the input CSV exposure model files (e.g. `*.csv`).  
Each input CSV exposure model file should follow the format below:   
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID,origin_id`   
Where `origin_id` is a unique ID which enables us to trace an asset back to either the tile or the building it is originated from.
Only required when using `import` command.  

**`-d`, `--exposure-database`**: str, required  
Defines the path to an exposure model database file.  
When using `import` command, it points to a file where the exposure database file is to be stored.  
When using `export` command, it points an existing exposure database file from which an output CSV
exposure file with header
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID, tile_id,
tile_geometry, building_id ,building_geometry` is exported.  

**`-g`, `--building-geometries`**: str, optional  
Defines the path to the file which maps building IDs (`origin-id` column in an input OpenQuake-compatible CSV exposure model file points to building IDs if the asset is originated from a building or tile IDs if the asset is defined by center of a tile) to both the building geometries and the tile IDs in which the building centroids are located.  
Only required if there are building assets in the `-i` input file (the input OpenQuake-compatible CSV exposure model file). 

Building geometries file example extract:  
    
    origin_id;geometry;tile_id    
	OSM_517924352;POLYGON((2641289.26886243 4582010.12482994,2641299.67723482
	4582007.12923406,2641304.17454225 4582019.8887829,2641294.42295486
	4582023.47785041,2641291.51751615 4582013.47368108,2641290.54903658
	4582013.85519583,2641289.26886243 4582010.12482994));cell_2425278141  
	...  
	OSM_585772157;POLYGON((2644395.16 4566329.71,2644395.62 4566343.61,2644412.41
	4566343.04,2644411.94 4566329.27,2644406.98 4566329.44,2644406.93 4566328.05,
	2644398.08 4566328.24,2644396.22 4566328.38,2644396.26 4566329.68,2644395.16
	4566329.71));cell_2430462151  

Please note that the delimiter is `;`.  

**`-S`, `--srid`**: str, optional
Defines the building geometry projection SRID. This input is only needed if the building
geometries SRIDs are not 4326. All the geometries will be transformed to 4326.

**`-c`, `--cells`**: optional
This input is needed when using 10 arc-seconds cells instead of Quadtree tiles. The cell ID starts from the north-west corner of the world, moves east per row, and finishes at the south-east corner of the world.
First cell ID is 0, last cell ID is 8,398,079,999 (total number of cells is 8,398,080,000).

**`-o`, `--export-filepath`**: str, optional  
Defines the path to a file the database exposure model is exported to.
The exported CSV exposure model file follows the format below:
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID, tile_id,
tile_geometry, building_id ,building_geometry`  
Only required when using the `export` module.  

**`-s`, `--spatialite-extension`**: str, optional  
Defines the file path of the Spatialite extension. (default: mod_spatialite)  

**`-w`, `--overwrite`**: optional  
To overwrite an existing exposure model file.  

## Output
### Using import command

The output using import command is a database exposure model file. 

### Using export command

The output using the export command is a CSV exposure model file(OQ-compatible) exported from a database exposure model with headers as below:  
`id,lon,lat,taxonomy,number,structural,night,occupancy,admin_name,admin_ID, tile_id,
tile_geometry, building_id ,building_geometry`  
Definition of each column of the header is explained above.
