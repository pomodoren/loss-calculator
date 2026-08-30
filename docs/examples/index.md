# Examples

The examples live inside the documentation tree so each workflow and its data stay together.
Every one is built around a **building exposure model** — the georeferenced, GEM-taxonomy
building inventory that Loss Calculator turns into damage and loss (see
[Getting started](../getting-started.md#the-building-exposure-model-is-the-centre-of-a-calculation)).
Hazard, vulnerability, and the taxonomy map are chosen to fit that inventory.

## Map of the examples

| Example | Building exposure | What it demonstrates |
| --- | --- | --- |
| [Andorra scenario](countries/andorra/index.md) | GDE exposure-share database for `AND` | The full chain: exposure-share → OpenQuake hazard → vulnerability assignment → structural loss, with a run registry and a release bundle. |
| [Reproduce the processing chain](countries/andorra/reproduction.md) | same | Rebuilding Andorra from source data with recorded hashes and the two-environment install. |
| Scenario exploration (below) | any | Profiling the four inputs *before* a run: diagnostic panels, a Leaflet map, and a graded findings table. |
| [Hazard generation](../earthquake-gen/index.md) | drives the grid extent | Turning a scenario definition into an OpenQuake median ground-motion field sized to an exposure footprint. |
| [Tile damage calculation](example_tile/index.md) | bundled tile + building exposure | A compact, complete four-input `damage` run — the reference demonstration. |
| [Exposure preprocessor](example_preprocessor/index.md) | — | Importing and exporting exposure-share databases. |
| [API example](api-use/index.md) | — | The HTTP scenario workflow. |

## Andorra structural-loss scenario

An illustrative OpenQuake country-scale run at **Mw 6.0, 7.0 and 8.0** centred near Andorra la
Vella on the Andorra exposure extent, using GEM's country-specific Andorra structural
vulnerability model. See [the scenario page](countries/andorra/index.md) for the assumptions, the
exposure dataset, the population comparison, and the reference loss table;
[Reproduce the processing chain](countries/andorra/reproduction.md) is the step-by-step runbook
with input hashes.

Layout under `countries/andorra/`:

- `data/` — the GEM vulnerability model (`vulnerability_structural.xml`) and its `SOURCE.md`; the
  source exposure-share database `exposure.sqlite` is git-ignored, drop it in place first.
- `outputs/` — one `ground_motion_mw<m>.csv` and `structural_loss_mw<m>.csv` per magnitude, plus
  `taxonomy_mapping.csv`, `asset_vulnerability.csv`, `exposure_metadata.json` and a combined
  `reference_summary.txt`. The bulky `exposure.csv` / `structural_loss_mw*.csv` are git-ignored
  and regenerated; the small CSVs and the summary are tracked as reference values.

Run it end to end:

```bash
. .venv/bin/activate
make run-andorra-risk
```

This drives `utils/run_country_examples.py`: `utils/prepare_country_scenario.py` aggregates the
exposure-share database to per-entity/function CSV inputs and scores each asset against the
available Andorra archetypes, `utils/check_data_sources.py` validates the sources, `main.py
buildingloss` computes the loss per magnitude, `utils/summarize_country_loss.py` refreshes
`outputs/reference_summary.txt`, `utils/scenario_registry.py` upserts the run registry, and
`utils/release_bundle.py` writes `dist/andorra-scenario.zip`.

### Run registry

Each run upserts one row per magnitude into `countries/registry/runs.csv` (annotations plus every
input/output path) and `countries/registry/results.csv` (the headline numbers, wide, for
comparison), joined on `run_id` = `andorra_mw<m>`. Both files are tracked; see
`countries/registry/README.md`. Rebuild them (and the release zip) from what is already on disk
with `make scenario-registry`.

### Release bundle

`make run-andorra-risk` (and `make andorra-release`) writes a self-contained
`dist/andorra-scenario.zip` — the calculator inputs, the outputs, this run's registry rows and a
`manifest.json` with a SHA-256 for every file — so the run can be reused elsewhere without the
multi-hundred-MB source `exposure.sqlite`.

## Explore the inputs before a run

`make check-data-sources` catches structural problems; these two tools show whether the numbers
make sense, organised around the building exposure model. Extra dependencies are in
`docs/examples/requirements.txt`.

### Diagnostic panels

`utils/plot_scenario_sources.py` renders ten comparison graphs of a scenario's exposure,
vulnerability and ground-motion inputs and prints a `PRE-FLIGHT FLAGS` summary — night-time
occupancy that looks like a total, taxonomy strings with no vulnerability function, a
ground-motion field that barely changes with magnitude, exposure that falls outside the hazard
hull, and so on. For the Andorra scenario already on disk:

```bash
make plot-andorra-sources          # PNGs to build/scenario-diagnostics/
```

Run it against other data directly; paths mirror `check_data_sources`, `--ground-motion` repeats
per magnitude, and `--strict` exits non-zero on a CRITICAL/SERIOUS flag.

### Notebook report

`scenario_exploration/scenario_exploration.ipynb` profiles the same four inputs as a narrated
document: a walk-through of each source, the diagnostic panels, an interactive Leaflet/folium map
(exposure entities by occupancy and value, the ground-motion fields, the convex hull, the
epicentre, and any flagged points), and a **Findings** table graded CRITICAL / SERIOUS / CHECK /
INFO. Open it and *Run All*, or export a shareable HTML report headless:

```bash
make scenario-report               # -> docs/examples/scenario_exploration/scenario_exploration.html
```

Point it at other data with `SCENARIO_REPORT_ARGS` (or call `utils/run_scenario_report.py`
directly):

```bash
make scenario-report SCENARIO_REPORT_ARGS="\
  --exposure path/to/exposure.csv \
  --ground-motion path/to/ground_motion_mw6.csv \
  --ground-motion path/to/ground_motion_mw7.csv \
  --vulnerability path/to/vulnerability_structural.xml \
  --taxonomy-map path/to/taxonomy_mapping.csv \
  --out build/my_scenario.html"
```

The checks live in `utils/scenario_report.py`; the `.ipynb` backbone is tracked, the exported
HTML and the `_panels/` scratch directory are git-ignored. See
`scenario_exploration/README.md` for the full list of checks and the OpenQuake hazard notes.

## Hazard generation

The Andorra ground-motion files are OpenQuake 3.26.2 median scenario fields, not a bundled
synthetic decay. They are produced by [Earthquake Gen](../earthquake-gen/index.md) from
`earthquake-gen/scenarios/andorra/` and published into the example:

```bash
make andorra-openquake-hazard      # regenerate the three fields and copy them into outputs/
make andorra-reproduce             # hazard + loss + registry + release bundle + report
```

`Earthquake Gen` also ships hazard-only cases with **no building exposure model yet** — Durrës
(Mw 6.4, the 2019 event mechanism), Hiroshima, Tokyo, and Istanbul. Their fields are generated
scenarios, not risk results, until a compatible exposure model, taxonomy mapping, and
vulnerability set are added. The grid extent for every case is chosen from the exposure (or
intended study-area) footprint.

## Baseline examples

- [Tile damage calculation](example_tile/index.md) ships four mutually compatible inputs and
  remains the complete loss-calculation demonstration.
- [Exposure preprocessor](example_preprocessor/index.md) demonstrates exposure import and export.
- [API example](api-use/index.md) demonstrates the HTTP scenario workflow.

For the fastest end-to-end CLI run, return to the repository root and use `make run`.
