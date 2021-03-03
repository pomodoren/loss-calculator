This calculator splits the exposure into tiles and computes the ground-motion field for each
tile everytime in a tile. This makes the program very slow. Because whole the 
given ground-motion field is in and used for interpolation repeatedly every time in a tile.  

The input to this calculator is the augmented exposure model file. The code to convert an
exposure model into an augmented one is given in the directory `utils` named `preprocessor.py`.
