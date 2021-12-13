import requests
import pytest
from fastapi.testclient import TestClient

from losscalculator.api import app

client = TestClient(app)

EXAMPLE_URL = (
    "https://git.gfz-potsdam.de/marius/lexis-scenario-examples/-/raw/master/coquimbo.quakeml"
)


@pytest.fixture
def quakeml_example():
    """Downloads a QuakeML example from `EXAMPLE_URL` and yields that."""
    yield requests.get(EXAMPLE_URL).text


def test_endpoint(quakeml_example):
    # as long as no shakemap service is connected at test time, this has to fail.
    response = client.post("/loss", data={"request": quakeml_example})

    assert "Loss calculator failed to connect to shakemap service" in response.text
