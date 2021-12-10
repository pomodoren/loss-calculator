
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
    """Downloads a quakeml example from `EXAMPLE_URL` and yields that."""
    yield requests.get(EXAMPLE_URL).text


@pytest.skip()
def test_endpoint(quakeml_example):
    # quakeml_example = quakeml_example.encode("utf-32")
    client.post("/loss", data={"request": quakeml_example})
