# Earthquake Gen

## Reproducible examples

The four examples use the same 9 × 9 site-grid format and expose their OpenQuake configuration,
ground-motion field, intensity measures and reproduction command:

| Example | Event | Ground-motion model | Exploration |
| --- | --- | --- | --- |
| Andorra | Mw 6, 7 and 8 | KothaEtAl2020Site | [`andorra_hazard.ipynb`](andorra_hazard.ipynb) |
| Tokyo | Mw 7.3 | MorikawaFujiwara2013Crustal | [`tokyo_hazard.ipynb`](tokyo_hazard.ipynb) |
| Hiroshima | Mw 6.5 | MorikawaFujiwara2013Crustal | [`hiroshima_hazard.ipynb`](hiroshima_hazard.ipynb) |
| Istanbul | Mw 7.2 | AkkarEtAlRjb2014 | [`istanbul_hazard.ipynb`](istanbul_hazard.ipynb) |

These are illustrative median scenario fields. The presence of reproducible data does not make the
rupture or model choices locally validated. Andorra currently continues through exposure,
vulnerability and risk; the other three examples stop at hazard until compatible downstream models
are added.

Earthquake Gen is the repository's OpenQuake-based hazard generator. It turns a compact scenario
definition into reviewable OpenQuake site, rupture, and job files; runs the engine; and converts
the exported ground-motion field into the CSV format consumed by Loss Calculator.

```text
scenarios.json
      ↓
sites.csv + rupture.xml + job.ini
      ↓
OpenQuake scenario calculation
      ↓
gmf-data.csv + sitemesh.csv
      ↓
ground_motion_<event>.csv + metadata.json
      ↓
Loss Calculator exposure + vulnerability + loss
```

The implementation lives in the top-level `earthquake-gen/` directory so hazard generation is
separate from the country exposure and loss examples.

## Why this matters for building exposure

A ground-motion field is not an end product. It exists to be intersected with a **building
exposure model** — the georeferenced, GEM-taxonomy-classified building inventory that Loss
Calculator turns into damage, structural loss, and fatalities (see
[Getting started](../../getting-started.md#the-building-exposure-model-is-the-centre-of-a-calculation)
and [Exposure](../exposure/index.md)). Every scenario choice here is therefore driven by
that inventory:

- **Grid extent (`bounds`) and resolution (`grid`)** come from the exposure footprint. The grid
  must enclose every building the model places, with padding so no asset needs extrapolation, and
  it must be dense enough to resolve the shaking gradient across the built-up area.
- **Intensity measure types** (PGA, SA(0.3), SA(0.6), SA(1.0)) must include those the
  vulnerability or fragility functions for the exposed building classes require. A field is
  unusable for a building class whose function asks for an IMT the field lacks.
- **Rupture, GSIM, and site model** set the shaking level each building experiences; the building
  taxonomy and its assigned vulnerability function set how much of the building's value that
  shaking removes.

Only **Andorra** is wired to a building exposure model (a GDE exposure-share database for `AND`,
published to the [Andorra loss example](../../andorra/index.md)). Durrës,
Hiroshima, Tokyo, and Istanbul currently produce hazard fields only, pending a compatible
building exposure model, taxonomy mapping, and vulnerability set for each.

!!! warning "Illustrative scenarios"
    The bundled cases are hypothetical stress tests. They are not historical-event
    reconstructions, forecasts, code-compliant hazard studies, or decision-grade inputs. They
    deliberately use simplified ruptures, uniform site properties, one median field, and no
    spatial correlation.

## Included cases

| Scenario | Event | Mechanism | Ground-shaking model | Building exposure |
| --- | --- | --- | --- | --- |
| Andorra | Mw 6, 7, and 8 | reverse | `KothaEtAl2020Site` | GDE exposure-share (`AND`) |
| Durrës | Mw 6.4 | reverse | `KothaEtAl2020Site` | none yet |
| Hiroshima | Mw 6.5 | vertical strike-slip | `MorikawaFujiwara2013Crustal` | none yet |
| Tokyo | Mw 7.3 | reverse | `MorikawaFujiwara2013Crustal` | none yet |
| Istanbul | Mw 7.2 | vertical strike-slip | `AkkarEtAlRjb2014` | none yet |

Each case currently uses 81 sites on a 9×9 WGS84 grid. Andorra's scenarios feed the complete
building-exposure-to-loss example. The other cities currently produce hazard fields only; they
need a compatible building exposure model, taxonomy mapping, and vulnerability functions before a
loss analysis can be run.

## Components

- `earthquake-gen/scenarios.json` is the human-edited source configuration.
- `earthquake-gen/generate.py` produces deterministic OpenQuake inputs.
- `earthquake-gen/run.py` runs configured cases, discovers OpenQuake's calculation-numbered
  exports, converts them, and records scenario metadata.
- `earthquake-gen/import_gmf.py` converts an external OpenQuake GMF/site-mesh pair independently.
- `earthquake-gen/scenarios/<slug>/` contains generated inputs that should be reviewed before a
  run.
- `earthquake-gen/outputs/<slug>/` contains converted fields and sidecars. It is git-ignored.

Continue with [scenario configuration](configuration.md), then follow the
[generation and integration workflow](workflow.md).
