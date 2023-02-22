#!/usr/bin/python3

# Copyright (c) 2021:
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

import os

import pytest as pytest

from losscalculator.ground_motion import GMField
import numpy as np


@pytest.fixture
def demo_ground_motion_field(pytestconfig):
    input_file = (
        pytestconfig.rootdir
        / "examples/example_tile/damage_calculation/data/ground_motion_field.csv"
    )
    ground_motion_field = GMField.load_openquake_gmf(input_file)
    yield ground_motion_field


def test_ground_motion_properties(demo_ground_motion_field):
    assert isinstance(demo_ground_motion_field.im_types, list)
    assert len(demo_ground_motion_field.im_types) > 1
    assert isinstance(demo_ground_motion_field.data, np.ndarray)


def test_csv_writer(demo_ground_motion_field, tmp_path):
    out_filepath = tmp_path / "test-output.csv"
    demo_ground_motion_field.save_to_csv(out_filepath=out_filepath)
    assert os.path.exists(out_filepath)
