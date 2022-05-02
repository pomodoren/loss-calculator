# Because this program can return damage assessment files in different formats
# ('csv' or 'gpkg'), with or without aggregation, the example produces all possible damage outputs.
# You can check your results for this example with the reference
# result files given in this directory. Please execute `losscalculator --help`
# after installation of the `losscalculator` for more information on how to run the program .

f='data/fragilities.xml'
t='data/taxonomy_mapping.csv'
e='data/exposure.csv'
g='data/ground_motion_values.csv'
m='data/intensity_measure_map.csv'
r1='example_cell_damage_result.csv'
r2='example_cell_damage_result_agg.csv'


losscalculator damage -f $f -m $m -g $g -e $e -E 'csv' -t $t -r $r1 -o 'csv' -a 'no' -w
losscalculator damage -f $f -m $m -g $g -e $e -E 'csv' -t $t -r $r2 -o 'csv' -a 'tile' -w
# This program cannot output to GeoPackage file without aggregation (option `-a`). Because
# the data of this example only has tile assets, the example aggregates over tiles.
losscalculator damage -f $f -m $m -g $g -e $e -E 'csv' -a 'tile' -t $t -w
