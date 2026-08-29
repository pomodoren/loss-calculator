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

import prepare_country_scenario as pcs


def test_standard_taxonomy_drops_lateral_load_system():
    assert pcs.standard_taxonomy("CR/LFINF/CDL+ERL/H:2/RES") == "CR/CDL+ERL/H:2/RES"


@pytest.mark.parametrize(
    "value, expected",
    [
        ("RES", "RES"),
        ("IND2", "IND"),
        ("AGR", "IND"),
        ("COM", "COM"),
        (None, "COM"),
    ],
)
def test_occupancy_group(value, expected):
    assert pcs.occupancy_group(value) == expected


def test_haversine_km_zero_for_same_point():
    assert pcs.haversine_km(7.42, 43.74, 7.42, 43.74) == pytest.approx(0.0, abs=1e-9)


def test_haversine_km_known_distance():
    # ~157 km between (0,0) and (1,1) on a sphere of radius 6371 km.
    assert pcs.haversine_km(0.0, 0.0, 1.0, 1.0) == pytest.approx(157.2, abs=1.0)


def test_scenario_motion_decays_with_distance():
    epicentre = (7.42, 43.74)
    near = pcs.scenario_motion(7.42, 43.74, epicentre, 6.0)
    far = pcs.scenario_motion(9.0, 45.0, epicentre, 6.0)
    assert len(near) == 4
    assert all(component > 0 for component in near)
    assert near[0] <= 0.65  # PGA cap
    assert near[0] > far[0]


def test_load_functions_returns_sorted_ids(andorra_vulnerability_xml):
    functions = pcs.load_functions(str(andorra_vulnerability_xml))
    assert functions == sorted(functions)
    assert len(functions) > 0
    assert all("/" in function_id for function_id in functions)


def test_load_functions_for_every_country(country_vulnerability_xml):
    functions = pcs.load_functions(str(country_vulnerability_xml))
    assert len(functions) > 0
    assert all("vulnerabilityFunction" not in fid for fid in functions)


def test_choose_function_prefers_matching_material_and_use(andorra_vulnerability_xml):
    functions = pcs.load_functions(str(andorra_vulnerability_xml))
    taxonomy = {"MAT": "CR", "OCC": "RES", "LLR": "LFINF"}
    chosen = pcs.choose_function(taxonomy, functions)
    assert chosen in functions
    assert chosen.endswith("/RES")


def test_choose_function_raises_on_empty_function_list():
    with pytest.raises(ValueError):
        pcs.choose_function({"MAT": "CR", "OCC": "RES"}, [])
