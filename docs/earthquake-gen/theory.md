# Why earthquake generation works

Earthquake Gen does not predict the next earthquake. It answers a conditional question:

> If this rupture occurred, and these ground-motion and site assumptions were true, what shaking
> field would the model assign to these locations?

That conditional shaking field is generated for a purpose: to be intersected with a **building
exposure model** — a georeferenced inventory of buildings classified by GEM taxonomy, each with a
replacement cost and occupant count — and with vulnerability functions, to estimate conditional
damage and loss for that building stock. The grid, the intensity measure types, and the review
priorities below are all set by what that exposure model contains and where its buildings are.
The validity of the result depends on every link in the chain.

## From magnitude to rupture

Moment magnitude describes earthquake size logarithmically. A one-unit increase in Mw represents
about 32 times more seismic moment, but it does not imply 32 times the shaking at a site. Shaking
also depends on rupture dimensions, depth, mechanism, distance, wave propagation, and local soil.

The generator turns magnitude into an illustrative surface-rupture length using a Wells &
Coppersmith empirical relation:

\[
L = 10^{a + bM}
\]

where \(L\) is length in kilometres, \(M\) is moment magnitude, and the coefficients depend on
the selected generic or reverse-fault scaling. Dip, rake, upper and lower seismogenic depths, and
an east-west trace complete an OpenQuake simple-fault surface.

This works computationally because OpenQuake needs a geometrically valid rupture from which it
can calculate distances. It is not automatically geologically valid: an empirical length and a
city-centred trace do not identify a real fault.

## From a mapped fault to a scenario rupture

A fault catalogue supplies geological constraints rather than an earthquake forecast. For the
Andorra teaching case, Earthquake Gen selects one identified feature from a local subset of the
GEM Global Active Faults Database. It takes the feature's ordered surface trace, dip, rake, and
upper/lower seismogenic depths, then clips the trace to the Wells & Coppersmith length for the
chosen magnitude. The configured centre determines which section is retained; it is not moved to
the city centre.

This is more geospatially meaningful than inventing an east–west line: OpenQuake distances now
respond to the mapped trace's position and curvature. It remains conditional and illustrative.
The nearest feature is not necessarily the causative fault, catalogue completeness varies, the
magnitude may be incompatible with geological slip history, and the Andorra feature omits dip
direction. In that last case the model preserves coordinate order and applies OpenQuake's rule
that a simple fault dips to the right. The apparent dip side must therefore be labelled as an
assumption.

## From rupture to shaking

A ground-shaking intensity model (GSIM, often called a GMPE) estimates an intensity measure such
as PGA or spectral acceleration from explanatory variables. In simplified form:

\[
\ln Y = f(M, R, \text{mechanism}, \text{site}, \ldots) + \epsilon
\]

where:

- \(Y\) is an intensity measure;
- \(M\) is magnitude;
- \(R\) is the distance metric required by the GSIM, such as rupture or Joyner–Boore distance;
- site terms include Vs30 and sometimes basin depth;
- \(\epsilon\) represents aleatory variability.

OpenQuake calculates the correct distance measures from the rupture surface to every site and
evaluates the selected GSIM. The bundled jobs use `truncation_level = 0` and one field. This
removes the random residual and yields a median conditional field. Seed 42 is retained for
deterministic behavior, although it has little effect when variability is removed.

Median shaking is useful for inspecting model behavior. It does not represent the range of
plausible shaking from the same event. A risk study normally considers multiple realizations,
within-event and between-event variability, and spatial correlation.

## Why sites matter

The same rupture does not produce the same shaking everywhere. Distance attenuates motion, while
near-surface geology can amplify or de-amplify different frequencies. Vs30 is a common proxy for
site stiffness; some models also need depths to velocity horizons such as z1.0, z1.4, or z2.5.

The bundled grids use uniform inferred Vs30 = 760 m/s. The Japanese scenarios also use uniform
z1.4 = 250 m. Uniform parameters isolate distance and rupture effects, making the examples easy
to understand, but suppress real urban variation. Tokyo basin response in particular cannot be
represented adequately by a single basin-depth value.

## PGA and spectral acceleration

PGA is the maximum acceleration of the ground time history. Spectral acceleration, SA(T), is the
maximum response of an idealized damped oscillator with period \(T\). Different structures are
sensitive to different periods, so a vulnerability function declares the intensity measure it
requires.

Earthquake Gen requests PGA and SA at 0.3, 0.6, and 1.0 seconds. A generated field is usable for a
vulnerability function only when its required IMT is present and the function's intensity range
meaningfully overlaps the field. Treating PGA as interchangeable with SA(1.0), for example, is
physically wrong.

## From grid nodes to assets

The hazard output contains shaking at grid nodes. Loss Calculator interpolates those values at
each exposed entity. Interpolation assumes the grid samples a smooth field densely enough and
that the exposure lies inside its supported area. A coarse grid can hide gradients near a fault;
extrapolation outside the grid can create unsupported values.

This is why validation must plot the grid together with the exposure, rupture, and intensity
surface—not merely check that the CSV has the right columns.

## From shaking to loss

For asset class \(k\), a vulnerability function supplies an expected loss ratio conditional on
the relevant intensity:

\[
LR_k = V_k(Y)
\]

The expected structural loss for an asset with value \(C_k\) is:

\[
L_k = C_k V_k(Y)
\]

Portfolio loss sums across the assets touched by the field:

\[
L_{portfolio} = \sum_k C_k V_k(Y_k)
\]

The calculation works only if each asset is assigned to a suitable vulnerability function, its
value has a known basis, and the hazard supplies the required IMT. A successful OpenQuake run
therefore proves that hazard inputs are computationally compatible; it does not validate
exposure, vulnerability, valuation, or the final loss.

## The complete conditional chain

| Link | Question answered | Main failure mode |
| --- | --- | --- |
| Rupture | What source is assumed? | Geometry or mechanism is not credible for the location. |
| GSIM | How does that source produce shaking? | Model is outside its tectonic region, magnitude, distance, or IMT range. |
| Site model | How does local geology modify motion? | Uniform or missing site terms suppress amplification and basin effects. |
| Grid/interpolation | What shaking reaches each entity? | Exposure falls outside the grid or gradients are under-sampled. |
| Vulnerability | What fraction of value is lost? | Taxonomy mapping or IMT is incompatible. |
| Exposure/value | What exists and what is it worth? | Missing assets, population, or unclear valuation basis. |

The purpose of the [validation workflow](validation.md) is to test each link independently before
interpreting the portfolio result.
