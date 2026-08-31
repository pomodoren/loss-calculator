# Workshop

This workshop builds a country-scale risk model as a sequence of small, reviewable products. Each
generator owns one part of the model; the loss calculator joins their outputs and produces results
for disaster risk management (DRM).

```text
gen-exposure ──────┐
gen-vulnerability ─┼──> loss-calculator ──> risk results ──> DRM policies
gen-hazard ────────┘
```

The Andorra workflow is the reference example. Keep the provenance, assumptions, validation
findings, and exported files from every stage so that the final loss estimates can be reproduced.

## Workshop structure

Each stage starts with a short page. Reproducible examples show the data and calculations; focused
guides carry the supporting detail:

| Stage | Start here | Reproducible detail |
| --- | --- | --- |
| Exposure | [Concept and inputs](exposure/index.md) | `exposure/andorra_exposure.ipynb` reads the Andorra SQLite database |
| Vulnerability | [Concept and inputs](vulnerability/vulnerability.md) | `vulnerability/andorra_vulnerability.ipynb` reads the GEM NRML model and taxonomy map |
| Hazard | [Earthquake workflow](hazard/index.md) | Andorra, Tokyo, Hiroshima and Istanbul examples, plus configuration and validation guides |
| Risk | [Loss calculation](risk/risk.md) | scenario exploration and DRM notebooks |

Run all currently complete stage examples from the repository root with:

```bash
make workshop-notebooks
```

They refresh the outputs stored in the example notebooks so the published pages show the tables
and figures produced by the current data. See the [Andorra example](../andorra/index.md) for the
complete processing chain and its assumptions.

## 1. Generate Exposure — `gen-exposure`

Build a descriptive exposure model before assigning individual buildings.

1. Start from stable regional models such as ESRM, GEM, or OXM.
2. Add local constraints from known facts, statistics, census tables, and other authoritative
   sources.
3. Compare the model with OpenStreetMap (OSM), especially occupancy and building-height
   categories.
4. Explore discrepancies, document findings, and correct issues.
5. Export the reviewed country model, for example `gen-exposure/Andorra.csv`.

### Create the building-level model — `oxm-mini`

1. Start with OSM building footprints and attributes.
2. Conflate them with GHSL, Microsoft Buildings, and Google Buildings where appropriate.
3. Apply urban constraints to distribute the descriptive model across buildings. These can include:
   - old districts, main roads, and industrial areas;
   - transport hubs and GTFS data for population distribution.
4. Export the building-level exposure as `BXM/Andorra.sqlite`.
5. Inspect the database in `oxm-web` before using it downstream.

The result must contain the locations, taxonomy, occupancy, occupants, and replacement values
needed by the vulnerability and loss stages.

## 2. Generate Vulnerability — `gen-vulnerability`

Create a vulnerability model that is compatible with the exposure taxonomy.

1. Start from PAGER, GEM, or another established vulnerability source.
2. Match its building classes to the taxonomies produced by `gen-exposure` and `oxm-mini`.
3. Check the functions and mappings against engineering constraints.
4. Identify unmapped or weakly supported building classes and resolve or document them.
5. Visualize the vulnerability functions and their geographic coverage.
6. Export the reviewed functions and taxonomy mapping for `loss-calculator`.

## 3. Generate Hazard — `gen-hazard`

`gen-hazard` contains hazard-specific generators. The earthquake workflow lives under
`gen-hazard/earthquake-gen` and uses OpenQuake.

1. Select and document the earthquake source, site, and ground-motion data.
2. Configure the scenario so its extent covers the building exposure and its intensity measures
   satisfy the vulnerability model.
3. Run the scenario with OpenQuake.
4. Validate the spatial patterns, response spectra, distance decay, and model assumptions.
5. Export the ground-motion field and its provenance metadata for `loss-calculator`.

The generated scenarios are workshop stress tests until their sources and assumptions have been
reviewed by a hazard specialist.

## 4. Calculate Risk — `loss-calculator`

1. Load the building exposure, vulnerability functions and mapping, and hazard field.
2. Validate that identifiers, taxonomies, coordinates, and intensity measures agree across all
   inputs.
3. Run the damage and loss calculations for the city or country.
4. Summarize and visualize the results, while retaining the input and run provenance.

## 5. Explore DRM Policies

Use the results to develop and compare interventions:

- prioritize areas with the greatest expected losses;
- identify streets where maintenance or access improvements are most important;
- identify lifeline assets that could be damaged or overwhelmed;
- rerun the workflow with proposed interventions to compare their effects.


# Theory

Earthquake risk is produced by an interaction, not by shaking alone:

> **Risk = hazard × exposure × vulnerability**

This expression is conceptual rather than a literal multiplication in every model. It says that loss requires a hazardous event, assets in the affected area, and assets that can be damaged by the experienced shaking.

- [Exposure](exposure/index.md) answers: *what people and buildings are in harm's way, where are they, and what are they worth?*
- [Hazard](hazard/hazard.md) answers: *how strong is the shaking at each location?*
- [Vulnerability](vulnerability/vulnerability.md) answers: *how does an asset respond at that shaking level?*
- [Risk](risk/risk.md) is the resulting damage or loss for the scenario.
