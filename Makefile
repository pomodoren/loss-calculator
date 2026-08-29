SOURCES := losscalculator tests utils/preprocessor.py setup.py
LENGTH := 96

PYTHON ?= python3
LOSS_CALCULATOR ?= $(PYTHON) main.py
MKDOCS ?= $(PYTHON) -m mkdocs

EXAMPLE_DIR := docs/examples/example_tile/damage_calculation
EXPOSURE ?= docs/examples/example_tile/preprocessing/reference_exposure_tile.db
GROUND_MOTION ?= $(EXAMPLE_DIR)/data/ground_motion_field.csv
RESISTANCE ?= $(EXAMPLE_DIR)/data/fragility_ESRM20_various_IM.xml
TAXONOMY_MAP ?= $(EXAMPLE_DIR)/data/esrm20_exposure_vulnerability_mapping.csv
OUTPUT ?= build/example_tile_damage.db
ASSESSMENT_SOURCE ?= make_example_$(shell date +%Y%m%d_%H%M%S)
HAZARD_SOURCE ?= Example_tile_M0_2025.01.01,earthquake

# The Andorra scenario lives under docs/examples/countries/andorra/. The source
# exposure.sqlite is git-ignored; drop it in place before running these targets.
COUNTRIES_DIR := docs/examples/countries
AND_EXPOSURE ?= $(COUNTRIES_DIR)/andorra/data/exposure.sqlite
ANDORRA_OUTPUTS := $(COUNTRIES_DIR)/andorra/outputs
# The scenario runs at Mw 6, 7 and 8; pick which one import-andorra-risk loads.
ANDORRA_IMPORT_MW ?= 7

.PHONY: check check-code check-data-sources test format run example-andorra \
	run-andorra-risk scenario-registry andorra-release import-andorra-risk \
	web-serve docs docs-serve clean-example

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

# Rebuild docs/examples/countries/registry/{runs,results}.csv (and the release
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

web-serve:
	cd oxm-web && $(PYTHON) -m oxm_web

docs:
	$(MKDOCS) build --strict

docs-serve:
	$(MKDOCS) serve

clean-example:
	$(RM) "$(OUTPUT)"

format: $(SOURCES)
	black --workers 1 --line-length $(LENGTH) $^
