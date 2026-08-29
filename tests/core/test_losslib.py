#!/usr/bin/env python3

# Copyright (c) 2022-2025:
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

import datetime
import sqlite3

import pytest

from losscalculator.core.losslib import LossLib, read_mapping_file


@pytest.fixture
def loss_lib():
    """A LossLib on a plain in-memory database.

    A dummy ``HazardFieldNode`` table is pre-created so ``create_tables`` skips the
    SpatiaLite-only geometry-column branch and the rest of the schema can be built
    without the extension.
    """
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE HazardFieldNode (id INTEGER PRIMARY KEY)")
    library = LossLib(connection)
    library.create_tables()
    yield library
    connection.close()


def table_names(connection):
    return {
        row[0]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }


def test_create_tables_builds_result_schema(loss_lib):
    names = table_names(loss_lib.connection)
    assert {
        "ImpactRatio",
        "MetadataImpact",
        "HazardSource",
        "IntensityType",
        "HazardFieldIntensity",
        "BuildingLoss",
        "HumanLoss",
    } <= names


def test_create_tables_is_idempotent(loss_lib):
    loss_lib.create_tables()  # must not raise on a second run
    assert "ImpactRatio" in table_names(loss_lib.connection)


def test_insert_metadata_impact_writes_row(loss_lib):
    loss_lib.insert_metadata_impact(
        assessment_source="run-1",
        command="damage",
        start_time=datetime.datetime(2026, 1, 1, 10, 0, 0),
        end_time=datetime.datetime(2026, 1, 1, 10, 5, 0),
        hazard_source="Test_M6.0,earthquake",
        ground_motion_field="gmf.csv",
        exposure="exposure.db",
        resistance_source="fragility.xml",
        interpolation_method="linear",
        spatialite_extension="mod_spatialite",
    )
    row = loss_lib.connection.execute(
        "SELECT assessment_source, command, usgs_shakemap_HDF, use_avg_sa FROM MetadataImpact"
    ).fetchone()
    assert row == ("run-1", "damage", 0, 0)


def test_bulk_insert_impact_ratios_damage_and_loss(loss_lib):
    loss_lib.bulk_insert_impact_ratios(
        [
            ("damage", 1, 7, 3, [0.6, 0.2, 0.1, 0.07, 0.03]),
            ("buildingloss", 2, 8, 3, [0.42]),
        ]
    )
    rows = dict(
        loss_lib.connection.execute(
            "SELECT entity_id, complete_ratio FROM ImpactRatio WHERE entity_id = 1"
        ).fetchall()
    )
    assert rows[1] == pytest.approx(0.03)
    loss_value = loss_lib.connection.execute(
        "SELECT buildingloss_ratio FROM ImpactRatio WHERE entity_id = 2"
    ).fetchone()[0]
    assert loss_value == pytest.approx(0.42)


@pytest.mark.parametrize(
    "insert, message",
    [
        (("damage", 1, 1, 1, [0.1, 0.2]), "Damage requires 5 values"),
        (("humanloss", 1, 1, 1, [0.1, 0.2]), "humanloss requires 1 value"),
        (("unknown", 1, 1, 1, [0.1]), "Unknown command"),
    ],
)
def test_bulk_insert_impact_ratios_validates_payload(loss_lib, insert, message):
    with pytest.raises(ValueError, match=message):
        loss_lib.bulk_insert_impact_ratios([insert])


def test_insert_impact_ratio_upserts(loss_lib):
    loss_lib.insert_impact_ratio(5, 9, 2, [0.1], "humanloss")
    loss_lib.insert_impact_ratio(5, 9, 2, [0.25], "humanloss")  # same PK -> update
    value = loss_lib.connection.execute(
        "SELECT humanloss_ratio FROM ImpactRatio WHERE entity_id = 5 AND taxonomy_id = 9"
    ).fetchone()[0]
    assert value == pytest.approx(0.25)


def test_read_mapping_file(tmp_path):
    path = tmp_path / "mapping.csv"
    path.write_text("taxonomy,conversion\nCR/LFM+CDN/H:1,CR_LFM-CDN_H1\nMUR/H:2,MUR_H2\n")
    assert read_mapping_file(str(path)) == {
        "CR/LFM+CDN/H:1": "CR_LFM-CDN_H1",
        "MUR/H:2": "MUR_H2",
    }
