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

import check_data_sources as cds

EXPOSURE_HEADER = "id,lon,lat,taxonomy,number,structural,night,id_1,occupancy\n"


# -------------------- require_file -------------------- #


def test_require_file_missing(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        cds.require_file(tmp_path / "nope.csv", "Thing", {".csv"})


def test_require_file_wrong_suffix(tmp_path):
    path = tmp_path / "thing.txt"
    path.write_text("x")
    with pytest.raises(ValueError, match="extensions"):
        cds.require_file(path, "Thing", {".csv"})


def test_require_file_empty(tmp_path):
    path = tmp_path / "thing.csv"
    path.write_text("")
    with pytest.raises(ValueError, match="is empty"):
        cds.require_file(path, "Thing", {".csv"})


def test_require_file_ok(tmp_path):
    path = tmp_path / "thing.csv"
    path.write_text("a,b\n1,2\n")
    assert cds.require_file(path, "Thing", {".csv"}) == path


# -------------------- exposure -------------------- #


def test_check_exposure_csv_ok(tmp_path, capsys):
    path = tmp_path / "exposure.csv"
    path.write_text(EXPOSURE_HEADER + "a,1.0,2.0,CR/H:1,3,4,5,6,RES\n")
    cds.check_exposure(str(path))
    assert "OK exposure" in capsys.readouterr().out


def test_check_exposure_csv_missing_columns(tmp_path):
    path = tmp_path / "exposure.csv"
    path.write_text("id,lon,lat\na,1.0,2.0\n")
    with pytest.raises(ValueError, match="missing columns"):
        cds.check_exposure(str(path))


def test_check_exposure_database_ok(tile_exposure_db, capsys):
    cds.check_exposure(str(tile_exposure_db))
    assert "OK exposure" in capsys.readouterr().out


def test_check_exposure_share_database_ok(andorra_exposure_db, capsys):
    cds.check_exposure(str(andorra_exposure_db))
    assert "OK exposure" in capsys.readouterr().out


# -------------------- ground motion -------------------- #


def test_check_ground_motion_example_ok(ground_motion_csv, capsys):
    cds.check_ground_motion(str(ground_motion_csv))
    assert "OK ground motion" in capsys.readouterr().out


def test_check_ground_motion_requires_lon_lat(tmp_path):
    path = tmp_path / "gmf.csv"
    path.write_text("x,y,gmv_PGA\n1,2,0.1\n")
    with pytest.raises(ValueError, match="lon and lat"):
        cds.check_ground_motion(str(path))


def test_check_ground_motion_requires_gmv_column(tmp_path):
    path = tmp_path / "gmf.csv"
    path.write_text("lon,lat,PGA\n1,2,0.1\n")
    with pytest.raises(ValueError, match="gmv_ column"):
        cds.check_ground_motion(str(path))


# -------------------- resistance -------------------- #


def test_check_resistance_xml_ok(fragility_xml, capsys):
    cds.check_resistance(str(fragility_xml))
    assert "OK resistance" in capsys.readouterr().out


def test_check_resistance_directory_with_csv(tmp_path, capsys):
    (tmp_path / "func.csv").write_text("PGA,slight\n0.1,0.0\n")
    cds.check_resistance(str(tmp_path))
    assert "OK resistance" in capsys.readouterr().out


def test_check_resistance_empty_directory(tmp_path):
    with pytest.raises(ValueError, match="no CSV files"):
        cds.check_resistance(str(tmp_path))


# -------------------- taxonomy map -------------------- #


def test_check_taxonomy_map_ok(taxonomy_map_csv, capsys):
    cds.check_taxonomy_map(str(taxonomy_map_csv))
    assert "OK taxonomy map" in capsys.readouterr().out


def test_check_taxonomy_map_without_taxonomy_column(tmp_path):
    path = tmp_path / "map.csv"
    path.write_text("conversion,weight\nCR_H1,1.0\n")
    with pytest.raises(ValueError, match="taxonomy column"):
        cds.check_taxonomy_map(str(path))
