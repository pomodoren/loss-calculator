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

import summarize_exposure as se


def test_identify_schema_exposure_share():
    tables = {"assets", "entities", "entity_assets", "taxonomies", "extra"}
    assert se.identify_schema(tables) == "exposure-share"


def test_identify_schema_legacy_calculator():
    assert se.identify_schema({"Asset", "Entity", "Taxonomy"}) == "legacy calculator"


def test_identify_schema_unknown():
    assert se.identify_schema({"foo", "bar"}) is None


def test_summarize_missing_database(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        se.summarize(tmp_path / "absent.sqlite")


def test_summarize_reports_legacy_schema_and_integrity(tile_exposure_db, capsys):
    se.summarize(str(tile_exposure_db))
    out = capsys.readouterr().out
    assert "Schema: legacy calculator" in out
    assert "Integrity: ok" in out
    assert "Entities:" in out


def test_summarize_reports_exposure_share_schema(andorra_exposure_db, capsys):
    se.summarize(str(andorra_exposure_db))
    out = capsys.readouterr().out
    assert "Schema: exposure-share" in out
    assert "Integrity: ok" in out
    assert "Countries:" in out
