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

def Taxonomy_to_Fragility(gmDict, taxonomyToFragilitySource, fragilityFileDir):

taxonomyToFragilityMap = {}
for mappingItem in taxonomyToFragilitySource:
    fragilityFunction = list(csv.reader(open(fragilities_path + "/" + mappingItem[1] + ".csv")))
    if mappingItem[0] in taxonomyToFragilityMap:
    # implement your duplicate row handling here
        pass
    taxonomyToFragilityMap[mappingItem[0]] = [mappingItem[1], gmDict[fragilityFunction[0][0]]]
return(taxonomyToFragilityMap)
