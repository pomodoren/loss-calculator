# Country scenario run registry

`utils/run_country_examples.py` upserts two flat CSV files here after every run so
the bundled scenarios stay comparable without opening the large result CSVs. Both
files carry one row per `(scenario, magnitude)` and join on
`run_id` = `"<slug>_mw<magnitude>"` (e.g. `andorra_mw6`). Re-running one country
rewrites only its rows.

## `runs.csv` — what went in and what came out

| column | meaning |
| --- | --- |
| `run_id` | `"<slug>_mw<magnitude>"`, the join key |
| `created_at` | UTC ISO-8601 timestamp of the run |
| `slug`, `iso3`, `country` | scenario identity and ISO 3166-1 alpha-3 code |
| `command` | calculator sub-command (`buildingloss`) |
| `magnitude` | moment magnitude |
| `epicenter_lon`, `epicenter_lat` | epicentre used for the synthetic field |
| `epicenter_basis` | `explicit` or `exposure-bbox-centre` |
| `interpolation` | ground-motion interpolation method |
| `assessment_source`, `hazard_source` | the calculator's `-S` / `-z` labels |
| `calculator_version` | installed `losscalculator` version |
| `*_input` | repo-relative paths to exposure, ground motion, vulnerability model, taxonomy map, asset-vulnerability map |
| `result_output`, `summary_output` | repo-relative paths to the result CSV and combined summary |
| `notes` | free-text scenario note |

## `results.csv` — headline numbers for comparison

| column | meaning |
| --- | --- |
| `run_id`, `slug`, `iso3`, `country`, `magnitude` | run identity (denormalised so this file stands alone) |
| `entity_function_results` | number of entity/function rows in the result |
| `exposed_structural_value` | Σ structural value in scope |
| `scenario_structural_loss` | Σ modelled structural loss |
| `portfolio_loss_ratio` | `scenario_structural_loss / exposed_structural_value` |
| `loss_ratio_pct` | the same ratio as a percentage |
| `currency` | `unspecified` — the exposure model's own, unstated basis |

The `*_input` / `*_output` files these rows point at (`exposure.csv`,
`structural_loss_mw*.csv`) are git-ignored and regenerated; these two index files
are tracked. Rebuild them from outputs already on disk with:

```bash
python utils/run_country_examples.py all --from-existing
```
