#!/usr/bin/env python3

# Copyright (c) 2025:
#   Helmholtz-Zentrum Potsdam Deutsches GeoForschungsZentrum GFZ
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or (at
# your option) any later version.
#
# This program is distributed in the hope that it will be useful, but
# WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see http://www.gnu.org/licenses/.

import pytest

import scenario_report as sr

VULNERABILITY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<nrml xmlns="http://openquake.org/xmlns/nrml/0.5">
<vulnerabilityModel id="vulnerability_model" assetCategory="buildings" lossCategory="structural">
<vulnerabilityFunction id="CR/LFM/CDL+ERL/H:1/RES" dist="LN">
<imls imt="PGA"> 0.1 0.5 1.0 2.0 </imls>
<meanLRs> 0.0 0.2 0.6 0.9 </meanLRs>
</vulnerabilityFunction>
<vulnerabilityFunction id="MUR/LWAL/CDN+ERN/H:1/COM" dist="LN">
<imls imt="PGA"> 0.1 0.5 1.0 2.0 </imls>
<meanLRs> 0.0 0.3 0.7 0.95 </meanLRs>
</vulnerabilityFunction>
</vulnerabilityModel>
</nrml>
"""

EXPOSURE_HEADER = "id,lon,lat,taxonomy,number,structural,night,id_1,asset_count,occupancy\n"


@pytest.fixture
def paths(tmp_path):
    (tmp_path / "vulnerability_structural.xml").write_text(VULNERABILITY_XML)
    (tmp_path / "taxonomy_mapping.csv").write_text(
        "taxonomy,conversion\n"
        "CR/CDL+ERL/H:1/RES,CR/LFM/CDL+ERL/H:1/RES\n"
        "MUR/CDN+ERN/H:1/COM,MUR/LWAL/CDN+ERN/H:1/COM\n"
    )
    rows = []
    for index in range(10):
        lon = 1.42 + 0.01 * index
        lat = 42.44 + 0.01 * index
        if index % 2:
            taxonomy, occupancy, night = "CR/CDL+ERL/H:1/RES", "RES", 4.0
        else:
            taxonomy, occupancy, night = "MUR/CDN+ERN/H:1/COM", "COM", 9.0
        rows.append(
            f"e{index},{lon},{lat},{taxonomy},{index + 1},"
            f"{1000 * (index + 1)},{night},{index},2,{occupancy}"
        )
    (tmp_path / "exposure.csv").write_text(EXPOSURE_HEADER + "\n".join(rows) + "\n")
    grid = ["lon,lat,gmv_PGA,gmv_SA(0.3)"]
    for x in range(4):
        for y in range(4):
            grid.append(f"{1.40 + 0.06 * x},{42.42 + 0.06 * y},0.4,0.6")
    (tmp_path / "ground_motion_mw6.csv").write_text("\n".join(grid) + "\n")
    return {
        "exposure": str(tmp_path / "exposure.csv"),
        "ground_motion": [str(tmp_path / "ground_motion_mw6.csv")],
        "vulnerability": str(tmp_path / "vulnerability_structural.xml"),
        "taxonomy_map": str(tmp_path / "taxonomy_mapping.csv"),
    }


@pytest.fixture
def scenario(paths):
    return sr.load_scenario(**paths)


def test_load_scenario_populates_every_field(scenario):
    assert len(scenario.exposure) == 10
    assert [label for label, _, _ in scenario.ground_motions] == ["mw6"]
    assert "CR/LFM/CDL+ERL/H:1/RES" in scenario.vulnerability
    assert scenario.taxonomy_map["CR/CDL+ERL/H:1/RES"] == "CR/LFM/CDL+ERL/H:1/RES"
    assert len(scenario.epicentre) == 2


def test_summary_stats_has_expected_keys(scenario):
    stats = sr.summary_stats(scenario)
    assert stats["exposure rows"] == "10"
    assert stats["intensity measure types"] == "PGA, SA(0.3)"


def test_summary_and_checks_explain_population_discrepancy(paths):
    scenario = sr.load_scenario(
        **paths,
        metadata={
            "reference_population": 100,
            "reference_population_label": "dated official estimate",
            "currency": "EUR (illustrative)",
        },
    )
    stats = sr.summary_stats(scenario)
    assert "population discrepancy" in stats
    assert "EUR" in stats["total structural value"]
    assert any("differs from" in item.title for item in sr.run_checks(scenario))


def test_vulnerability_notes_describe_used_curves(scenario):
    notes = sr.vulnerability_notes(scenario)
    assert any("mapped exposure" in note and "mean LR" in note for note in notes)
    assert "Functions used" in sr.vulnerability_notes_html(scenario)


def test_run_checks_flags_backwards_night_occupancy(scenario):
    findings = sr.run_checks(scenario)
    night = [f for f in findings if "night" in f.title.lower()]
    assert night and night[0].severity == "serious"
    # findings come back most-severe first
    assert [f.rank for f in findings] == sorted(f.rank for f in findings)


def test_run_checks_flags_unmapped_taxonomy(paths, tmp_path):
    (tmp_path / "taxonomy_mapping.csv").write_text(
        "taxonomy,conversion\nCR/CDL+ERL/H:1/RES,CR/LFM/CDL+ERL/H:1/RES\n"
    )
    findings = sr.run_checks(sr.load_scenario(**paths))
    unmapped = [f for f in findings if "missing from the taxonomy map" in f.title]
    assert unmapped and unmapped[0].severity == "critical"


def test_run_checks_flags_exposure_outside_hull(paths):
    with open(paths["exposure"], "a", encoding="utf-8") as handle:
        handle.write("far,9.0,49.0,CR/CDL+ERL/H:1/RES,1,1000,4,99,2,RES\n")
    findings = sr.run_checks(sr.load_scenario(**paths))
    outside = [f for f in findings if f.area == "combination"]
    assert outside and outside[0].points == [(49.0, 9.0)]


def test_findings_table_html_renders_rows(scenario):
    html = sr.findings_table_html(sr.run_checks(scenario))
    assert "<table" in html and "what to check" in html
    assert sr.findings_table_html([]).lower().count("no issues") == 1


def test_build_map_saves_html(scenario, tmp_path):
    fmap = sr.build_map(scenario, sr.run_checks(scenario))
    out = tmp_path / "map.html"
    fmap.save(str(out))
    assert out.stat().st_size > 1000
    assert "leaflet" in out.read_text().lower()


def test_render_panels_writes_ten_pngs(scenario, tmp_path):
    panels = sr.render_panels(scenario, tmp_path / "panels")
    assert len(panels) == 10
    assert all(path.exists() for path in panels.values())
