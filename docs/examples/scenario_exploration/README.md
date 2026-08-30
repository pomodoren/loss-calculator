# Scenario exploration

`scenario_exploration.ipynb` profiles the four `losscalculator` input sources —
exposure, vulnerability, ground motion and the taxonomy map — **before** a run,
and flags anything that looks wrong. It produces:

- a narrated walk-through of each source,
- the ten diagnostic panels from `utils/plot_scenario_sources.py`,
- a Leaflet/folium map (exposure, ground-motion fields, hull, epicentre, flagged
  points), and
- a **Findings** table graded CRITICAL / SERIOUS / CHECK / INFO.

The summary states the modelled structural value and its currency/valuation caveat, the people
allocated inside buildings at night, and the discrepancy from a dated external population
reference when `exposure_metadata.json` is present. Checks also cover invalid coordinates,
negative/non-finite values, empty asset joins, duplicate hazard sites, invalid intensity values,
taxonomy coverage, and malformed/non-monotonic vulnerability curves.

The vulnerability section annotates every function used by the exposure: its IMT, intensity
range, mean-loss-ratio range, and mapped building count. Mean loss ratio is an expected fraction
of structural value lost—not a collapse probability.

## OpenQuake hazard

OpenQuake Engine 3.26.2 is installed locally in the isolated `.venv-openquake/` environment.
Keeping it separate prevents its pinned scientific/geospatial dependencies from replacing the
calculator environment. Verify the executable and GSIM registry with:

```bash
make openquake-check
```

For a defensible scenario, generate ground-motion fields with
[OpenQuake scenario hazard](https://docs.openquake.org/oq-engine/latest/manual/user-guide/configuration-file/scenario-hazard-config.html)
and export `gmf_data` plus its `sitemesh` CSV. OpenQuake documents these as separate tables joined
by site id. Select one event and realization explicitly:

```bash
python earthquake-gen/import_gmf.py \
  --gmf path/to/gmf-data.csv \
  --sites path/to/sitemesh.csv \
  --event 0 \
  --realization 0 \
  --output build/openquake_ground_motion.csv
```

The converter joins site ids to WGS84 coordinates, preserves every `gmv_<IMT>` column, rejects
ambiguous exports and invalid values, and writes `openquake_ground_motion.metadata.json`. Point
the report and calculator at the converted CSV. OpenQuake scenario configuration still requires
an independently justified rupture, site model, GSIM/logic tree, truncation, correlation model,
and number of fields; this repository deliberately does not guess those scientific choices.

The bundled Andorra fields are OpenQuake median scenario fields. Their sidecars identify the
selected exports; `make andorra-openquake-hazard` regenerates all three without hard-coded
OpenQuake calculation IDs.

## Andorra DRM policy map

`andorra_mw8_drm.ipynb` turns the Mw 8 loss output and the detailed OSM-derived
occupancies retained in `entities.taxonomy.OCC` into a policy dashboard. It includes
loss-by-function charts and an interactive Folium map with independently toggleable
loss heat, spatially distributed hotspots, education, government, medical, lifeline,
industrial, responder and OSRM route layers.

Run all cells and share `build/andorra-mw8-drm-map.html`. Set `run_osrm = False` in
the parameters cell for an offline run. OSRM travel times are undamaged-road baselines,
not post-earthquake accessibility predictions.

## Interactive

Open the notebook, edit the `parameters` cell (or leave it on the bundled Andorra
scenario), and *Run All*. Extra dependencies:

```bash
pip install -r docs/examples/requirements.txt
```

## Headless report

From the repository root:

```bash
make scenario-report
```

writes `scenario_exploration.html` next to the notebook. Point it at other data
with `SCENARIO_REPORT_ARGS`:

```bash
make scenario-report SCENARIO_REPORT_ARGS="\
  --exposure path/to/exposure.csv \
  --ground-motion path/to/ground_motion_mw6.csv \
  --ground-motion path/to/ground_motion_mw7.csv \
  --vulnerability path/to/vulnerability_structural.xml \
  --taxonomy-map path/to/taxonomy_mapping.csv \
  --out build/my_scenario.html"
```

or call `utils/run_scenario_report.py` directly (same flags).

The generated HTML, the executed notebook and the `_panels/` scratch directory
are git-ignored; the `.ipynb` backbone is tracked.
