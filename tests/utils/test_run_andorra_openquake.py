from pathlib import Path
import json

import pytest

import run as runner


def test_new_export_returns_only_new_matching_file(tmp_path):
    old = tmp_path / "gmf-data_4.csv"
    old.touch()
    new = tmp_path / "gmf-data_5.csv"
    new.touch()
    assert runner._new_export(tmp_path, "gmf-data_*.csv", {old}) == new


@pytest.mark.parametrize("names", [[], ["gmf-data_5.csv", "gmf-data_6.csv"]])
def test_new_export_rejects_missing_or_ambiguous_exports(tmp_path, names):
    for name in names:
        (tmp_path / name).touch()
    with pytest.raises(RuntimeError, match="expected one new"):
        runner._new_export(tmp_path, "gmf-data_*.csv", set())


def test_config_is_local_and_serial(tmp_path):
    config = runner._config(tmp_path)
    text = Path(config).read_text()
    assert f"file = {tmp_path / 'db.sqlite3'}" in text
    assert "oq_distribute = no" in text
    assert "serialize_jobs = 1" in text


def test_enrich_metadata_records_scenario_assumptions(tmp_path):
    output = tmp_path / "ground_motion_mw6.5.csv"
    sidecar = output.with_suffix(".metadata.json")
    sidecar.write_text('{"hazard": {"engine": "OpenQuake Engine"}}')
    scenario = {
        "name": "Hiroshima",
        "center": [132.4553, 34.3853],
        "gsim": "MorikawaFujiwara2013Crustal",
        "vs30": 760,
        "z1pt4": 250,
    }
    event = {"id": "mw6.5", "magnitude": 6.5, "rake": 0, "dip": 90}
    runner._enrich_metadata(output, "hiroshima", scenario, event)
    hazard = json.loads(sidecar.read_text())["hazard"]
    assert hazard["scenario"] == "hiroshima"
    assert hazard["gsim"] == "MorikawaFujiwara2013Crustal"
    assert hazard["z1pt4_m"] == 250
