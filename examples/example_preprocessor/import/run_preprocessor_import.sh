# In this example, the preprocessor imports the exposure model (which includes both tile and building assets) into a database.

g='data/geometries.csv'
i='data/exposure.csv'
d='example_preprocessor_import_result.db'

# Because the model contains building assets in the exposure model, building geometries are provided via `-g`. 
python3 ../../../utils/preprocessor.py import -g $g -i $i -d $d -c -S 3857 -w
