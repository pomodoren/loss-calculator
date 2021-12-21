f='data/fragilities.xml'
t='data/taxonomy_mapping.csv'
e='data/exposure.csv'
g='data/ground_motion_values.csv'
m='data/intensity_measure_map.csv'
losscalculator damage -f $f -m $m -g $g -e $e -t $t --overwrite
