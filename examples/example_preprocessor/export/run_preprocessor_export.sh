# In this example, the preprocessor converts the database exposure model to a CSV file.

o='example_preprocessor_export_result.csv'
d='data/exposure.db'

python3 ../../../utils/preprocessor.py export -o $o -d $d -w
