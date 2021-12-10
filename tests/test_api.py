import requests
import pytest


BASE_URL = "http://localhost:8000/loss"
EXAMPLE_URL = (
    "https://git.gfz-potsdam.de/marius/lexis-scenario-examples/-/raw/master/coquimbo.quakeml"
)


@pytest.fixture
def quakeml_example():
    yield requests.get(EXAMPLE_URL).text


def test_endpoint(quakeml_example):
    quakeml_example = quakeml_example.encode("utf-32")
    r = requests.post(BASE_URL, data={"request": quakeml_example})
    assert r.text
