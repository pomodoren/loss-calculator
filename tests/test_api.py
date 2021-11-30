import requests
import pytest


BASE_URL = 'http://localhost:8000/loss'
EXAMPLE_URL = "https://git.gfz-potsdam.de/marius/lexis-scenario-examples/-/raw/master/coquimbo.quakeml"


@pytest.fixture
def quakeml_example():
    with open("coquimbo.quakeml") as f:
        data = f.read()
    # data = requests.get(EXAMPLE_URL).text
    # data.encode("iso-8859-1")

    yield data


def test_endpoint(quakeml_example):
    # print(quakeml_example)
    print(type(quakeml_example))
    print(repr(quakeml_example))
    quakeml_example = quakeml_example.encode("utf-32")
    r = requests.post(BASE_URL, data={"request": quakeml_example})
    print(r.text)
