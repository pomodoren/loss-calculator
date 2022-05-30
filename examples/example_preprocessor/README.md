# Preprocessor example

The preprocessor example contains two parts (in two directories) to test the two different commands of the `preprocessor` (the `import` and the `export`).   

For simplicity and convenience, the resulting exposure database in the `import` folder is used as the input for the export example. This way, one can compare how an input exposure model in CSV format can turn into an extended exposure model (again in CSV format), using the `import` and then `export` commands provided by `preprocessor.py`.  


## Run the example  

To run each example, execute the shell script (`run_XXX.sh`) in the respective directory. For more information on the preproessor input parameters, please execute : `python3 ../../utils/preprocessor.py --help` in the same directory.  


## Input files  

### Import

`exposure.csv`: Represents the exposure model with each row providing information for one asset. Each asset in the exposure model is represented by its location, a taxonomy string describing the structural properties of the asset and the number of buildings representing the asset. This specific exposure file is defined per 10-arcsec cells.  

`geometries.csv`: Contains the geometries of the building assets that exist in the `exposure.csv` file.   

### Export

`exposure.db`: The exposure model stored as a database.  


## Output files

### Import

`example_preprocessor_import_result.db` is the result file into which the CSV exposure model along with its geometries are imported.  

### Export

`example_preprocessor_export_result.csv` is the result file into which the `database` is exported to `CSV`.   


For more information on the definition and use of `preprocessor.py` and both its commands (`import` and `export`), please read the [manual.md](../../docs/manual.md).  


The tree of the `example_preprocessor` directory structure is shown below:

```
.  
├── ...   
├── example_preprocessor  
│   ├── import
│   │   ├── reference_example_preprocessor_import_result.db              
│   │   ├── run_preprocessor_import.sh           
│   │   └── data  
│   │           ├── exposure.csv  
│   │           └── geometries.csv  
│   ├── export
│   │   ├── reference_example_preprocessor_export_result.csv              
│   │   ├── run_preprocessor_export.sh           
│   │   └── data    
│   │           └── exposure.db
│   └── README.md

```
