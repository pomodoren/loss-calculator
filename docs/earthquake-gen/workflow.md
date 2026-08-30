# Generate and use ground-motion fields

Run commands from the Loss Calculator repository root.

!!! info "The building exposure model is the important factor"
    You generate a field for a specific
    [building exposure model](../getting-started.md#the-building-exposure-model-is-the-centre-of-a-calculation) —
    the georeferenced, GEM-taxonomy building inventory the loss calculation consumes. Before
    generating, know its bounding box and which intensity measure types the vulnerability
    functions for its building classes require; those fix `bounds`, `grid`, and
    `intensity_measure_types` in `scenarios.json`. A field that does not enclose every building,
    or omits an IMT a class needs, is unusable no matter how cleanly OpenQuake runs. Where no
    exposure model exists yet (every case except Andorra), size the grid to the intended study
    area and treat the output as a hazard field only.

## Install and verify OpenQuake

OpenQuake has its own pinned scientific/geospatial dependencies, so keep it separate from the
Loss Calculator environment. The complete pinned installation commands are in the
[Andorra reproduction runbook](../examples/countries/andorra/reproduction.md#install-the-two-environments).

Verify the installed executable and GSIM registry:

```bash
make openquake-check
```

The default executable is `.venv-openquake/bin/oq`. Override it when necessary:

```bash
make openquake-check OPENQUAKE=/opt/openquake/bin/oq
```

## Prepare inputs for review

Generate all configured inputs without running OpenQuake:

```bash
make earthquake-prepare
```

Or prepare selected cases:

```bash
python earthquake-gen/generate.py hiroshima tokyo istanbul
```

Inspect these files before calculation:

```text
earthquake-gen/scenarios/<slug>/sites.csv
earthquake-gen/scenarios/<slug>/job_<event>.ini
earthquake-gen/scenarios/<slug>/rupture_<event>.xml
```

The first check is the grid against the building exposure model: plot `sites.csv` over the
exposure footprint and confirm every building falls inside with interpolation padding on all
sides, and that `job_<event>.ini` requests every IMT the exposed classes' vulnerability functions
need. Then review the rupture and site assumptions.

Rerunning preparation replaces these derived files from `scenarios.json`. Put scientific changes
in the JSON or extend the generator; do not rely on hand edits that the next preparation loses.

## Run OpenQuake and convert results

Run every configured scenario:

```bash
make earthquake-generate
```

Run selected scenarios:

```bash
python earthquake-gen/run.py hiroshima tokyo istanbul \
  --oq .venv-openquake/bin/oq
```

Useful overrides:

```bash
python earthquake-gen/run.py tokyo \
  --oq /opt/openquake/bin/oq \
  --workspace /data/openquake-work \
  --output /data/generated-hazard
```

The runner performs the following chain:

1. regenerates the selected job, rupture, and site files;
2. creates a fresh OpenQuake calculation database for the invocation, avoiding stale interrupted
   jobs;
3. runs each event and explicitly requests CSV exports;
4. identifies the single newly created `gmf-data_*.csv` and `sitemesh_*.csv` pair without assuming
   OpenQuake's calculation ID;
5. joins coordinates by site ID and rejects missing sites, ambiguous events/realizations,
   non-finite intensities, and negative intensities;
6. writes Loss Calculator CSV and JSON provenance metadata.

OpenQuake uses local worker sockets. Environments that prohibit local socket binding must allow
that operation or run OpenQuake outside that sandbox.

## Outputs

Default converted outputs are:

```text
earthquake-gen/outputs/<slug>/ground_motion_<event>.csv
earthquake-gen/outputs/<slug>/ground_motion_<event>.metadata.json
```

The CSV has WGS84 coordinates followed by OpenQuake intensity columns:

```csv
lon,lat,gmv_PGA,gmv_SA(0.3),gmv_SA(0.6),gmv_SA(1.0)
```

The sidecar records the raw export paths, selected event/realization, site count, scenario name,
magnitude, rake, dip, nominal centre, GSIM, Vs30, optional z1.4, and source configuration. Archive
the sidecar with the field.

Raw CSV exports remain under `earthquake-gen/scenarios/<slug>/exports/<event>/`. Raw exports and
converted outputs are git-ignored build products; archive them externally when a calculation must
be reproduced exactly.

## Import an existing OpenQuake export

The converter can be used independently:

```bash
python earthquake-gen/import_gmf.py \
  --gmf path/to/gmf-data_42.csv \
  --sites path/to/sitemesh_42.csv \
  --event 0 \
  --realization 0 \
  --output build/ground_motion.csv
```

Omit `--event` or `--realization` only when the export contains exactly one value for that field.
Ambiguous selection fails rather than choosing silently.

## Feed a field into Loss Calculator

A generated field is inert on its own. It becomes a loss estimate only when paired with a
**building exposure model** — a georeferenced, GEM-taxonomy-classified building inventory with
replacement costs and occupant counts (see
[Getting started](../getting-started.md#the-building-exposure-model-is-the-centre-of-a-calculation)).
Confirm the field fits that inventory:

- the ground-motion grid encloses every exposed building, with interpolation padding;
- its IMTs include those the vulnerability functions for the exposure's building classes require;
- every exposure taxonomy string maps to one of those functions.

Validate all sources before calculating:

```bash
python utils/check_data_sources.py \
  --exposure path/to/exposure.csv \
  --ground-motion earthquake-gen/outputs/tokyo/ground_motion_mw7.3.csv \
  --resistance path/to/vulnerability_structural.xml \
  --taxonomy-map path/to/taxonomy_mapping.csv
```

Then pass the field to `main.py buildingloss` with the matching building exposure model,
vulnerability functions, and taxonomy mapping. Hazard generation alone is insufficient for loss:
every exposed building must be mapped to a compatible vulnerability function and carry a
meaningful structural value.

For the integrated Andorra example, publishing and loss calculation are automated:

```bash
make andorra-openquake-hazard
make run-andorra-risk
```

Or reproduce hazard, loss, registry, release bundle, and review report together:

```bash
make andorra-reproduce
```

Durrës, Hiroshima, Tokyo, and Istanbul do not yet have a bundled building exposure model or
vulnerability pipeline. Their current outputs should therefore be described as generated hazard
scenarios, not risk results.
