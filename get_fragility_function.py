#!/usr/bin/env python
def get_fragility_function(taxonomy,fragilities_path,taxonomy_conversion_path):

	import pandas as pd
	import numpy as np
	
	taxonomy_conversion_file=pd.read_csv(taxonomy_conversion_path)
		
				##################	find new taxonomy names	##################
		
	n=taxonomy_conversion_file.loc[taxonomy_conversion_file['taxonomy'] == taxonomy, 'conversion'].iloc[0]
	new_tax=fragilities_path+"/"+n+".csv"
	
			##################	find PoEs & PoOs from fragility files		##################
	
	cls=range(1,101)
	frag = np.loadtxt(fragilities_path+"/"+n+".csv", delimiter=",", usecols=cls)
	return(frag,new_tax)
