# Reproduce the Andorra processing chain

This runbook rebuilds the illustrative Andorra structural-loss scenarios from the source
exposure database through OpenQuake hazard, vulnerability assignment, loss calculation,
review, registry, and release bundle. Run every command from the repository root.

!!! warning "Interpretation"
    This is a repeatable model demonstration, not a hazard forecast or a decision-grade risk
    model. The ruptures are hypothetical, the site condition is uniform, the exposure value's
    currency and valuation basis are unknown, and the taxonomy-to-vulnerability assignment has
    not been locally validated.

## What is reproducible

There are two different goals:

- **Repeat the archived calculation:** use the exact exposure and vulnerability files whose
  SHA-256 hashes are recorded below. This should reproduce the reference values, subject to
  software/platform numerical differences.
- **Build a new exposure release:** download newer OSM/GHSL inputs and run the upstream OXM/GDE
  exposure-building workflow. That is a new model version and is not expected to reproduce the
  archived entity count or losses.

The loss-calculator repository contains the transformation and risk chain. It does **not**
contain a raw-OSM/GHSL-to-`exposure.sqlite` builder, so merely downloading those upstream layers
is not sufficient to recreate this particular database.

## Inputs and where to get them

| Input | Location used by the run | Source and action |
| --- | --- | --- |
| Prepared Andorra exposure-share database | `docs/examples/countries/andorra/data/exposure.sqlite` | Obtain the archived `AND.sqlite.db` from the OXM/GDE exposure-data publisher or your project archive, then copy/rename it to this path. The database records OSM and GHSL as its two sources. No public URL for this exact prepared snapshot is recorded in the repository. |
| Raw OpenStreetMap buildings, for a **new** exposure release | outside this repository | Download a dated Andorra `.osm.pbf` from [Geofabrik's Europe extracts](https://download.geofabrik.de/europe.html), retain its date and checksum, and process it with the exposure-generation workflow. OSM data is subject to the ODbL; keep the required attribution. |
| Raw GHSL characteristics, for a **new** exposure release | outside this repository | Select and download the required release/layers from the European Commission's [GHSL data and tools](https://human-settlement.emergency.copernicus.eu/dataToolsOverview.php). Record product name, release, epoch, resolution, CRS, tile names, and checksums. Join/derive them with the same exposure-generation workflow used for OSM. |
| Structural vulnerability model | `docs/examples/countries/andorra/data/vulnerability_structural.xml` | The tracked copy comes from [GEM Global Vulnerability Model, Europe/Andorra](https://github.com/gem/global_vulnerability_model/tree/main/Europe/Andorra). It is CC BY-NC-SA 4.0; preserve attribution and share-alike/non-commercial conditions. For future work, prefer a tagged GEM release or archive the exact file instead of relying on the moving `main` branch. |
| Population comparison | metadata only | The review compares modelled night occupancy with the Government of Andorra's [estimated population at 28 February 2025](https://sig.govern.ad/SIGDDE.Public/Files/Documents/Notes_premsa_noticies/A001_20250313_A.pdf). It is a diagnostic benchmark, not a scaling factor. |

Restore an existing database without changing the archived original:

```bash
cp /path/to/AND.sqlite.db docs/examples/countries/andorra/data/exposure.sqlite
```

Verify the exact archived inputs:

```bash
sha256sum \
  docs/examples/countries/andorra/data/exposure.sqlite \
  docs/examples/countries/andorra/data/vulnerability_structural.xml
```

Expected hashes:

```text
ee2391165f2ca911bde112f4d31eb89e0a5fa9248373c70b79154e96feb6c4f8  exposure.sqlite
4d2ef43ab1d9633fa30c9f1f9c6decea2d06e869451e7347936a0f4445567756  vulnerability_structural.xml
```

The archived database reports SQLite integrity `ok`, country `AND`, 9,389 entities, 144 asset
definitions, 235,306 entity/asset assignments, 50 taxonomies, and two source records. If any of
these or the hash differs, assign a new data version and expect different results.

## Install the two environments

Use Python 3.12. Keep OpenQuake separate because it pins its scientific and geospatial stack.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On 64-bit Linux, create the isolated OpenQuake 3.26 environment:

```bash
python3.12 -m venv .venv-openquake
.venv-openquake/bin/python -m pip install --upgrade pip
.venv-openquake/bin/python -m pip install \
  -r https://github.com/gem/oq-engine/raw/engine-3.26/requirements-py312-linux64.txt \
  openquake.engine==3.26.2
make openquake-check
```

For other operating systems, use GEM's [OpenQuake 3.26 universal installer](https://docs.openquake.org/oq-engine/manual/latest/getting-started/installation-instructions/universal.html)
and set `OPENQUAKE=/path/to/oq` when invoking Make.

## One-command reproduction

With `.venv` active and the exposure database in place:

```bash
make andorra-reproduce
```

This validates inputs, runs three OpenQuake jobs, imports the newly generated exports, prepares
the exposure, calculates loss, updates the registry and release zip, and executes the review
report. OpenQuake's numeric calculation IDs vary between machines; the wrapper detects the new
`gmf-data_*.csv` and `sitemesh_*.csv` pair rather than assuming an ID.

For a non-default executable:

```bash
make andorra-reproduce OPENQUAKE=/opt/openquake/bin/oq
```

## Processing chain, step by step

### 1. Validate and inventory the source data

```bash
make example-andorra
make check-data-sources
```

The first command opens SQLite read-only, runs `PRAGMA integrity_check`, and inventories the
exposure-share tables. The second checks supported file types, required database tables/CSV
headers, non-empty inputs, ground-motion coordinates/IMTs, vulnerability XML, and taxonomy map.

### 2. Build the OpenQuake hazard fields

```bash
make andorra-openquake-hazard
```

`earthquake-gen/generate.py` writes 81 sites and jobs for Mw 6, 7, and 8.
`earthquake-gen/run.py` creates a repository-local OpenQuake workspace, executes each
job, then converts the new GMF/site-mesh exports into loss-calculator CSVs. Each output receives
a neighbouring `.metadata.json` provenance record.

The model assumptions are explicit in `earthquake-gen/scenarios/andorra/job_mw*.ini` and
`rupture_mw*.xml`:

- a hypothetical reverse rupture (rake 90°, dip 45°) centred below Andorra la Vella;
- a 2–25 km seismogenic layer and magnitude-scaled Wells & Coppersmith (1994) reverse-fault
  surface length;
- `KothaEtAl2020Site`, chosen because this example supplies Vs30 but no ESHM20 attenuation
  region; uniform inferred Vs30 of 760 m/s;
- PGA, SA(0.3), SA(0.6), and SA(1.0), one median field, truncation level 0, seed 42, and no
  spatial correlation model;
- Mw 8 is a portfolio stress test, not a validated local rupture scenario.

Review these choices before replacing the teaching scenario with a real study. In particular,
provide a locally defensible rupture, GSIM logic tree, site model, variability treatment, and
number of realizations.

### 3. Transform exposure and assign vulnerability

```bash
make run-andorra-risk
```

The country runner calls `utils/prepare_country_scenario.py`. It joins entities, entity/assets,
assets and taxonomies; uses entity centroids in EPSG:4326; groups occupancy; and aggregates each
entity to the vulnerability functions assigned to its assets. Structural value is `number × CST`
and night occupancy is `number × OPN`. It writes:

- `outputs/exposure.csv`: calculator rows by entity/vulnerability function;
- `outputs/taxonomy_mapping.csv`: exposure taxonomy to GEM function;
- `outputs/asset_vulnerability.csv`: the asset-level assignment and score;
- `outputs/exposure_metadata.json`: value, population, and comparison caveats.

The source taxonomy lacks some attributes required for an exact GEM mapping. The preparer scores
available attributes and uses material fallbacks. Treat the generated mapping as a reviewable
model decision—not ground truth. Inspect mappings with low confidence, large exposed value, or
large population first. The vulnerability XML describes mean structural loss ratios conditional
on intensity; these are neither collapse probabilities nor casualty functions.

Because the OpenQuake sidecars exist, `run-andorra-risk` preserves the reviewed hazard CSVs. It
then runs `main.py buildingloss` for each magnitude, linearly interpolating ground motion at each
entity and the applicable vulnerability curve. Results are written to
`outputs/structural_loss_mw*.csv`, summarized in `outputs/reference_summary.txt`, registered in
`countries/registry/{runs,results}.csv`, and packaged as `dist/andorra-scenario.zip` with a
SHA-256 manifest. The source SQLite database is deliberately excluded from the release zip.

### 4. Review strange or questionable data

```bash
make scenario-report
```

Open `docs/examples/scenario_exploration/scenario_exploration.html`. The report checks invalid or
duplicate coordinates, negative/non-finite values, empty asset joins, hazard coverage and IMTs,
taxonomy coverage, and malformed/non-monotonic vulnerability curves. It also maps the exposure
and hazard and lists findings by severity.

Known findings in this snapshot that must remain visible in any review:

- 7,406 modelled buildings and 788,571,584.22 of structural value, with currency and valuation
  basis unspecified;
- 36,872 modelled people inside at night versus the external resident estimate of 87,486:
  -50,614 (-57.9%). Do not automatically rescale; first reconcile vintage, coverage, population
  concept, and allocation method;
- unusual dominance of night occupants in non-residential classifications should be checked;
- the Mw 7 and Mw 8 fields are spatially uniform/saturated enough that peak PGA changes little;
- unused vulnerability functions and every scored/fallback taxonomy assignment need engineering
  review.

The report is a review queue, not an automatic scientific correction. Preserve rejected records
and reviewer decisions in a dated companion file rather than silently deleting them.

## Expected reference result

For the exact inputs above, all scenarios have 46,182 entity/function results and exposed value
788,571,584.22:

| Scenario | Structural loss | Portfolio loss ratio |
| --- | ---: | ---: |
| Mw 6 | 2,645,566.31 | 0.3355% |
| Mw 7 | 14,988,872.88 | 1.9008% |
| Mw 8 | 80,568,699.26 | 10.2170% |

Compare the regenerated summary and validate the docs:

```bash
git diff -- docs/examples/countries/andorra/outputs/reference_summary.txt \
  docs/examples/countries/registry/runs.csv \
  docs/examples/countries/registry/results.csv
make docs
```

A difference is not automatically a failure. Check input hashes, OpenQuake version and job files,
taxonomy mapping, code revision, and platform first; then record the reason and create a new run
version rather than overwriting provenance.

## Archive for another time

Keep these together in immutable storage:

1. repository commit hash and `requirements.txt`;
2. `exposure.sqlite` and vulnerability XML with hashes, licences, acquisition dates, and URLs;
3. OpenQuake job/rupture/site files, engine version, exports, and JSON sidecars;
4. generated mappings, exposure CSV, per-entity loss CSVs, summary, registry rows, review report,
   and `dist/andorra-scenario.zip`;
5. reviewer decisions and all known limitations.

Do not rely only on a “latest” download URL: upstream OSM, GHSL, and GEM products change.
