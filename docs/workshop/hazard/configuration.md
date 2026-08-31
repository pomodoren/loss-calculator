# Configure an earthquake scenario

Edit `earthquake-gen/scenarios.json`. The top-level key is the scenario slug used by commands and
output directories.

```json
{
  "example-city": {
    "name": "Example City",
    "center": [12.34, 45.67],
    "bounds": [12.10, 45.40, 12.60, 45.90],
    "grid": [9, 9],
    "gsim": "AkkarEtAlRjb2014",
    "vs30": 760,
    "fault": {
      "file": "faults/catalog-subset.geojson",
      "id_property": "catalog_id",
      "id": "FAULT-001"
    },
    "events": [
      {"id": "fault-mw7.0", "magnitude": 7.0, "use_fault": true}
    ]
  }
}
```

!!! info "Configure from the building exposure model"
    `bounds`, `grid`, and `intensity_measure_types` are not free choices. Take the extent and
    resolution from the footprint of the [building exposure model](../../getting-started.md#the-building-exposure-model-is-the-centre-of-a-calculation)
    the field will serve — enclose every building with interpolation padding, and sample the
    shaking gradient across the built-up area finely enough — and include every IMT the
    vulnerability functions for that model's building classes require. `center`, `gsim`, `vs30`,
    and the event mechanism describe the earthquake; the exposure describes what must be covered.

## Scenario fields

| Field | Meaning |
| --- | --- |
| `name` | Human-readable place/scenario name written into the OpenQuake description and metadata. |
| `center` | Nominal `[longitude, latitude]` and hypocentral horizontal position in WGS84 decimal degrees. |
| `bounds` | Hazard-grid `[west, south, east, north]` in WGS84. It must contain the full exposure plus suitable interpolation padding. |
| `grid` | Number of `[longitude, latitude]` nodes. `[9, 9]` produces 81 sites. Increase only after considering run cost and the spatial resolution justified by the model. |
| `gsim` | Exact OpenQuake ground-shaking intensity model class name. Verify it with `oq info gsims`. |
| `vs30` | Uniform inferred time-averaged shear-wave velocity in the upper 30 m, in m/s. The bundled value 760 represents a rock-like teaching assumption, not measured city conditions. |
| `z1pt4` | Optional uniform depth to the 1.4 km/s horizon in metres. The bundled Japanese GSIM requires it. |
| `rupture_scaling` | Optional Wells & Coppersmith surface-length relation: `generic` (default) or `reverse`. |
| `fault` | Optional GeoJSON fault reference: repository-relative `file`, unique `id_property`, and `id`. The selected geometry must be a LineString. |
| `events` | One or more rupture definitions generated on the same grid. |

## Event fields

| Field | Meaning |
| --- | --- |
| `id` | Filesystem-safe identifier used in filenames and output paths, for example `mw6.5`. It must be unique within the scenario. |
| `magnitude` | Moment magnitude Mw. Confirm it is within the selected GSIM's supported range. |
| `rake` | Fault rake in degrees: approximately `0` for strike-slip, `90` for reverse, and `-90` for normal motion. |
| `dip` | Fault-plane dip in degrees. The generator supports the OpenQuake simple-fault representation; the bundled strike-slip cases use 90° and reverse cases 45°. |
| `use_fault` | If true, load trace, dip, rake, and seismogenic depths from the scenario's `fault` feature. |
| `rupture_scaling` | Optional event-level scaling override used to clip the mapped trace to a magnitude-consistent length. |

The generator uses a 13.5 km hypocentral depth and a 2–25 km seismogenic layer. Surface length
comes from a Wells & Coppersmith (1994) relation. The trace is east-west and dipping traces receive
a fixed positional adjustment. These choices make the examples deterministic, but they do not
describe a particular mapped fault. For a fault-backed event, the generator instead selects the
configured feature, calculates a magnitude-scaled length, and clips a continuous section of that
trace around the vertex nearest `center`. It rejects a rupture longer than the available trace.

## Known-fault input and direction

Keep a small, exact GeoJSON subset in `earthquake-gen/faults/`, together with a `SOURCE.md` that
records the upstream URL, catalogue/version, retrieval date, licence, selection method, and
feature ID. Do not silently select whichever feature happens to be nearest at run time: proximity
does not prove that a fault controls the scenario.

OpenQuake simple-fault traces dip to the right of their ordered coordinates. If the catalogue does
not publish dip direction—as in the bundled Andorra feature—retaining its coordinate order is an
assumption, not observed direction. A reviewer should resolve the direction from a more complete
tectonic source before interpreting hanging-wall effects.

## Ground-motion settings

Every generated job currently requests PGA, SA(0.3), SA(0.6), and SA(1.0), with:

- OpenQuake `scenario` calculation mode;
- one ground-motion field;
- seed 42;
- truncation level 0, which produces a median field;
- no spatial correlation model;
- maximum distance 300 km.

The GSIM must support every requested IMT and all its site, rupture, and distance parameters.
OpenQuake validates this at run time. For example, the Japanese cases use
`MorikawaFujiwara2013Crustal` because the alternative PGA-only implementation initially tested
does not accept spectral acceleration.

## Review before generation

For a scientifically meaningful scenario, replace or justify:

1. the rupture source, surface, orientation, depth, magnitude, rake, and dip;
2. tectonic-region and GSIM selection, including epistemic alternatives;
3. the spatial Vs30 and basin-depth site model;
4. median-versus-stochastic fields, truncation, realizations, and correlation;
5. grid extent and resolution relative to the exposure;
6. all sources, versions, licences, checksums, and reviewer decisions.

Do not tune the earthquake parameters to obtain a preferred loss number.
