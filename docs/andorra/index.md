# Andorra structural-loss scenario

This example runs illustrative OpenQuake Mw 6.0, 7.0 and 8.0 scenarios centred near Andorra
la Vella on the Andorra exposure extent and uses GEM's country-specific Andorra structural
vulnerability model.

```bash
. .venv/bin/activate
make run-andorra-risk
```

Each run produced 46,182 entity/function results against an exposed structural
value of 788,571,584.22:

| Scenario | Scenario structural loss | Portfolio loss ratio |
| --- | --- | --- |
| Mw 6.0 | 2,645,566.31 | 0.3355% |
| Mw 7.0 | 14,988,872.88 | 1.9008% |
| Mw 8.0 | 80,568,699.26 | 10.2170% |

These are illustrative OpenQuake scenarios, not calibrated loss estimates.

Vulnerability source: [GEM Global Vulnerability Model — Andorra](https://github.com/gem/global_vulnerability_model/tree/main/Europe/Andorra),
CC BY-NC-SA 4.0. The bundled copy and its provenance are under
the tracked `data/` folder (`vulnerability_structural.xml` + `SOURCE.md`).

## What `make run-andorra-risk` does

`utils/run_country_examples.py` drives the whole pipeline for the three
magnitudes:

1. **Prepare** — `utils/prepare_country_scenario.py` reads `data/exposure.sqlite`
   and writes the calculator inputs to `outputs/`: `exposure.csv` (one row per
   entity/function), `taxonomy_mapping.csv` and `asset_vulnerability.csv` (the
   scored GEM-archetype mapping). The current ground-motion files are converted OpenQuake median
   GMFs; the full reproduction command regenerates them first.
2. **Validate** — `utils/check_data_sources.py` checks the file types, CSV
   headers and exposure schema before each run.
3. **Compute** — `main.py buildingloss` runs once per magnitude and writes
   `outputs/structural_loss_mw<m>.csv` (per entity/function: interpolated
   intensity, loss ratio, structural value, loss).
4. **Summarise** — `utils/summarize_country_loss.py` refreshes the combined
   `outputs/reference_summary.txt` (the table above).
5. **Register** — `utils/scenario_registry.py` upserts one row per magnitude into
   `../registry/runs.csv` (annotations + every input/output path) and
   `../registry/results.csv` (the headline numbers), joined on
   `run_id` = `andorra_mw<m>`. See `../registry/README.md`.
6. **Bundle** — `utils/release_bundle.py` writes `dist/andorra-scenario.zip`: the
   calculator inputs, the outputs, this run's registry rows, and a
   `manifest.json` with a SHA-256 for every file. The source `exposure.sqlite`
   is *not* included. `make andorra-release` rebuilds just the zip;
   `make scenario-registry` rebuilds the registry and the zip from whatever is
   already on disk.

`outputs/exposure.csv` and `outputs/structural_loss_mw*.csv` are git-ignored and
regenerated; `ground_motion_mw*.csv`, `taxonomy_mapping.csv`,
`asset_vulnerability.csv` and `reference_summary.txt` are tracked as reference
values.

## Inspect the exposure dataset

`data/exposure.sqlite` is an exposure-share SQLite database for Andorra (`AND`)
with buildings, assets, taxonomies, source provenance, boundaries and GHSL
characteristics. It is git-ignored because of its size; drop it in place before
running the example. For a read-only inventory:

```bash
. .venv/bin/activate
make example-andorra
```

That opens the database read-only, runs SQLite's integrity check, identifies the
schema and prints entity/asset/taxonomy counts without modifying anything.

The generated calculator exposure contains 7,406 modelled buildings, a structural value of
788,571,584.22 in an unspecified currency/valuation basis, and 36,872 people allocated inside at
night. The dated comparison in `outputs/exposure_metadata.json` is Andorra's official estimated
resident population of 87,486 on 28 February 2025. The exposure is therefore 50,614 people lower
(-57.9%). This is a discrepancy to investigate—not a correction factor: OPN may represent a
different vintage, coverage, occupancy concept, or allocation method than the resident estimate.

## Scenario assumptions

This is a reproducible teaching scenario, not a hazard forecast or calibrated
engineering study (`utils/prepare_country_scenario.py` → `buildingloss` →
`utils/summarize_country_loss.py`):

- The events are hypothetical Mw 6.0 / 7.0 / 8.0 reverse ruptures centred at Andorra la Vella.
- PGA and spectral acceleration are OpenQuake 3.26.2 median fields using
  `KothaEtAl2020Site`, uniform inferred Vs30 760 m/s and the assumptions documented under
  `earthquake-gen/scenarios/andorra/`. Mw 8 is a stress test, not a validated local rupture.
- Structural value is the exposure database's `CST` attribute times the
  entity-asset count.
- The exposure-share taxonomy omits some attributes the vulnerability model
  needs, so each asset is scored against the available Andorra archetypes and the
  chosen mapping is written to `outputs/taxonomy_mapping.csv` and
  `outputs/asset_vulnerability.csv`.
- Monetary values keep the exposure model's original, unspecified currency and
  valuation basis.

The figures above are regression values for the example, not a claim about the
consequences of a real Andorran earthquake. Do not use them for emergency
planning, insurance pricing, or financial decisions.

## Moving toward a calibrated analysis

A decision-grade Andorra loss calculation should replace or review:

1. the illustrative uniform-site OpenQuake field with a locally reviewed rupture,
   GMPE logic tree and measured or inferred spatial site model;
2. the scored archetype mapping with one validated for this exact exposure
   release;
3. the interpretation and currency basis of `CST`;
4. model and exposure-inventory uncertainty.

The preferred hazard path is an OpenQuake `scenario` calculation. Export `gmf_data` and
`sitemesh`, then use `earthquake-gen/import_gmf.py` to select one event/realization and produce
the calculator CSV plus provenance sidecar. See the scenario-exploration README for the command.

The [tile example](../legacy/example_tile/index.md) ships four mutually compatible
calculation inputs and remains the complete loss-calculation demonstration.
