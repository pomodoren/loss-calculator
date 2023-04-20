import rasterio
from pyproj import Transformer
from databaselib import SpatiaLiteDatabase


def get_value_at_coordinates(raster, coordinates, input_crs=4326, raster_band=1):
    # Check if the raster CRS is the same as the CRS of the input coordinates.
    # If this is not the case, the input coordinates are transformed into the
    # correct CRS.
    if not raster.crs == rasterio.crs.CRS.from_epsg(input_crs):
        output_crs = raster.crs.to_proj4()
        transformer = Transformer.from_crs(input_crs, output_crs)
        coordinates = list(map(lambda c: transformer.transform(c[0], c[1]), coordinates))

    # The sample method takes the value of a pixel at given coordinates.
    # The coordinates are a list of tuples with X/Y values. The indexes
    # parameter defines which raster band to take. This can be either 1
    # band, or a list of band (for example, to sample RGB, the indexes
    # input should be [1,2,3]). Usually you only need the first band (1).
    res = []
    for val, in raster.sample(coordinates, indexes=raster_band):
        # If value is the nodata value, it should be 0 (or null?)
        if val == raster.nodata:
            val = 0
        res.append(val)

    return res


if __name__ == "__main__":
    # Open raster file
    raster = rasterio.open('TSW_lexis_2015_cos_n025_sm2_fine_mwh_maxLand.tif')
    db = SpatiaLiteDatabase('using_OQ/Coquimbo_both_Boundary+countryasset+buildings_1stRelease_OQ_SL_F_D.db')
    db.connect()
    db.cursor.execute(f"""
        SELECT osm_id, ST_X(ST_Centroid(geom)), ST_Y(ST_Centroid(geom))
        FROM building
        """)
    coordinates = []
    osm_ids = []
    for osm_id, x, y in db.cursor:
        coordinates.append((x,y))
        osm_ids.append(osm_id)

    print(len(coordinates))
    # coordinates = [(1,2), (3,4), (5,6)]  # Coordinates that you want to sample
    coordinate_crs = 4326  # CRS of the input coordinate list
    intensities = get_value_at_coordinates(raster, coordinates, coordinate_crs)
    for i in intensities:
        print(i)
    with open('intensities.csv', 'w') as f:
        f.write('osm_id,intensity,x,y\n')
        for osm_id, intensity, (x,y) in zip(osm_ids, intensities, coordinates):
            f.write(f'{osm_id},{intensity},{x},{y}\n')