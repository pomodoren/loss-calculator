# Andorra exposure-building workshop

This workshop uses a mapped-fault Andorra Mw 7 scenario to connect the conditional earthquake model to individual
exposure buildings. It asks three different spatial questions:

1. Where is the source, and where is shaking strongest?
2. Where are buildings, structural value, and people concentrated?
3. Where does their combination produce the largest modelled loss?

Keeping these separate prevents a common mistake: the place with the largest loss need not have
the strongest shaking. A moderately shaken urban concentration can lose more than a strongly
shaken area with little exposure.

!!! warning "Illustrative workshop"
    The rupture is hypothetical, the site model is uniform, monetary units are unspecified,
    vulnerability mapping is scored rather than locally validated, and night-population
    allocation has a known discrepancy. Do not use these maps for emergency planning or present
    them as a real Andorran earthquake forecast.

## Run only Andorra

The test for this page runs only the Andorra OpenQuake configuration:

```bash
make andorra-fault-scenario
```

This single target runs only `fault-mw7`, checks all four loss inputs, calculates asset-level
loss, and redraws both figures. It does not rerun the generic Mw 6/7/8 regression series.

## Which fault is used?

The local GeoJSON subset selects `EUR_FRCS007` from the SHARE contribution to the GEM Global
Active Faults Database. Its closest vertex is about 22 km from the configured Andorra centre. The
Mw 7 scenario clips approximately 40.7 km from the mapped trace and reads a 60° dip, -70° rake,
and 1–15 km seismogenic depths from its attributes. See
`earthquake-gen/faults/SOURCE.md` for the exact upstream source, licence, and selection record.

This is a proximity-based workshop choice, not evidence that the fault controls Andorra's hazard.
The feature has no dip-direction value. OpenQuake dips a simple fault to the right of its ordered
trace, so the arrow below is labelled as a trace-order assumption rather than a measured direction.

## Read direction and shaking strength

![Andorra source, shaking, exposure, population, and loss](images/andorra-building-impact-map.svg)

The first panel supplies the geospatial reference:

- the cyan line is the mapped and magnitude-clipped surface trace;
- the star is the configured hypocentre's horizontal position;
- the arrow shows the modelled dip side implied by trace order, not a catalogued dip direction;
- colored grid nodes show PGA calculated by OpenQuake;
- pale points show exposure-building locations.

“Power” is better separated into defined quantities:

- **Mw 7** describes total earthquake size through seismic moment;
- **PGA in g** describes peak acceleration at a location;
- **SA(T) in g** describes demand on an oscillator/building at period `T`;
- **loss ratio** is the vulnerability model's expected fraction of structural value lost.

Magnitude belongs to the rupture. PGA and SA vary over space. Loss further depends on which
buildings, vulnerability classes, and values occupy each location.

## Follow shaking into the building inventory

The second panel colors buildings by interpolated PGA. The other panels aggregate 7,406 unique
building entities into common hexagonal cells:

- structural-value density shows valuable building-stock concentrations;
- modelled night-population density shows where the exposure places people;
- structural-loss density shows where the portfolio loses most value;
- mean building loss ratio reduces the influence of value and highlights severity per building.

Compare the panels rather than reading one alone:

- high PGA plus low value can produce a high loss ratio but modest total loss;
- moderate PGA plus dense urban value can dominate total loss;
- high population does not imply high structural loss because this is not a casualty model;
- one high-value urban cell can dominate loss even when neighboring PGA is similar.

## Explore occupancy and loss concentration

![Andorra occupancy, building value, shaking, and loss concentration](images/andorra-building-impact-eda.svg)

The current Mw 7 building aggregation contains:

| Metric | Value |
| --- | ---: |
| Building entities | 7,406 |
| Structural value | 788,571,584.22 |
| Modelled night occupants | 36,871.96 |
| Structural loss | 258,245.33 |
| Portfolio loss ratio | 0.0327% |

Loss by aggregated occupancy grouping is approximately:

| Occupancy | Structural value | Night occupants | Structural loss |
| --- | ---: | ---: | ---: |
| Residential | 385.90 million | 17,914 | 0.141 million |
| Commercial/other | 394.78 million | 18,958 | 0.117 million |

Commercial night occupants exceeding residential remains a serious exposure-review finding. It
may represent a different occupancy concept or allocation problem; the workshop displays it
rather than silently correcting it.

The value/loss scatter shows why similarly shaken buildings can have different losses: structural
value and vulnerability matter. The concentration curve ranks buildings from highest to lowest
loss. Here, the highest-loss 10% contribute about 29.3% of total loss, reflecting the combined
spatial gradient, values, and vulnerability assignments.

## Questions for participants

1. Does strongest shaking overlap the densest building/value area?
2. Which map changes most if the rupture moves west, east, north, or south?
3. Why can total loss and loss ratio identify different “hardest-hit” areas?
4. Which classes use PGA, SA(0.3), SA(0.6), or SA(1.0), and how does that change loss?
5. What changes after replacing uniform Vs30 with valley or basin site conditions?
6. Would daytime population produce a different urban-impact story?
7. Which findings belong to hazard, exposure, vulnerability, or valuation?

The useful outcome is not one authoritative map. It is understanding which model component moves
each spatial pattern.
