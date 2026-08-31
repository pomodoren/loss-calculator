# Loss Calculator reference manual

Loss Calculator evaluates a scenario earthquake from four compatible inputs:

> hazard field + exposure model + resistance model + taxonomy mapping → damage or loss

This is the technical reference shared by every example. For a guided workflow, start with
[Practical Info](workshop/workshop.md). Andorra demonstrates the complete chain; Tokyo, Hiroshima
and Istanbul currently demonstrate hazard and define the downstream data still needed.

## Commands

The CLI provides three assessment types:

| Command | Resistance input | Exposure quantity | Result |
| --- | --- | --- | --- |
| `damage` | fragility functions | `number` | probability or expected count by damage state |
| `buildingloss` | vulnerability, or fragility plus consequence | `structural` | expected structural loss |
| `humanloss` | vulnerability, or fragility plus consequence | `night` | expected fatalities |

Run the installed entry point or repository script:

```bash
losscalculator --help
python main.py --help
```

The general form is:

```bash
python main.py COMMAND \
  --exposure EXPOSURE \
  --ground-motion-field GROUND_MOTION \
  --resistance-source RESISTANCE \
  --taxonomy-map TAXONOMY_MAP \
  --output-filepath OUTPUT \
  --assessment-type ASSESSMENT_ID \
  --hazard-source EVENT_NAME,earthquake
```

`COMMAND` is `damage`, `buildingloss`, or `humanloss`.

### Complete building-loss example

The Andorra risk example publishes the expanded command for each magnitude:

```bash
python main.py buildingloss \
  -e docs/andorra/outputs/exposure.csv \
  -g docs/andorra/outputs/ground_motion_mw7.csv \
  -r data/andorra/vulnerability/vulnerability_structural.xml \
  -t docs/andorra/outputs/taxonomy_mapping.csv \
  -o build/andorra_mw7_loss.csv \
  -S andorra_mw7_openquake \
  -z AND_M7_openquake,earthquake
```

Use `make run-andorra-risk` for the maintained three-magnitude workflow.

## Program input parameters

Exposure, ground motion and resistance are validated immediately after parsing and are required
for normal calculations, alongside the parser-required output and provenance identifiers.

## Required parameters

### Assessment command

The positional command determines which model is loaded and which exposure quantity is weighted.
A vulnerability XML cannot be used for `damage`; fragility without a consequence model cannot
directly produce monetary or human loss.

### `-e`, `--exposure`

Path to an exposure CSV or SpatiaLite database ending in `.csv`, `.sqlite`, or `.db`.

The current CSV contract requires:

| Column | Meaning |
| --- | --- |
| `id` | unique result-row identifier |
| `id_1` | entity or location identifier used for aggregation |
| `lon`, `lat` | WGS 84 coordinates (EPSG:4326) |
| `taxonomy` | exposure taxonomy before optional mapping |
| `number` | represented building count; fractional values are allowed |
| `structural` | total structural value represented by the row |
| `night` | people represented at night |
| `occupancy` | building-use category |

```csv
id,id_1,lon,lat,taxonomy,number,structural,night,occupancy
AND_1_1,1,1.491713,42.466001,CR/CDL+ERM/H:1/IND,0.004702,564.06,0.0288,IND
```

`structural` must use one documented currency and valuation basis. `night` must have a
documented population concept and reference date. Neither is inferred by the calculator.

For database input, the calculator copies the source database to the output before creating or
updating calculation tables. The original is not modified.

See the [exposure concept](workshop/exposure/index.md) and
[Andorra exposure example](workshop/exposure/andorra_exposure.ipynb).

### `-g`, `--ground-motion-field`

Path to either an OpenQuake-style CSV, or a USGS ShakeMap HDF file when `--usgs-shakemap` is set.

```csv
lon,lat,gmv_PGA,gmv_SA(0.3),gmv_SA(0.6),gmv_SA(1.0)
1.386296,42.393284,0.214179,0.421185,0.217922,0.110417
```

The field must cover exposure locations and supply every intensity measure required by mapped
resistance functions. Ground motion is interpolated at asset locations; exposure outside the
field's spatial hull is excluded.

See the [hazard guide](workshop/hazard/index.md) and the four city hazard examples.

### `-r`, `--resistance-source`

Path to an NRML XML fragility/vulnerability model or a directory of CSV function files.

`damage` loads fragility. `buildingloss` and `humanloss` load vulnerability unless
`--consequence-file` is supplied, in which case fragility is combined with consequence.

### `-o`, `--output-filepath`

The extension must match the exposure:

- CSV exposure → CSV output;
- `.sqlite` exposure → `.sqlite` output;
- `.db` exposure → `.db` output.

A non-empty CSV output is rejected rather than overwritten. Database exposure is copied to the
output, so use a different path from the source.

### `-S`, `--assessment-type`

A stable, descriptive calculation identifier, such as `andorra_mw7_openquake`. Use a unique
identifier when multiple assessments are stored in one database.

### `-z`, `--hazard-source`

Event name and hazard type separated by a comma:

```text
AND_M7_openquake,earthquake
```

Keep it stable across reruns of the same hazard release and change it when the event or field
changes.

## Optional parameters

### `-t`, `--taxonomy-map`

CSV mapping from exposure taxonomy to resistance-function identifier:

```csv
taxonomy,conversion
CR/CDL+ERM/H:4/RES,CR/LFINF/CDL+ERM/H:4/RES
```

If omitted, exposure taxonomies are passed directly to the resistance model. Mapping is a
scientific decision: retain exact matches, fallbacks, confidence and review notes separately.

### `-i`, `--interpolation-method`

One of `linear` (default), `nearest`, or `cubic`. Validate the choice against field spacing,
geometry and intended interpretation.

### `-c`, `--consequence-file`

CSV consequence model used with fragility to calculate building or human loss. It is not used when
loss is supplied directly by vulnerability functions.

### `-m`, `--intensity-type-map`

CSV mapping between ground-motion intensity names and names used in resistance functions. Defaults
cover consistently named IMTs such as `PGA`, `SA(0.3)`, `SA(0.6)`, and `SA(1.0)`.

### `-u`, `--usgs-shakemap`

Interpret the ground-motion input as USGS ShakeMap HDF. The converted field is also written as a
neighbouring CSV.

### `-a`, `--use-avg-sa`

Only with `--usgs-shakemap`. Derives SA(1.5) and SA(2.0) using geometric means over interpolated
spectral subperiods.

### `-s`, `--spatialite-extension`

Path or loadable name for SpatiaLite. Default: `mod_spatialite`. Relevant only to database
exposure.

### `-d`, `--debug`

Enable verbose logging.

## Output

### CSV exposure

The output begins with comments recording command, hazard source, ground-motion file, exposure and
resistance source. The result table follows.

Loss commands retain exposure and interpolated intensity information and add `im_type`,
`im_value`, and `loss_value`. Damage adds probabilities or expected values for the model's
damage states.

```python
import pandas as pd

result = pd.read_csv("build/andorra_mw7_loss.csv", comment="#")
```

### Database exposure

The copied database receives calculation metadata and impact ratios. Relevant tables include
`AssessmentSource`, `ImpactRatio`, and existing exposure entity, asset and taxonomy tables.
The legacy database workflow is demonstrated in the
[tile example](legacy/example_tile/index.md).

## Validate before calculating

```bash
python utils/check_data_sources.py \
  --exposure path/to/exposure.csv \
  --ground-motion path/to/ground_motion.csv \
  --resistance path/to/vulnerability.xml \
  --taxonomy-map path/to/taxonomy_mapping.csv
```

For bundled inputs:

```bash
make check-data-sources
```

Validation confirms structural compatibility. It does not establish scientific suitability, local
calibration, valuation meaning, or completeness.

## Preprocessor

`utils/preprocessor.py` imports OpenQuake-style CSV exposure and optional building geometries
into SpatiaLite, or exports a database to CSV.

```bash
python utils/preprocessor.py --help
```

Import:

```bash
python utils/preprocessor.py import \
  --import-search-pattern 'path/to/exposure*.csv' \
  --exposure-database build/exposure.db \
  --building-geometries path/to/buildings.gpkg \
  --table-name buildings \
  --field-name-osm-id osm_id
```

Export:

```bash
python utils/preprocessor.py export \
  --exposure-database build/exposure.db \
  --export-filepath build/exposure.csv
```

Use `--overwrite` only when replacing the requested database is intentional. Historical examples
are under [`docs/legacy/example_preprocessor/`](legacy/example_preprocessor/index.md).

The Andorra SQLite database uses the newer exposure-share schema and is transformed by
`utils/prepare_country_scenario.py`; it is not produced by this legacy preprocessor.

## API

The FastAPI application in `losscalculator/api.py` supports scenario databases, damage reports
and mission-planning integration:

```bash
uvicorn losscalculator.api:app
```

Configuration includes:

- `HOSTNAME_SHAKEMAP` — ShakeMap service URL;
- `LOSSCALCULATOR_DATA` — calculator configuration and data directory;
- `GDE_DATABASE` — initial exposure database.

The API follows the database-oriented legacy workflow and is separate from the current city
examples. See [the legacy API example](legacy/api-use/index.md).

## Reproducibility checklist

For every published run, retain:

1. exact exposure, resistance, mapping and hazard files;
2. checksums and upstream source/version/licence records;
3. the complete command and calculator version;
4. assessment and hazard identifiers;
5. interpolation and intensity-mapping choices;
6. validation findings and reviewer decisions;
7. unambiguous value currency/year and population concept;
8. results and a small independently checkable summary.

The [Andorra reproduction guide](andorra/reproduction.md) implements this checklist.
