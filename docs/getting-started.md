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

## The building exposure model is the centre of a calculation

Every Loss Calculator run is organised around a **building exposure model**: a
georeferenced inventory of the buildings at risk, each row a single building or an
aggregate of similar buildings at one location, classified with the
[GEM building taxonomy](https://taxonomy.openquake.org/) (material, lateral-load
resisting system, height, age, occupancy) and carrying the replacement cost
(`structural`) and occupant counts (`night`) the assessment needs. Damage, loss,
and fatalities are all this inventory re-weighted by modelled shaking.

This project is part of GFZ's **Global Dynamic Exposure (GDE)** model family
(hence the `dynamicexposure/globaldynamicexposure` repository path). Its native
input is a GDE *exposure-share* SpatiaLite database — building distributions
derived from OpenStreetMap and GHSL, read through the `exposurelib` and
`taxonomylib` packages pinned in `setup.py`. `utils/preprocessor.py` imports and
exports those databases, and `utils/prepare_country_scenario.py` aggregates one
to the compact entity / vulnerability-function CSV the examples use. A plain CSV
with the same columns (see the
[reference manual](manual.md#program-input-parameters)) works too.

The other three inputs are chosen **to match that exposure model**:

- the **ground-motion field** must cover the exposed building footprint with
  interpolation padding on every side;
- the **fragility or vulnerability functions** must cover every building class the
  exposure contains, at intensity measure types the hazard field provides;
- the **taxonomy map** is the bridge: one row per exposure taxonomy string to a
  function id.

See [Theory: Exposure](theory/exposure.md) for the modelling concepts and
[Earthquake Gen](earthquake-gen/index.md) for generating a hazard field sized to a
given exposure model.

## Understand the inputs

A calculation needs:

1. a **building exposure** model as a CSV or SpatiaLite database (`.csv`, `.sqlite`, or `.db`) — see above;
2. an OpenQuake CSV ground-motion field or a USGS ShakeMap HDF file, covering the exposure;
3. fragility or vulnerability functions as an XML file or directory of CSV files, covering the exposure's building classes;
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

## Eyeball the sources before running

`make check-data-sources` catches structural problems; it does not show whether
the numbers make sense. `utils/plot_scenario_sources.py` renders ten comparison
graphs of a scenario's exposure, vulnerability and ground-motion inputs and
prints a `PRE-FLIGHT FLAGS` summary (night-time occupancy that looks like a total,
taxonomy strings with no vulnerability function, a ground-motion field that
barely changes with magnitude, and so on). For the Andorra scenario already on
disk:

```bash
make plot-andorra-sources          # writes PNGs to build/scenario-diagnostics/
```

For your own data, call the script directly (paths mirror `check_data_sources`,
`--ground-motion` repeats per magnitude, `--strict` exits non-zero on a
CRITICAL/SERIOUS flag):

```bash
python utils/plot_scenario_sources.py \
  --exposure /path/to/exposure.csv \
  --ground-motion /path/to/ground_motion_mw6.csv \
  --ground-motion /path/to/ground_motion_mw7.csv \
  --vulnerability /path/to/vulnerability_structural.xml \
  --taxonomy-map /path/to/taxonomy_mapping.csv \
  --out build/scenario-diagnostics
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
