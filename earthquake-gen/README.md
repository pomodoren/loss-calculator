# Earthquake scenario generator

This is the standalone OpenQuake hazard side of the examples. It creates illustrative median
ground-motion fields for Andorra, Durrës, Hiroshima, Tokyo, and Istanbul. The loss calculator consumes
the CSVs but does not own the rupture or ground-motion configuration.

Each field exists to be intersected with a **building exposure model** (a GEM-taxonomy building
inventory with replacement costs and occupants; see `docs/getting-started.md`). The grid `bounds`
and `grid` in `scenarios.json` must be taken from that exposure's footprint, and the requested
IMTs must cover those the vulnerability functions for its building classes need. Only Andorra is
currently wired to a building exposure model; the other cases are hazard-only.

These are hypothetical stress tests, not historical-event reconstructions or decision-grade
hazard models. Most use a city-centre hypocentre and generic geometry. Andorra additionally has a
`fault-mw7` event derived from a mapped GEM Global Active Faults Database trace. Every case still
uses uniform inferred Vs30 and requires expert review for real-world use.

## Configuration

Edit `scenarios.json`. Each case declares its centre, WGS84 grid, Vs30, GSIM, and events:

| Scenario | Event | Mechanism | GSIM |
| --- | --- | --- | --- |
| Andorra | Mw 6, 7, 8 generic; mapped-fault Mw 7 | reverse / normal | `KothaEtAl2020Site` |
| Durrës | Mw 6.4 | reverse | `KothaEtAl2020Site` |
| Hiroshima | Mw 6.5 | vertical strike-slip | `MorikawaFujiwara2013Crustal` |
| Tokyo | Mw 7.3 | reverse | `MorikawaFujiwara2013Crustal` |
| Istanbul | Mw 7.2 | vertical strike-slip | `AkkarEtAlRjb2014` |

The Japanese GSIM is regionally compatible with Japanese active crust and uses an explicitly
assumed uniform `z1pt4 = 250 m` basin depth; the Istanbul model covers
active shallow crust in Europe and the Middle East. This is a starting assumption, not a
site-specific model-selection study.

## Prepare and run

From the repository root:

```bash
python earthquake-gen/generate.py all
make openquake-check
make earthquake-generate
```

Or select cases:

```bash
python earthquake-gen/run.py hiroshima tokyo istanbul --oq .venv-openquake/bin/oq
python earthquake-gen/run.py andorra --event fault-mw7 --oq .venv-openquake/bin/oq
```

The Andorra subset and its provenance are in `faults/`. The selected SHARE feature is clipped to
the magnitude-scaled rupture length around Andorra; its dip, rake, and seismogenic depths are read
from the feature. Because that feature has no dip-direction attribute, coordinate order is retained
and OpenQuake's right-hand-side convention is an explicit modelling assumption.

Reviewable inputs live in `scenarios/<slug>/`. Converted fields and provenance sidecars go to
`outputs/<slug>/`; raw exports go under each scenario's `exports/`. Outputs and raw exports are
git-ignored reproducible products. OpenQuake calculation IDs are discovered automatically.
Each invocation also uses a fresh database below `.openquake/` so an interrupted calculation
cannot strand later runs behind a stale queued job.

`make andorra-openquake-hazard` runs Andorra and publishes its fields to the existing loss
example at `docs/examples/countries/andorra/outputs/`.

## Scientific review checklist

1. Replace the centre and generic rupture length with a cited rupture surface.
2. Verify tectonic region, mechanism, magnitude range, and distances against the GSIM.
3. Replace uniform Vs30 760 m/s and Japanese z1.4 with spatial site and basin models.
4. Configure variability, truncation, realizations, and spatial correlation deliberately.
5. Ensure the grid covers the complete exposure with suitable padding and resolution.
6. Archive the engine version, inputs, exports, converted fields, and review decision.
