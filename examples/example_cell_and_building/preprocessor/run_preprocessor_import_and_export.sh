python3 ../../../utils/preprocessor.py import -g data/geometries.csv -i data/exposure.csv -d data/exposure.db -c -S 3857 -w
python3 ../../../utils/preprocessor.py export -o data/exposure_aug.csv -d data/exposure.db -w
