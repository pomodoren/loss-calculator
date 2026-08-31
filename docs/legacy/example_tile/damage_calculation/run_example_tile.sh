e='exposure_tile.db'
g='data/ground_motion_field.csv'
o='damage_database_example_tile.db'

# Remove any damage assessment result that already exists.
rm -f "$o"

# Copy the preprocessed exposure model database to keep the initial exposure database safe. This is because after executing a damage assessment, the input exposure database will be filled with damage assessment values.
cp ../preprocessing/reference_exposure_tile.db exposure_tile.db

# Compute damage
losscalculator damage \
  -e "$e" \
  -g "$g" \
  -r data/fragility_ESRM20_various_IM.xml \
  -t data/esrm20_exposure_vulnerability_mapping.csv \
  -o "$o" \
  -S example_tile \
  -z 'Example_tile_M0_2025.01.01,earthquake'

# Alternatively, you can use this calling syntax:
# python3 ../../../../main.py damage ...
