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

import plot_scenario_sources as pss

VULNERABILITY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<nrml xmlns="http://openquake.org/xmlns/nrml/0.5">
<vulnerabilityModel id="vm" assetCategory="buildings" lossCategory="structural">
<description>test</description>
<vulnerabilityFunction id="CR/LFM/CDL+ERL/H:1/RES" dist="LN">
<imls imt="PGA"> 0.1 0.5 1.0 2.0 </imls>
<meanLRs> 0.0 0.2 0.6 0.9 </meanLRs>
</vulnerabilityFunction>
<vulnerabilityFunction id="MUR/LWAL/CDN+ERN/H:1/RES" dist="LN">
<imls imt="SA(0.3)"> 0.1 0.5 1.0 2.0 </imls>
<meanLRs> 0.0 0.3 0.7 0.95 </meanLRs>
</vulnerabilityFunction>
</vulnerabilityModel>
</nrml>
"""

EXPOSURE_HEADER = "id,lon,lat,taxonomy,number,structural,night,id_1,asset_count,occupancy\n"


# -------------------- geometry helpers -------------------- #


def test_convex_hull_of_square_is_the_corners():
    points = [(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)]
    hull = pss.convex_hull(points)
    assert set(hull) == {(0, 0), (1, 0), (1, 1), (0, 1)}


def test_point_in_polygon_inside_and_outside():
    square = [(0, 0), (2, 0), (2, 2), (0, 2)]
    assert pss.point_in_polygon(1, 1, square) is True
    assert pss.point_in_polygon(3, 1, square) is False


def test_haversine_km_matches_prepare_country_scenario():
    assert pss.haversine_km(0.0, 0.0, 1.0, 1.0) == pytest.approx(157.2, abs=1.0)


def test_interp_clamps_and_interpolates():
    xs, ys = [0.0, 1.0, 2.0], [0.0, 10.0, 20.0]
    assert pss._interp(xs, ys, -1.0) == 0.0
    assert pss._interp(xs, ys, 5.0) == 20.0
    assert pss._interp(xs, ys, 0.5) == pytest.approx(5.0)


# -------------------- loaders -------------------- #


def test_load_vulnerability_reads_imt_and_curves(tmp_path):
    path = tmp_path / "vulnerability_structural.xml"
    path.write_text(VULNERABILITY_XML)
    functions = pss.load_vulnerability(str(path))
    assert set(functions) == {"CR/LFM/CDL+ERL/H:1/RES", "MUR/LWAL/CDN+ERN/H:1/RES"}
    assert functions["CR/LFM/CDL+ERL/H:1/RES"]["imt"] == "PGA"
    assert functions["CR/LFM/CDL+ERL/H:1/RES"]["lr"][-1] == pytest.approx(0.9)


def test_load_ground_motion_extracts_gmv_columns(tmp_path):
    path = tmp_path / "ground_motion_mw6.csv"
    path.write_text("lon,lat,gmv_PGA,gmv_SA(0.3)\n1.0,42.0,0.3,0.4\n1.1,42.1,0.5,0.6\n")
    label, nodes, imts = pss.load_ground_motion(str(path))
    assert label == "mw6"
    assert imts == ["PGA", "SA(0.3)"]
    assert nodes[0]["PGA"] == pytest.approx(0.3)


# -------------------- end to end -------------------- #


@pytest.fixture
def scenario(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / "vulnerability_structural.xml").write_text(VULNERABILITY_XML)
    (inputs / "taxonomy_mapping.csv").write_text(
        "taxonomy,conversion\n"
        "CR/CDL+ERL/H:1/RES,CR/LFM/CDL+ERL/H:1/RES\n"
        "MUR/CDN+ERN/H:1/RES,MUR/LWAL/CDN+ERN/H:1/RES\n"
    )
    rows = []
    for index in range(12):
        lon = 1.40 + 0.01 * index
        lat = 42.40 + 0.01 * index
        occupancy = "RES" if index % 2 else "COM"
        taxonomy = "CR/CDL+ERL/H:1/RES" if index % 2 else "MUR/CDN+ERN/H:1/RES"
        rows.append(
            f"e{index},{lon},{lat},{taxonomy},{2 + index},"
            f"{1000 * (index + 1)},{index},{index},3,{occupancy}"
        )
    (inputs / "exposure.csv").write_text(EXPOSURE_HEADER + "\n".join(rows) + "\n")
    for magnitude, scale in ((6, 0.3), (7, 0.45)):
        grid = ["lon,lat,gmv_PGA,gmv_SA(0.3)"]
        for x in range(4):
            for y in range(4):
                grid.append(f"{1.36 + 0.06 * x},{42.36 + 0.06 * y},{scale},{scale * 1.5}")
        (inputs / f"ground_motion_mw{magnitude}.csv").write_text("\n".join(grid) + "\n")
    return tmp_path


def test_main_writes_every_panel(scenario, tmp_path, monkeypatch, capsys):
    out = tmp_path / "diag"
    monkeypatch.setattr(
        "sys.argv",
        ["plot_scenario_sources.py", "--scenario-dir", str(scenario), "--out", str(out)],
    )
    pss.main()
    written = sorted(path.name for path in out.glob("*.png"))
    assert written == [
        "01_exposure_map.png",
        "02_night_per_building.png",
        "03_structural_value.png",
        "04_taxonomy_composition.png",
        "05_vulnerability_curves.png",
        "06_coverage_matrix.png",
        "07_choose_function_probe.png",
        "08_ground_motion_decay.png",
        "09_spectral_ratio.png",
        "10_ground_motion_fields.png",
    ]
    assert "PRE-FLIGHT FLAGS" in capsys.readouterr().out


def test_main_flags_unmapped_taxonomy(scenario, tmp_path, monkeypatch):
    inputs = scenario / "inputs"
    (inputs / "taxonomy_mapping.csv").write_text(
        "taxonomy,conversion\nCR/CDL+ERL/H:1/RES,CR/LFM/CDL+ERL/H:1/RES\n"
    )
    out = tmp_path / "diag"
    monkeypatch.setattr(
        "sys.argv",
        [
            "plot_scenario_sources.py",
            "--scenario-dir",
            str(scenario),
            "--out",
            str(out),
            "--strict",
        ],
    )
    with pytest.raises(SystemExit) as raised:
        pss.main()
    assert raised.value.code == 1
