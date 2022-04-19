import requests

"""Endpoint tests of the api. As a starting point just check the returned code is 200"""


def test_hello_endpoint():
    result = requests.get("http://localhost:8000/")
    assert result.status_code == 200


def test_damage_report_endpoint():
    result = requests.get("http://localhost:8000/damage-report", params=dict(
        latitude_min=1,
        latitude_max=2,
        longitude_min=3,
        longitude_max=4,
    ))
    assert result.status_code == 200
