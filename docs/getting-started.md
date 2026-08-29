# Getting started

## Requirements

Loss Calculator requires Python 3.10 or newer and the GDAL and SpatiaLite system libraries. On Debian or Ubuntu, install the system prerequisites first:

```bash
sudo apt-get install libgdal-dev libsqlite3-mod-spatialite
```

Create a virtual environment and install the project:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

Check that the CLI is available:

```bash
losscalculator --help
```

## Understand the inputs

A calculation needs:

1. an exposure CSV or SpatiaLite database (`.csv`, `.sqlite`, or `.db`);
2. an OpenQuake CSV ground-motion field or a USGS ShakeMap HDF file;
3. fragility or vulnerability functions as an XML file or directory of CSV files;
4. usually, a taxonomy mapping CSV that connects exposure taxonomies to function IDs;
5. unique assessment and hazard source names so results remain traceable.

Read the [Theory](theory/index.md) pages for how these sources relate.

## Validate the bundled sources

The tile example ships its sources in the repository. The Andorra example expects an exposure-share database at `docs/examples/countries/andorra/data/exposure.sqlite` (git-ignored; see the [scenario page](examples/countries/andorra/index.md)). With the Andorra database in place, validate both without changing any database:

```bash
make check-data-sources
```

The check verifies file types, required CSV headers, the SQLite integrity result, and a supported exposure schema. Override any source on the command line when working with your own data:

```bash
make check-data-sources \
  AND_EXPOSURE=/path/to/andorra-exposure.sqlite \
  EXPOSURE=/path/to/calculation-exposure.db \
  GROUND_MOTION=/path/to/ground_motion.csv \
  RESISTANCE=/path/to/fragility.xml \
  TAXONOMY_MAP=/path/to/taxonomy_map.csv
```

## Run a complete calculation

Run the bundled tile damage example from the repository root:

```bash
make run
```

This creates `build/example_tile_damage.db`. The original exposure database is not modified: the CLI copies database exposure into the output before adding results.

The equivalent command is:

```bash
python3 main.py damage \
  --exposure docs/examples/example_tile/preprocessing/reference_exposure_tile.db \
  --ground-motion-field docs/examples/example_tile/damage_calculation/data/ground_motion_field.csv \
  --resistance-source docs/examples/example_tile/damage_calculation/data/fragility_ESRM20_various_IM.xml \
  --taxonomy-map docs/examples/example_tile/damage_calculation/data/esrm20_exposure_vulnerability_mapping.csv \
  --output-filepath build/example_tile_damage.db \
  --assessment-type my_first_assessment \
  --hazard-source 'Example_tile_M0_2025.01.01,earthquake'
```

Assessment identifiers must be unique within an output database. The hazard source must contain a name and type separated by a comma.

## Build the documentation

Install the documentation dependency and build in strict mode:

```bash
python -m pip install -e '.[docs]'
make docs
```

For a local preview with automatic reload, run `make docs-serve`.
