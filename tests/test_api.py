import os
import pytest
from fastapi.testclient import TestClient

from losscalculator.api import app

client = TestClient(app)

EXAMPLE_QUAKEML = (
    os.path.join("examples", "api-use", "attica.quakeml")
)


@pytest.fixture
def quakeml_example():
    """Downloads a QuakeML example from `EXAMPLE_URL` and yields that."""
    yield open(EXAMPLE_QUAKEML, 'rb')


@pytest.mark.xfail()
def test_endpoint(quakeml_example):
    # Requires shakemap service
    response = client.post("/create_and_run_scenario", data={"request": quakeml_example,
                                                             "scenario": "attica"})

    assert "Loss calculator failed to connect to shakemap service" in response.text


def test_api(quakeml_file):
    pass
