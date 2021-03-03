This calculator splits the exposure into tiles, but computes the ground-motion field for all
the assets once (at first and before going into any tile) and then writes the full ground-motion
field into a dictionary along with the `asset-ids`. Whenever in a tile, the corresponding
ground-motion values can be read from the dictionary using the `asset-ids`.  
This makes the program 23 times faster than when the ground-motion values for a tile are
computed in the tile. But still 23 times slower than the case when we do not split the exposure
into tiles (and compute the full ground-motion field once for all the assets and assign the
gm value of each asset using the line number which is same for an asset in the exposure
model and its corresponding gm-value in the full ground-motion field).  

The input to this calculator is the augmented exposure model file. The code to convert an
exposure model into an augmented one is given in the directory `utils` named `preprocessor.py`. 
