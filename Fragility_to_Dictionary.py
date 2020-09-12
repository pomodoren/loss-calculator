import csv

# INPUTS:
# gmDict: Dictionary with keys as gm-type and 
# values as the relative column number
# taxonomyConversionCsv : A file with first column
# as taxonomies and the second column as the name of
# relative fragility function(type : _csv.reader matrix)
# fragilities_path: Path to the folder of fragility functions

# OUTPUT: 
# This Function returns a dictionary with 
# taxonomies as keys and their relative 
# fragility names, the ground-motion-type based
# on which the fragility function is defind;
# and the specific gm-type column-number in
# the ground-motion-field file.

def Fragility_to_Dictionary(gmDict,taxonomyConversionCsv,fragilities_path):

taxonomyConversionDict = {}
for row in taxonomyConversionCsv:
    fragilityFileName = row[1] + ".csv"
    data = list(csv.reader(open(fragilities_path + "/" + fragilityFileName)))
    gmType=data[0][0]
    columnNumber = gmDict[gmType]
    if row[0] in taxonomyConversionDict:
    # implement your duplicate row handling here
        pass
    dictValue = [row[1],columnNumber]
    taxonomyConversionDict[row[0]] = dictValue
return(taxonomyConversionDict,gmType)
