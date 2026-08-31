# Workshop runbook

Run these commands from the repository root.

## 1. Prepare the environment

```bash
source .venv/bin/activate
pip install -e .
```

## 2. Build and preview the documentation

Validate the documentation:

```bash
make docs
```

Start the documentation server in a dedicated terminal:

```bash
make docs-serve
```

Open <http://127.0.0.1:8000>.

## 3. Explore the case data

```bash
find data/andorra data/fro data/imn data/mco \
  -maxdepth 2 -type f | sort
```

Inspect the Andorra exposure database:

```bash
make example-andorra
```

## 4. Open the reproducible examples

```bash
jupyter lab \
  docs/workshop/andorra_walkthrough.ipynb \
  docs/workshop/fro_walkthrough.ipynb \
  docs/workshop/imn_walkthrough.ipynb \
  docs/workshop/mco_walkthrough.ipynb
```

## 5. Validate calculator inputs

Example for the Faroe Islands, Mw 7:

```bash
python utils/check_data_sources.py \
  --exposure data/fro/exposure/exposure.csv \
  --ground-motion data/fro/hazard/ground_motion_mw7.csv \
  --resistance data/fro/vulnerability/vulnerability_structural.xml \
  --taxonomy-map data/fro/exposure/taxonomy_mapping.csv
```

Replace `fro` with `imn` or `mco`, and `mw7` with `mw6` or `mw8`.

## 6. Run Loss Calculator

### Faroe Islands

```bash
python main.py buildingloss \
  --exposure data/fro/exposure/exposure.csv \
  --ground-motion-field data/fro/hazard/ground_motion_mw7.csv \
  --resistance-source data/fro/vulnerability/vulnerability_structural.xml \
  --taxonomy-map data/fro/exposure/taxonomy_mapping.csv \
  --output-filepath data/fro/risk/structural_loss_mw7.csv \
  --assessment-type scenario_fro_mw7_synthetic \
  --hazard-source FRO_M7_synthetic,earthquake
```

### Isle of Man

```bash
python main.py buildingloss \
  --exposure data/imn/exposure/exposure.csv \
  --ground-motion-field data/imn/hazard/ground_motion_mw7.csv \
  --resistance-source data/imn/vulnerability/vulnerability_structural.xml \
  --taxonomy-map data/imn/exposure/taxonomy_mapping.csv \
  --output-filepath data/imn/risk/structural_loss_mw7.csv \
  --assessment-type scenario_imn_mw7_synthetic \
  --hazard-source IMN_M7_synthetic,earthquake
```

### Monaco

```bash
python main.py buildingloss \
  --exposure data/mco/exposure/exposure.csv \
  --ground-motion-field data/mco/hazard/ground_motion_mw7.csv \
  --resistance-source data/mco/vulnerability/vulnerability_structural.xml \
  --taxonomy-map data/mco/exposure/taxonomy_mapping.csv \
  --output-filepath data/mco/risk/structural_loss_mw7.csv \
  --assessment-type scenario_mco_mw7_synthetic \
  --hazard-source MCO_M7_synthetic,earthquake
```

## 7. Show the result summaries

```bash
cat data/fro/risk/reference_summary.txt
cat data/imn/risk/reference_summary.txt
cat data/mco/risk/reference_summary.txt
```

## 8. Demonstrate Earthquake Gen

Check the isolated OpenQuake installation:

```bash
make openquake-check
```

Prepare the configured scenarios:

```bash
make earthquake-prepare
```

Generate their ground-motion fields:

```bash
make earthquake-generate
```

Build validation plots:

```bash
make earthquake-validate-plots
```

## 9. Start PostGIS and Web Explorer

Start PostGIS and the web stack:

```bash
make web-up
make web-status
make web-bootstrap
```

Start the web viewer in a dedicated terminal:

```bash
make web-serve
```

Open <http://127.0.0.1:18000>.

Follow the service logs:

```bash
make web-logs
```

Stop the stack after the workshop:

```bash
make web-down
```

## Short live-demo sequence

For a compact presentation, use:

```bash
make docs-serve
jupyter lab docs/workshop/fro_walkthrough.ipynb
python utils/check_data_sources.py --help
python main.py buildingloss --help
make web-up
make web-bootstrap
make web-serve
```

The long-running documentation, Jupyter, and web-server commands should be opened in separate
terminals.
