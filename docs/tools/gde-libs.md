# GDE libraries

Loss Calculator uses libraries from the Global Dynamic Exposure ecosystem.

## ExposureLib

`exposurelib` provides the exposure-data interface used to read GDE exposure databases. It
connects entities, assets, taxonomies and their represented quantities.

## DatabaseLib

`databaselib` provides shared database support for SpatiaLite and PostGIS.

## Related libraries

- `taxonomylib` handles building-taxonomy structures;
- `pygeotile` supports tile identifiers;
- Shapely, GeoPandas, Fiona and PyProj provide geometry and coordinate operations.

The supported dependency ranges are declared in `setup.py`. Inspect the installed versions with:

```bash
python -m pip show exposurelib databaselib taxonomylib
```

These libraries are dependencies rather than source folders in this repository. Version and
schema compatibility should be recorded with every reproducible exposure release.

