import csv
import xml.etree.ElementTree as ET

import pytest

import generate


def test_config_contains_all_city_scenarios():
    assert set(generate.load_scenarios()) == {
        "andorra",
        "durres",
        "hiroshima",
        "tokyo",
        "istanbul",
    }


def test_prepare_writes_valid_nrml_jobs_and_81_sites(tmp_path):
    scenarios = generate.load_scenarios()
    for slug, config in scenarios.items():
        generate.prepare(slug, config, root=tmp_path)
        scenario = tmp_path / slug
        with (scenario / "sites.csv").open(newline="") as source:
            assert len(list(csv.DictReader(source))) == 81
        for event in config["events"]:
            event_id = event["id"]
            ET.parse(scenario / f"rupture_{event_id}.xml")
            job = (scenario / f"job_{event_id}.ini").read_text()
            assert f"gsim = {config['gsim']}" in job
            assert "PGA, SA(0.3), SA(0.6), SA(1.0)" in job


def test_rupture_scaling_is_explicit_and_validated():
    assert generate.rupture_length_km(7, "reverse") != pytest.approx(
        generate.rupture_length_km(7, "generic")
    )
    with pytest.raises(ValueError, match="unsupported"):
        generate.rupture_length_km(7, "invented")


def test_andorra_fault_event_uses_catalog_geometry_and_properties():
    config = generate.load_scenarios()["andorra"]
    event = next(item for item in config["events"] if item["id"] == "fault-mw7")
    resolved = generate.resolve_event(config, event)

    assert resolved["fault_id"] == "EUR_FRCS007"
    assert resolved["fault_catalog"] == "SHARE"
    assert resolved["dip"] == 60
    assert resolved["rake"] == -70
    assert resolved["upper_depth"] == 1
    assert resolved["lower_depth"] == 15
    assert len(resolved["trace"]) > 2
    length = generate._cumulative_distances(resolved["trace"])[-1]
    # Segment interpolation is performed in lon/lat while segment lengths use
    # each segment's mean latitude, so allow sub-metre numerical discrepancy.
    assert length == pytest.approx(generate.rupture_length_km(7), abs=0.001)


def test_fault_event_is_written_as_a_curved_simple_fault(tmp_path):
    config = generate.load_scenarios()["andorra"]
    event = next(item for item in config["events"] if item["id"] == "fault-mw7")
    root = ET.fromstring(generate.rupture_xml(config, event))
    namespace = {
        "nrml": "http://openquake.org/xmlns/nrml/0.5",
        "gml": "http://www.opengis.net/gml",
    }
    positions = root.find(".//gml:posList", namespace).text.split()
    assert len(positions) > 4
    assert root.find(".//nrml:dip", namespace).text == "60"
    assert root.find(".//nrml:rake", namespace).text == "-70"
