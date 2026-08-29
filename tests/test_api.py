#!/usr/bin/env python3

# Copyright (c) 2022-2025:
#   Helmholtz-Zentrum Potsdam Deutsches GeoForschungsZentrum GFZ
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at
# your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see http://www.gnu.org/licenses/.

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from losscalculator.api import app

client = TestClient(app)

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_QUAKEML = REPO_ROOT / "docs/examples/api-use/athens.quakeml"


def test_get_scenarios_returns_mapping():
    response = client.get("/get_scenarios")
    assert response.status_code == 200
    assert "scenarios" in response.json()


def test_get_exposure_model_configs_returns_mapping():
    response = client.get("/get_exposure_model_configs")
    assert response.status_code == 200
    assert "exposure_model_configs" in response.json()


def test_get_scenario_database_unknown_scenario():
    response = client.get("/get_scenario_database", params={"scenario": "does-not-exist"})
    assert response.status_code == 500
    assert "does not exist" in response.text


@pytest.fixture
def quakeml_example():
    """Yield the bundled QuakeML example used by the scenario endpoints."""
    with EXAMPLE_QUAKEML.open("rb") as handle:
        yield handle


def test_quakeml_example_is_available(quakeml_example):
    assert quakeml_example.read(5) == b"<?xml"


@pytest.mark.xfail(reason="requires a reachable ShakeMap service", strict=False)
def test_create_and_run_scenario_needs_shakemap_service(quakeml_example):
    response = client.post(
        "/create_and_run_scenario",
        params={"magnitude": 6.0, "depth": 10.0, "longitude": 23.7, "latitude": 38.0},
        content=quakeml_example.read(),
    )
    assert response.status_code == 200
