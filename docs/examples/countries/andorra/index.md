# Andorra structural-loss scenario

This example runs synthetic Mw 6.0, 7.0 and 8.0 earthquakes centered near Andorra
la Vella on the Andorra exposure extent and uses GEM's country-specific Andorra
structural vulnerability model.

```bash
. .venv/bin/activate
make run-andorra-risk
```

Each run produced 46,182 entity/function results against an exposed structural
value of 788,571,584.22:

| Scenario | Scenario structural loss | Portfolio loss ratio |
| --- | --- | --- |
| Mw 6.0 | 73,393,837.59 | 9.3072% |
| Mw 7.0 | 117,705,926.57 | 14.9265% |
| Mw 8.0 | 129,909,655.68 | 16.4740% |

These are illustrative synthetic scenarios, not calibrated loss estimates.

Vulnerability source: [GEM Global Vulnerability Model — Andorra](https://github.com/gem/global_vulnerability_model/tree/main/Europe/Andorra),
CC BY-NC-SA 4.0. The bundled copy and its provenance are under
the tracked `data/` folder (`vulnerability_structural.xml` + `SOURCE.md`).

## What `make run-andorra-risk` does

`utils/run_country_examples.py` drives the whole pipeline for the three
magnitudes:

1. **Prepare** — `utils/prepare_country_scenario.py` reads `data/exposure.sqlite`
   and writes the calculator inputs to `outputs/`: `exposure.csv` (one row per
   entity/function), `taxonomy_mapping.csv` and `asset_vulnerability.csv` (the
   scored GEM-archetype mapping), and one deterministic synthetic
   `ground_motion_mw<m>.csv` per magnitude (a 9×9 PGA/SA grid decaying from the
   epicentre — not a calibrated GMPE).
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

## Scenario assumptions

This is a reproducible teaching scenario, not a hazard forecast or calibrated
engineering study (`utils/prepare_country_scenario.py` → `buildingloss` →
`utils/summarize_country_loss.py`):

- The events are synthetic Mw 6.0 / 7.0 / 8.0 earthquakes centered at
  (1.5218, 42.5078), Andorra la Vella, with an assumed 8 km effective depth.
- PGA and spectral acceleration come from a deterministic distance-decay function
  in `utils/prepare_country_scenario.py`, not a peer-reviewed ground-motion model.
  The per-type caps mean that on a small exposure extent the Mw 7 and Mw 8 fields
  can saturate to nearly the same values.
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

1. the synthetic field with a ShakeMap, physics-based scenario, or a suitable
   GMPE and site model;
2. the scored archetype mapping with one validated for this exact exposure
   release;
3. the interpretation and currency basis of `CST`;
4. model and exposure-inventory uncertainty.

The [tile example](../../example_tile/index.md) ships four mutually compatible
calculation inputs and remains the complete loss-calculation demonstration.
