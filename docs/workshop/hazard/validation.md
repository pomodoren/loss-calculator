# Validate an earthquake scenario

Validation asks three separate questions:

1. **Computational:** are the files complete, parseable, finite, and mutually compatible?
2. **Behavioral:** does the model respond sensibly to distance, period, magnitude, and site terms?
3. **Scientific:** are the rupture, GSIM, site model, and uncertainty choices defensible for the
   intended use?

Passing the first two does not prove the third. Record the reviewer, date, code revision, input
hashes, findings, and decision for every scenario release.

!!! info "The important factor: fitness for the building exposure model"
    A field can be computationally clean, behave sensibly, and rest on defensible science and
    still be unusable for loss. The scenario exists to be intersected with a
    [building exposure model](../../getting-started.md#the-building-exposure-model-is-the-centre-of-a-calculation),
    so validate it against that inventory, not only in isolation:

    - **Coverage.** Overlay `sites.csv` on the building footprint. Every building must fall
      inside the grid's convex hull with interpolation padding on every side — assets outside the
      hull are silently dropped from the loss calculation.
    - **Resolution.** The grid spacing must resolve the shaking gradient across the built-up
      area, especially near the rupture where losses concentrate.
    - **Intensity measure types.** Every IMT a vulnerability function for an exposed building
      class requires must be present, with an intensity range that overlaps the field.

    Andorra is the only bundled case with an exposure model to check against; for the others,
    perform this step when an exposure model is added.

## Generate the diagnostic figures

After generating one or more configured fields:

```bash
make earthquake-generate
make earthquake-validate-plots
```

The plotting command reads the converted fields under `earthquake-gen/outputs/` and writes the
six figures below. It uses Andorra Mw 7 as the representative Andorra field and the single event
configured for each other case. Configured scenarios without generated outputs are reported and
skipped; the command fails only when no scenario outputs are available.

This exploratory data analysis (EDA) is comparative. It is intended to reveal structure,
outliers, unexpected uniformity, and model differences before formal acceptance checks are
applied. The scenarios have different magnitudes, GSIMs, grids, and regional settings, so their
raw values are not a controlled ranking of city hazard.

## What the current EDA reveals

The regenerated representative PGA fields have the following descriptive statistics:

| Scenario | Event | Minimum | Median | Mean | Maximum | Standard deviation | Unique values |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Andorra | Mw 7 | 0.1922 | 0.2598 | 0.2495 | 0.2598 | 0.0216 | 28/81 |
| Hiroshima | Mw 6.5 | 0.2071 | 0.3080 | 0.3026 | 0.4528 | 0.0742 | 81/81 |
| Tokyo | Mw 7.3 | 0.2869 | 0.4065 | 0.4149 | 0.5383 | 0.0821 | 81/81 |
| Istanbul | Mw 7.2 | 0.0940 | 0.1808 | 0.2252 | 0.4873 | 0.1261 | 81/81 |

Immediate questions raised by—not answered by—this table:

- Andorra has only 28 distinct PGA values across 81 nodes, and its median, upper quartile, 95th
  percentile, and maximum are the same. The spatial map and raw export should be checked for a
  broad near-fault plateau, precision/rounding, or another saturation mechanism.
- Istanbul has the largest coefficient of spatial variation and a mean well above its median,
  consistent with a strongly right-skewed field containing a smaller high-shaking area.
- Tokyo has the highest median PGA of these four particular configurations. That does not mean
  Tokyo has the highest general earthquake hazard: event magnitude, rupture, GSIM, grid, and
  site assumptions differ.
- Hiroshima's mean and median are close, but the wide upper range still warrants mapping the
  highest nodes against rupture distance.

These are demonstration findings. A scientific review must reproduce them using rupture distance
and suitable regional benchmarks before deciding whether they are reasonable.

## 1. Check the spatial field

![PGA spatial maps for Andorra, Hiroshima, Tokyo, and Istanbul](images/pga-spatial-maps.svg)

Look for:

- all sites within the declared bounds and the nominal centre in the intended place;
- the full building exposure footprint inside the grid, with interpolation padding on every side;
- a spatial gradient consistent with rupture geometry and distance;
- no isolated spikes, holes, stripes, duplicated points, or abrupt tile boundaries;
- plausible differences between scenarios without clipping at a shared maximum.

The common color scale above makes cross-city comparison possible. It can also hide subtle
within-city gradients, so inspect city-specific scales when diagnosing one scenario. A smooth
map is not sufficient evidence of realism: uniform site parameters naturally produce smooth
fields even where real geology is complex.

## 2. Check attenuation with distance

![PGA against horizontal distance to the nominal centre](images/pga-distance-check.svg)

PGA should generally decrease with distance for these simple single-rupture scenarios. The plot
uses horizontal distance to the configured centre only; the GSIM uses its required rupture
distance calculated by OpenQuake. Therefore, scatter and short non-monotonic sections can be
reasonable for an extended dipping rupture.

Investigate:

- strong increases far from the rupture with no site-model explanation;
- a perfectly flat field, which makes location irrelevant to loss;
- discontinuities that coincide with grid rows rather than geology;
- values outside the GSIM's documented range or implausibly high accelerations;
- a pattern controlled by distance to the city centre when the actual fault is elsewhere.

Do not impose a universal pass/fail PGA threshold. Compare against published scenario studies,
observations from analogous events, and independent implementations appropriate to the region.

## 3. Check spectral shape

![Response spectra at three representative distances](images/response-spectra-check.svg)

The figure compares the nearest, middle-distance, and farthest grid sites. PGA is plotted at
period zero for orientation; it is not literally SA(0).

Check that:

- every IMT required by the vulnerability model exists;
- all values are finite and non-negative;
- spectral shapes change plausibly with distance and the selected GSIM;
- no period is accidentally copied from PGA or another period;
- the relevant structural periods fall inside the calculated set;
- the vulnerability curve's supported intensity range overlaps the field.

With only three SA periods, this is a sparse diagnostic spectrum, not a response-spectrum design
product. Add periods required by the asset inventory before calculating loss.

## 4. Explore IMT distributions

![Box plots of PGA and spectral acceleration by scenario](images/imt-distributions.svg)

Each box summarizes the 81 spatial grid values; the line is the median, the box is the
interquartile range, whiskers show the normal box-plot range, points beyond them are statistical
outliers, and the marker shows the mean.

Use these plots to ask:

- Is the field so narrow that location barely affects shaking or loss?
- Are mean and median far apart, indicating a spatially skewed field?
- Are a few sites dominating the range, and are they close to the rupture for a physical reason?
- Does one period show clipping, zeros, or a scale inconsistent with the other periods?
- Are cross-scenario differences attributable to magnitude/geometry/GSIM, or to an input error?

Do not remove outliers merely because a box plot identifies them. Map them, inspect rupture
distance and site parameters, and decide whether they are physical or erroneous.

## 5. Explore spatial exceedance

![Empirical spatial PGA exceedance curves](images/pga-spatial-exceedance.svg)

For each PGA threshold, this curve shows the fraction of grid sites whose PGA exceeds it. It is a
spatial empirical distribution over one deterministic field—not an annual exceedance probability
and not a hazard curve.

Useful interpretations include:

- a steep curve indicates similar PGA across most grid nodes;
- a broad curve indicates a stronger spatial gradient;
- a horizontal/vertical step concentration can reveal rounded, capped, or duplicated values;
- curve crossings show that “which scenario is higher” depends on whether central extremes or
  broad spatial coverage matters.

Never attach a return period to this plot. Probabilistic seismic hazard requires occurrence rates,
source recurrence, model branches, and aleatory variability that these scenario fields omit.

## 6. Explore IMT correlation

![Within-scenario correlation between PGA and SA periods](images/imt-correlations.svg)

The matrices show Pearson correlation across spatial nodes. High correlation is expected because
all IMTs respond to the same rupture-distance pattern, especially with uniform site properties.
Nevertheless, this plot is useful for detecting accidental fixed spectral ratios.

Check for:

- correlations effectively equal to 1.00 everywhere combined with identical spatial rank and
  constant `SA(T)/PGA`; this may indicate copied/fixed spectra rather than GSIM evaluation;
- an isolated negative or weak correlation without a physical/site-response explanation;
- constant columns, which make correlation undefined and indicate a flat IMT field;
- materially different correlation structure after adding a spatial site model, which can be a
  legitimate sign of period-dependent site response.

Correlation is not agreement: two IMTs can be perfectly correlated while having an incorrect
scale or spectral shape.

## EDA summary to record

For every run, retain a compact descriptive table per scenario and IMT containing count, minimum,
maximum, mean, standard deviation, median, 5th/25th/75th/95th percentiles, number of unique
values, and number of missing/non-finite values. Also record:

- grid longitude/latitude bounds and spacing;
- distance-to-centre and, preferably, OpenQuake rupture-distance ranges;
- locations of minimum/maximum values;
- `SA(T)/PGA` ratio ranges;
- pairwise IMT correlations;
- duplicate-coordinate and duplicate-value counts;
- exposure nodes outside the hazard convex hull.

Plots lead the investigation; the retained table makes it reproducible and comparable between
releases. The plotting command writes this table as
[`eda-summary.csv`](images/eda-summary.csv) alongside the figures.

## Numeric and structural checks

For each output and metadata sidecar, verify:

- exactly the expected number of unique sites;
- unique `(lon, lat)` pairs and valid WGS84 ranges;
- no empty, NaN, infinite, or negative IMT values;
- raw GMF site IDs all join to the site mesh;
- exactly one deliberately selected event and realization;
- metadata matches the job: magnitude, rake, dip, centre, GSIM, Vs30, z1.4, and IMTs;
- hashes are captured for config, job, rupture, sites, raw exports, converted CSV, and sidecar;
- rerunning with unchanged inputs reproduces values within an agreed numerical tolerance.

The standalone converter rejects ambiguous event/realization selection, missing site joins, and
invalid intensity values. Loss Calculator's `check_data_sources.py` then checks the converted CSV
schema alongside exposure, resistance, and taxonomy mapping.

## Model-domain checks

Ask an earthquake-hazard specialist to confirm:

| Topic | Evidence to retain |
| --- | --- |
| Source | Cited fault/event model, tectonic regime, geometry, magnitude, mechanism, and depth. |
| GSIM | Applicability range, required distances/site terms, regional evidence, and alternatives. |
| Site response | Vs30 source, measurement/inference method, resolution, basin terms, and vintage. |
| Variability | Sigma treatment, truncation, number of fields, spatial correlation, and weights. |
| Grid | Exposure overlay, spacing sensitivity test, boundary padding, and interpolation method. |
| Benchmark | Comparison with observations, published scenarios, ShakeMap, or another validated model. |

## Sensitivity tests

A credible review changes one assumption at a time and checks whether conclusions are stable:

- refine the grid and confirm portfolio loss converges;
- replace uniform Vs30 with plausible low/high or spatial alternatives;
- compare at least two defensible GSIMs;
- vary magnitude, depth, and rupture location within justified ranges;
- compare median loss with multiple correlated stochastic fields;
- inspect losses by asset class and geography, not only the portfolio total.

Unexpected sensitivity is a finding, not something to average away. Report distributions and
model branches when uncertainty materially changes the decision.

## Release decision

Classify the scenario explicitly:

- **demonstration:** computational teaching only, like the bundled city cases;
- **exploratory:** useful for model development, with unresolved scientific findings;
- **reviewed scenario:** assumptions approved for a stated limited purpose;
- **operational/decision-grade:** governed, independently reviewed, versioned, monitored, and
  suitable for its documented use.

Never infer a higher class from the absence of software errors. OpenQuake completing successfully
means the model was executable, not that the earthquake or loss estimate is correct.
