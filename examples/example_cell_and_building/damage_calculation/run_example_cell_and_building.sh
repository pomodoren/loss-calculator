f='data/global_fragility_vulnerability-2018.0.0/fragility_curves/fragility_other_IMs'
t='data/taxonomy_map.csv'
e='../preprocessor/data/reference_exposure_aug.csv'
g='data/ground_motion_values.csv'
r1='example_cell_and_building_damage_result_agg_building.gpkg'
r2='example_cell_and_building_damage_result_agg_tile.gpkg'
r3='example_cell_and_building_damage_result.csv'

# Download the repository of fragility functions by Martin and Silva
cd data
wget -O global_fragility_vulnerability-2018.0.0.zip "https://github.com/lmartins88/global_fragility_vulnerability/archive/refs/tags/V2018.0.0.zip"
unzip global_fragility_vulnerability-2018.0.0.zip
cd ../

losscalculator damage -c $f/"*.csv" -g $g -e $e -t $t -a "building" -r $r1 -w
losscalculator damage -c $f/"*.csv" -g $g -e $e -t $t -a "tile" -r $r2 -w
losscalculator damage -c $f/"*.csv" -g $g -e $e -t $t -a "no" -o "csv" -r $r3 -w
