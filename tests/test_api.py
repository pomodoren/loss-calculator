import requests

BASE_URL = 'http://localhost:8000/loss'


def test_endpoint():

    r = requests.post(BASE_URL, data={"request": "asdf"})
    print(r.text)
