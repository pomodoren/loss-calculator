# Examples

The examples live inside the documentation tree so each workflow and its data stay together.

## Andorra structural-loss scenario

A synthetic country-scale run at **Mw 6.0, 7.0 and 8.0** against GEM's Andorra
structural vulnerability model. See [the scenario page](countries/andorra/index.md)
for the assumptions, the exposure dataset, and how to read the results.

Layout under `countries/andorra/`:

- `data/` — the GEM vulnerability model (`vulnerability_structural.xml`) and its
  `SOURCE.md`; the source `exposure.sqlite` is git-ignored, drop it in place first.
- `outputs/` — one `ground_motion_mw<m>.csv` and `structural_loss_mw<m>.csv` per
  magnitude, plus `taxonomy_mapping.csv`, `asset_vulnerability.csv` and a combined
  `reference_summary.txt`. The bulky `exposure.csv` / `structural_loss_mw*.csv`
  are git-ignored and regenerated; the small CSVs and the summary are tracked.

Run it end to end:

```bash
. .venv/bin/activate
make run-andorra-risk
```

This drives the pipeline in `utils/run_country_examples.py`:
`utils/prepare_country_scenario.py` builds the CSV inputs and a deterministic
synthetic ground-motion field per magnitude, `main.py buildingloss` computes the
loss, `utils/summarize_country_loss.py` refreshes `outputs/reference_summary.txt`,
`utils/scenario_registry.py` upserts the run registry, and
`utils/release_bundle.py` writes `dist/andorra-scenario.zip`.

### Run registry

Each run upserts one row per magnitude into `countries/registry/runs.csv`
(annotations plus every input/output path) and `countries/registry/results.csv`
(the headline numbers, wide, for comparison), joined on `run_id` =
`"andorra_mw<m>"`. Both files are tracked; see `countries/registry/README.md`.
Rebuild them (and the release zip) from what is already on disk with
`make scenario-registry`.

### Release bundle

`make run-andorra-risk` (and `make andorra-release`) writes a self-contained
`dist/andorra-scenario.zip` — the calculator inputs, the outputs, this run's
registry rows and a `manifest.json` with a SHA-256 for every file — so the run
can be reused elsewhere without the multi-hundred-MB source `exposure.sqlite`.

## Other examples

- [Tile damage calculation](example_tile/index.md) preprocesses tile and building exposure, then runs a damage assessment.
- [Exposure preprocessor](example_preprocessor/index.md) demonstrates exposure import and export.
- [API example](api-use/index.md) demonstrates the HTTP scenario workflow.

For the fastest end-to-end CLI run, return to the repository root and use `make run`.
