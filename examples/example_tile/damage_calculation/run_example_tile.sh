f='data/fragilities/*.csv'
t='data/taxonomy_mapping_Europe.csv'
e='exposure_tile.db'
g='data/ground_motion_field.csv'
m='data/intensity_measure_map.csv'

# Remove any damage assessment result that already exists.
rm damage_database_example_tile.db

# Copy the preprocessed exposure model database to keep the initial exposure database safe. This is because after executing a damage assessment, the input exposure database will be filled with damage assessment values.
cp ../preprocessing/reference_exposure_tile.db exposure_tile.db

# Compute damage
losscalculator damage -e $e -f data/fragility_ESRM20_various_IM.xml -t data/esrm20_exposure_vulnerability_mapping.csv -g $g 

# Alternatively, you can use this calling syntax:
# python3 ../../../main.py damage -e $e -f data/fragility_ESRM20_various_IM.xml -t data/esrm20_exposure_vulnerability_mapping.csv -g $g
