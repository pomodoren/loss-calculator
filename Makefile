SOURCES := losscalculator tests utils/preprocessor.py setup.py
LENGTH := 96

PYTHON ?= python3
LOSS_CALCULATOR ?= $(PYTHON) main.py
MKDOCS ?= $(PYTHON) -m mkdocs
OPENQUAKE ?= .venv-openquake/bin/oq

EXAMPLE_DIR := docs/legacy/example_tile/damage_calculation
EXPOSURE ?= docs/legacy/example_tile/preprocessing/reference_exposure_tile.db
GROUND_MOTION ?= $(EXAMPLE_DIR)/data/ground_motion_field.csv
RESISTANCE ?= $(EXAMPLE_DIR)/data/fragility_ESRM20_various_IM.xml
TAXONOMY_MAP ?= $(EXAMPLE_DIR)/data/esrm20_exposure_vulnerability_mapping.csv
OUTPUT ?= build/example_tile_damage.db
ASSESSMENT_SOURCE ?= make_example_$(shell date +%Y%m%d_%H%M%S)
HAZARD_SOURCE ?= Example_tile_M0_2025.01.01,earthquake

# Shared case inputs live under data/<case>/; generated results stay under docs/<case>/outputs/.
COUNTRIES_DIR := docs
AND_EXPOSURE ?= data/andorra/exposure/exposure.sqlite
AND_VULNERABILITY ?= data/andorra/vulnerability/vulnerability_structural.xml
ANDORRA_HAZARD := data/andorra/hazard
ANDORRA_OUTPUTS := docs/andorra/outputs
# The scenario runs at Mw 6, 7 and 8; pick which one import-andorra-risk loads.
ANDORRA_IMPORT_MW ?= 7

.PHONY: check check-code check-data-sources test format run example-andorra \
	process run-andorra-risk scenario-registry andorra-release import-andorra-risk \
	plot-andorra-sources scenario-report openquake-check andorra-openquake-hazard \
	earthquake-prepare earthquake-generate earthquake-validate-plots andorra-reproduce \
	andorra-fault-scenario andorra-workshop-plots web-up web-bootstrap web-status web-logs \
	web-down web-serve docs docs-serve clean-example

SCENARIO_DIAGNOSTICS ?= build/scenario-diagnostics

check: check-code test check-data-sources

check-code: $(SOURCES)
	flake8 --max-line-length=$(LENGTH) --exit-zero $^
	black --check --workers 1 --line-length $(LENGTH) $^ || true
	pylint -E --extension-pkg-whitelist='pydantic' $^ || true

test:
	$(PYTHON) -m pytest

check-data-sources:
	$(PYTHON) utils/check_data_sources.py \
		--exposure "$(AND_EXPOSURE)" \
		--exposure "$(EXPOSURE)" \
		--ground-motion "$(GROUND_MOTION)" \
		--resistance "$(RESISTANCE)" \
		--taxonomy-map "$(TAXONOMY_MAP)"

# Exploratory graphs comparing the Andorra scenario's exposure, vulnerability and
# ground-motion inputs. Run before run-andorra-risk; writes PNGs, changes nothing.
plot-andorra-sources:
	$(PYTHON) utils/plot_scenario_sources.py \
		--exposure "$(ANDORRA_OUTPUTS)/exposure.csv" \
		--ground-motion "$(ANDORRA_OUTPUTS)/ground_motion_mw6.csv" \
		--ground-motion "$(ANDORRA_OUTPUTS)/ground_motion_mw7.csv" \
		--ground-motion "$(ANDORRA_OUTPUTS)/ground_motion_mw8.csv" \
		--vulnerability "$(AND_VULNERABILITY)" \
		--taxonomy-map "$(ANDORRA_OUTPUTS)/taxonomy_mapping.csv" \
		--runs-csv "$(COUNTRIES_DIR)/registry/runs.csv" \
		--out "$(SCENARIO_DIAGNOSTICS)"

# Run the scenario-exploration notebook headless and export a shareable HTML
# report (narrative + diagnostic panels + Leaflet map + findings table). With no
# overrides it profiles the Andorra scenario already on disk.
scenario-report:
	$(PYTHON) -m ipykernel install --user --name python3 >/dev/null 2>&1 || true
	$(PYTHON) utils/run_scenario_report.py $(SCENARIO_REPORT_ARGS)

# OpenQuake is deliberately isolated from the calculator environment because it
# pins its own NumPy/GDAL stack. This verifies both the executable and GSIM registry.
openquake-check:
	test -x "$(OPENQUAKE)"
	MPLCONFIGDIR=/tmp/openquake-mpl "$(OPENQUAKE)" --version
	MPLCONFIGDIR=/tmp/openquake-mpl "$(OPENQUAKE)" info gsims >/dev/null

earthquake-prepare:
	$(PYTHON) earthquake-gen/generate.py all

earthquake-generate: openquake-check
	$(PYTHON) earthquake-gen/run.py all --oq "$(OPENQUAKE)"

earthquake-validate-plots:
	MPLCONFIGDIR=/tmp/earthquake-gen-mpl $(PYTHON) earthquake-gen/plot_validation.py \
		--input earthquake-gen/outputs \
		--output docs/workshop/hazard/images

andorra-workshop-plots:
	MPLCONFIGDIR=/tmp/earthquake-gen-mpl $(PYTHON) earthquake-gen/plot_andorra_workshop.py \
		--ground-motion earthquake-gen/outputs/andorra/ground_motion_fault-mw7.csv \
		--loss build/andorra-fault-mw7-loss.csv \
		--rupture earthquake-gen/scenarios/andorra/rupture_fault-mw7.xml \
		--output docs/workshop/hazard/images

# Run only Andorra's mapped-fault Mw 7 case, validate its inputs, calculate
# asset-level structural loss, and refresh the workshop figures.
andorra-fault-scenario: openquake-check
	$(PYTHON) earthquake-gen/run.py andorra --event fault-mw7 --oq "$(OPENQUAKE)"
	$(PYTHON) utils/check_data_sources.py \
		--exposure "$(ANDORRA_OUTPUTS)/exposure.csv" \
		--ground-motion earthquake-gen/outputs/andorra/ground_motion_fault-mw7.csv \
		--resistance "$(AND_VULNERABILITY)" \
		--taxonomy-map "$(ANDORRA_OUTPUTS)/taxonomy_mapping.csv"
	mkdir -p build
	$(LOSS_CALCULATOR) buildingloss \
		--exposure "$(ANDORRA_OUTPUTS)/exposure.csv" \
		--ground-motion-field earthquake-gen/outputs/andorra/ground_motion_fault-mw7.csv \
		--resistance-source "$(AND_VULNERABILITY)" \
		--taxonomy-map "$(ANDORRA_OUTPUTS)/taxonomy_mapping.csv" \
		--output-filepath build/andorra-fault-mw7-loss.csv \
		--assessment-type andorra_fault_mw7_openquake \
		--hazard-source AND_fault_mw7_openquake,earthquake
	$(MAKE) andorra-workshop-plots

andorra-openquake-hazard: openquake-check
	$(PYTHON) earthquake-gen/run.py andorra --oq "$(OPENQUAKE)"
	cp earthquake-gen/outputs/andorra/ground_motion_mw6.csv \
		earthquake-gen/outputs/andorra/ground_motion_mw6.metadata.json "$(ANDORRA_HAZARD)"
	cp earthquake-gen/outputs/andorra/ground_motion_mw7.csv \
		earthquake-gen/outputs/andorra/ground_motion_mw7.metadata.json "$(ANDORRA_HAZARD)"
	cp earthquake-gen/outputs/andorra/ground_motion_mw8.csv \
		earthquake-gen/outputs/andorra/ground_motion_mw8.metadata.json "$(ANDORRA_HAZARD)"

andorra-reproduce: check-data-sources andorra-openquake-hazard run-andorra-risk scenario-report

run: check-data-sources
	mkdir -p "$(dir $(OUTPUT))"
	$(LOSS_CALCULATOR) damage \
		--exposure "$(EXPOSURE)" \
		--ground-motion-field "$(GROUND_MOTION)" \
		--resistance-source "$(RESISTANCE)" \
		--taxonomy-map "$(TAXONOMY_MAP)" \
		--output-filepath "$(OUTPUT)" \
		--assessment-type "$(ASSESSMENT_SOURCE)" \
		--hazard-source "$(HAZARD_SOURCE)"

example-andorra:
	$(PYTHON) utils/summarize_exposure.py "$(AND_EXPOSURE)"

# End to end: prepare CSV inputs from the SQLite exposure, run buildingloss at
# Mw 6/7/8, refresh outputs/reference_summary.txt, upsert the run registry, and
# write dist/andorra-scenario.zip.
run-andorra-risk:
	$(PYTHON) utils/run_country_examples.py andorra

# Generic scenario driver. DIR is either a single scenario folder that holds
# data/exposure.sqlite, or a batch folder of *.sqlite databases. Runs
# prepare -> check (advisory) -> buildingloss -> summary and writes the data and
# results next to the inputs. Touches no tracked catalogue or run registry.
#   make process DIR=data/test-runs/countries
DIR ?= data/test-runs/countries
process:
	PYTHON="$(PYTHON)" bash utils/run_scenarios.sh "$(DIR)"

# Rebuild docs/workshop/hazard/registry/{runs,results}.csv (and the release
# zip) from the outputs and reference summary already on disk, without re-running
# the calculator.
scenario-registry:
	$(PYTHON) utils/run_country_examples.py andorra --from-existing

# Just repackage the latest Andorra run into dist/andorra-scenario.zip.
andorra-release:
	$(PYTHON) utils/release_bundle.py andorra

import-andorra-risk: run-andorra-risk
	$(PYTHON) oxm-web/import_risk_postgis.py \
		--results "$(ANDORRA_OUTPUTS)/structural_loss_mw$(ANDORRA_IMPORT_MW).csv" \
		--taxonomy-map "$(ANDORRA_OUTPUTS)/taxonomy_mapping.csv" \
		--asset-vulnerability-map "$(ANDORRA_OUTPUTS)/asset_vulnerability.csv" \
		--scenario-id andorra-mw$(ANDORRA_IMPORT_MW)-synthetic \
		--iso3 AND \
		--name "Andorra Mw $(ANDORRA_IMPORT_MW).0 synthetic scenario" \
		--magnitude $(ANDORRA_IMPORT_MW).0 \
		--epicenter-lon 1.5218 \
		--epicenter-lat 42.5078 \
		--vulnerability-source \
		"GEM Global Vulnerability Model, Europe/Andorra, downloaded 2026-08-29"

web-up:
	$(MAKE) -C web up

web-bootstrap:
	$(MAKE) -C web bootstrap TARGET=compose

web-status:
	$(MAKE) -C web ps

web-logs:
	$(MAKE) -C web logs

web-down:
	$(MAKE) -C web down

web-serve:
	$(MAKE) -C web web TARGET=compose

docs:
	$(MKDOCS) build --strict

docs-serve:
	$(MKDOCS) serve

clean-example:
	$(RM) "$(OUTPUT)"

format: $(SOURCES)
	black --workers 1 --line-length $(LENGTH) $^
