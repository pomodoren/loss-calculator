import csv
import json

import pytest

import import_gmf as oq


def test_convert_selects_one_openquake_event_and_writes_provenance(tmp_path):
    sites = tmp_path / "sitemesh.csv"
    sites.write_text("site_id,lon,lat\n0,1.5,42.5\n1,1.6,42.6\n")
    gmfs = tmp_path / "gmf-data.csv"
    gmfs.write_text(
        "rlzi,sid,eid,gmv_PGA,gmv_SA(0.3)\n"
        "0,0,10,0.10,0.20\n0,1,10,0.11,0.21\n"
        "0,0,11,0.30,0.40\n0,1,11,0.31,0.41\n"
    )
    output = tmp_path / "ground_motion.csv"

    metadata = oq.convert(gmfs, sites, output, event_id=11, realization=0)

    with output.open(newline="") as source:
        rows = list(csv.DictReader(source))
    assert rows[0] == {
        "lon": "1.5",
        "lat": "42.5",
        "gmv_PGA": "0.3",
        "gmv_SA(0.3)": "0.4",
    }
    assert metadata["hazard"]["engine"] == "OpenQuake Engine"
    sidecar = json.loads(output.with_suffix(".metadata.json").read_text())
    assert sidecar["hazard"]["event_id"] == "11"


def test_convert_rejects_an_ambiguous_openquake_export(tmp_path):
    sites = tmp_path / "sites.csv"
    sites.write_text("site_id,lon,lat\n0,1,42\n")
    gmfs = tmp_path / "gmfs.csv"
    gmfs.write_text("site_id,event_id,gmv_PGA\n0,1,0.1\n0,2,0.2\n")

    with pytest.raises(ValueError, match="select one with --event"):
        oq.convert(gmfs, sites, tmp_path / "out.csv")
