# Andorra structural-loss scenario

This example runs synthetic Mw 6.0, 7.0 and 8.0 earthquakes centered near Andorra
la Vella on the Andorra exposure extent and uses GEM's country-specific Andorra
structural vulnerability model.

The tracked ground-motion, mapping, and summary files are sufficient for the web
catalog and its tests. Large source/result files are intentionally excluded from git.

Each run produced 46,182 entity/function results against an exposed structural
value of 788,571,584.22:

| Scenario | Scenario structural loss | Portfolio loss ratio |
| --- | --- | --- |
| Mw 6.0 | 73,393,837.59 | 9.3072% |
| Mw 7.0 | 117,705,926.57 | 14.9265% |
| Mw 8.0 | 129,909,655.68 | 16.4740% |

Per-magnitude inputs and results are written to
`data/test-runs/web/andorra/outputs/` (`ground_motion_mw{6,7,8}.csv`,
`structural_loss_mw{6,7,8}.csv`), with the combined figures in
`outputs/reference_summary.txt`. These are illustrative synthetic scenarios, not
calibrated loss estimates.

Vulnerability source: [GEM Global Vulnerability Model — Andorra](https://github.com/gem/global_vulnerability_model/tree/main/Europe/Andorra),
CC BY-NC-SA 4.0. The bundled copy and its provenance are under
the tracked `data/` folder (`vulnerability_structural.xml` + `SOURCE.md`).

## Inspect the exposure dataset

`data/exposure.sqlite` is an exposure-share SQLite database for Andorra (`AND`)
with buildings, assets, taxonomies, source provenance, boundaries and GHSL
characteristics. It is git-ignored because of its size; drop it in place before
running the example. For a read-only inventory:

When supplied, the file can be inspected with any SQLite client. It is not needed
for the database-free scenario catalog.

## Scenario assumptions

This is a reproducible teaching fixture, not a hazard forecast or calibrated
engineering study:

- The events are synthetic Mw 6.0 / 7.0 / 8.0 earthquakes centered at
  (1.5218, 42.5078), Andorra la Vella, with an assumed 8 km effective depth.
- PGA and spectral acceleration come from a deterministic distance-decay function
  in the source workflow, not a peer-reviewed ground-motion model.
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
