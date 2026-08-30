# Deferred flood-risk plan

!!! note "Status: specification only"

    Flood risk is not implemented. This page records a proposed baseline and synthetic Andorra
    stress-test design for later work. It does not describe a currently supported assessment type.

## Objective

Add river-flood loss estimates without making a hydraulic flood model part of the calculation
pipeline. The first version should consume existing return-period water-depth rasters, sample the
depth at exposed assets, transform the depth for an optional stress-test scenario, and apply
depth-damage functions.

The design should preserve the current separation between exposure, hazard, vulnerability and
loss calculation. Existing earthquake behavior and outputs must not change when flood assessment
is disabled.

## Initial scope

The baseline should cover:

- river flooding represented by precomputed water-depth rasters;
- one or more return periods, with 100 years as the initial demonstration;
- point sampling at an asset centroid or another documented representative point;
- configurable, occupancy-specific depth-damage curves;
- per-asset flood depth, damage ratio and monetary loss;
- a synthetic Andorra scenario that increases depth only inside an eligible flood corridor; and
- expected annual loss when a sufficiently ordered set of return-period maps is available.

The first version should not attempt to model rainfall-runoff processes, channel hydraulics,
culverts, debris flows, defence failure, surface-water drainage, coastal flooding, or dependencies
between earthquake and flood events.

## Proposed baseline data

Use the European Commission Joint Research Centre (JRC) Global River Flood Hazard Maps as the
initial hazard source. They provide GeoTIFF water-depth rasters in metres for return periods from
10 to 500 years:

<https://data.jrc.ec.europa.eu/dataset/jrc-floods-floodmapgl_rp50y-tif>

The maps are suitable for a portfolio-level prototype, not a local engineering assessment. The
source states that basins smaller than 500 km² are excluded. This is material for Andorra: missing
or zero raster values near small mountain streams must not automatically be interpreted as zero
flood risk.

Potential supplementary sources are:

- IDE Andorra OGC services for waterways, terrain and land cover:
  <https://www.cartografia.ad/serveis-ogc>
- Andorra Recerca + Innovació's historical natural-hazard records for validation:
  <https://www.ari.ad/projectes/base-dades-riscos-naturals>
- Spanish MITECO return-period flood services for comparison downstream of Andorra:
  <https://www.miteco.gob.es/es/cartografia-y-sig/ide/directorio_datos_servicios/agua.html>

Every downloaded raster or vector layer should have a provenance sidecar recording its source
URL, dataset version or publication date, download time, license or reuse terms, checksum,
coordinate reference system, units, no-data value, and return period.

## Processing boundary

The proposed flow is:

```text
return-period depth raster + asset coordinates + optional river corridor
                              |
                              v
                    flood hazard adapter
                              |
                              v
              asset-level baseline/scenario depth
                              |
                              v
                    depth-damage function
                              |
                              v
              asset flood loss and portfolio summary
```

Raster download, cropping, reprojection and sampling belong in a preprocessing adapter. The loss
calculator should receive asset-level intensities rather than become responsible for general GIS
processing.

### Hazard adapter output

The adapter should produce a long-form table with at least:

| Field | Type | Meaning |
| --- | --- | --- |
| `asset_id` | string | Stable identifier joining the exposure input |
| `event_id` | string | Stable scenario/return-period identifier |
| `peril` | string | Constant value `flood` |
| `return_period_years` | number | Return period of the source raster |
| `baseline_depth_m` | number | Sampled non-negative water depth |
| `scenario_depth_m` | number | Depth after the configured scenario transform |
| `coverage_status` | string | `covered`, `outside_coverage`, `nodata`, or `assumed_dry` |
| `hazard_source` | string | Stable source and version identifier |

No-data and out-of-coverage cells must remain distinguishable from valid zero-depth cells.
Duplicate `asset_id`/`event_id` rows, negative depths, non-finite values and undocumented units
should fail validation.

### Vulnerability input

Depth-damage curves should be represented as monotonic piecewise-linear functions:

| Field | Meaning |
| --- | --- |
| `vulnerability_id` | Curve identifier mapped from the exposure taxonomy or occupancy |
| `depth_m` | Effective inundation depth in metres |
| `mean_damage_ratio` | Fraction of exposed value damaged, constrained to `[0, 1]` |

Curves must start at a documented threshold, have strictly increasing depths, and have
non-decreasing damage ratios unless a reviewed source explicitly requires otherwise. Their source,
asset-value basis and applicable building classes must be recorded. A default curve may be used
for exploration only and must be identified as an assumption in outputs.

If floor height is available, effective depth is:

\[
d_{effective} = \max(0, d_{scenario} - h_{floor}).
\]

If it is unavailable, the configured default floor height and its provenance must be included in
scenario metadata.

## Synthetic Andorra scenario

The stress test should modify flood depth, not the raster return period:

\[
d_{scenario} = d_{baseline} m + \Delta d,
\]

where \(m\) is a non-negative depth multiplier and \(\Delta d\) is a non-negative increment in
metres. The transform applies only to eligible cells or assets. Multiplying a zero depth remains
zero; an increment may introduce inundation only inside an explicitly defined river-corridor mask.

An initial configuration could be:

```yaml
flood:
  enabled: true
  hazard_source: jrc_global_river_flood
  return_period_years: 100
  scenario:
    id: andorra_severe
    depth_multiplier: 1.35
    depth_increment_m: 0.30
    river_buffer_m: 100
    expansion_policy: river_corridor_only
  vulnerability:
    curve_set: documented_default
    default_floor_height_m: 0.0
```

Candidate exploratory presets are:

| Scenario | Multiplier | Increment | River buffer |
| --- | ---: | ---: | ---: |
| Baseline | 1.00 | 0.00 m | none |
| Moderate | 1.15 | 0.10 m | 50 m |
| Severe | 1.35 | 0.30 m | 100 m |
| Extreme | 1.60 | 0.50 m | 200 m |

These values are illustrative stress-test parameters, not climate projections or calibrated flood
levels. Outputs must label them accordingly. Assets outside the raster coverage but inside the
river corridor should be flagged for review; synthetic increments must not silently turn unknown
coverage into a scientific hazard estimate.

## Loss and risk outputs

For each asset, interpolate the vulnerability curve at effective depth and calculate:

\[
L = V \times MDR(d_{effective}),
\]

where \(V\) is the exposed replacement value and \(MDR\) is the mean damage ratio. Preserve at
least `baseline_depth_m`, `scenario_depth_m`, `effective_depth_m`, `vulnerability_id`,
`mean_damage_ratio`, `exposed_value`, `flood_loss`, `coverage_status` and provenance in the result.

Keep `flood_loss` separate from existing earthquake loss. A deterministic report may show their
arithmetic sum as a stress-test total, but it must not imply that the earthquake and flood occur
together unless a compound scenario explicitly defines that assumption.

When several return periods are available, expected annual loss should be obtained by integrating
the loss-exceedance curve over annual exceedance probability \(p = 1/T\). It must not be calculated
by summing `loss / return_period`. The implementation must document endpoint assumptions and test
ordering, interpolation and integration against a small analytical example.

## Validation and acceptance criteria

Before this feature is considered implemented, it should demonstrate that:

1. disabling flood produces byte-for-byte equivalent existing scenario results where practical;
2. raster CRS, units, no-data handling and return-period metadata are validated;
3. valid zero depth is distinguishable from missing coverage throughout the pipeline;
4. the baseline scenario preserves sampled depths exactly;
5. scenario transforms affect only eligible assets and reproduce configured boundary cases;
6. damage ratios remain within `[0, 1]` and losses within `[0, exposed_value]`;
7. asset and portfolio totals reconcile;
8. annualized loss integration has unit and regression tests; and
9. maps and summaries visibly distinguish modeled inundation, assumed-dry areas and missing
   coverage.

The Andorra example should also report the percentage of assets and exposed value in each coverage
status. A high missing-coverage share should block interpretation of the result as a national flood
risk estimate, though the synthetic scenario may still be retained as a clearly labelled teaching
or stress-test example.

## Deferred implementation sequence

1. Confirm JRC raster coverage over the Andorra exposure and record licensing/provenance.
2. Define the hazard-adapter and vulnerability schemas in the project's normal validation layer.
3. Add deterministic raster sampling and coverage-status reporting.
4. Add sourced depth-damage curves and asset-class mapping.
5. Add the configurable synthetic scenario transform and river-corridor mask.
6. Add per-asset and portfolio flood-loss outputs without changing existing earthquake outputs.
7. Add return-period integration for expected annual loss.
8. Validate against historical observations or a locally reviewed flood study before presenting
   results as more than an exploratory stress test.

