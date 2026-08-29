#!/usr/bin/python3

# Copyright (c) 2021-2025:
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

import numpy as np
import pandas as pd
import pytest

from losscalculator.core.ground_motion import GMField, get_full_gm_field


@pytest.fixture
def demo_ground_motion_field(ground_motion_csv):
    return GMField.load_openquake_gmf(str(ground_motion_csv))


@pytest.fixture
def unit_square_field():
    """A 2x2 ground-motion grid with one intensity type rising to the NE corner."""
    data = np.array(
        [
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 1.0],
            [0.0, 1.0, 1.0],
            [1.0, 1.0, 2.0],
        ]
    )
    return GMField(data=data, im_types=["PGA"], header=["lon", "lat", "PGA"])


# -------------------- loading / round-trip -------------------- #


def test_ground_motion_properties(demo_ground_motion_field):
    assert demo_ground_motion_field.im_types == ["PGA", "SA(0.3)", "SA(0.6)", "SA(1.0)"]
    assert isinstance(demo_ground_motion_field.data, np.ndarray)
    assert demo_ground_motion_field.data.shape[1] == 6  # lon, lat + 4 intensity types


def test_load_openquake_gmf_strips_gmv_prefix(demo_ground_motion_field):
    assert all(not name.startswith("gmv_") for name in demo_ground_motion_field.header)


def test_csv_writer_creates_file(demo_ground_motion_field, tmp_path):
    out_filepath = tmp_path / "test-output.csv"
    demo_ground_motion_field.save_to_csv(out_filepath=out_filepath)
    assert os.path.exists(out_filepath)


def test_save_then_load_round_trips_values(demo_ground_motion_field, tmp_path):
    out_filepath = tmp_path / "round-trip.csv"
    demo_ground_motion_field.save_to_csv(out_filepath=str(out_filepath))
    reloaded = GMField.load_openquake_gmf(str(out_filepath))
    assert reloaded.im_types == demo_ground_motion_field.im_types
    np.testing.assert_allclose(reloaded.data, demo_ground_motion_field.data, rtol=1e-6)


# -------------------- interpolation -------------------- #


def test_get_full_gm_field_bilinear_centre(unit_square_field):
    entities = np.array([[0.5, 0.5, 42.0]])  # lon, lat, entity_id
    result = get_full_gm_field(unit_square_field, entities, method="linear")
    assert result.shape == (1, 4)  # lon, lat, id, PGA
    assert result[0, 2] == 42.0
    assert result[0, 3] == pytest.approx(1.0)


def test_get_full_gm_field_handles_multiple_intensity_types():
    data = np.array(
        [
            [0.0, 0.0, 0.0, 10.0],
            [1.0, 0.0, 1.0, 11.0],
            [0.0, 1.0, 1.0, 11.0],
            [1.0, 1.0, 2.0, 12.0],
        ]
    )
    field = GMField(
        data=data, im_types=["PGA", "SA(0.3)"], header=["lon", "lat", "PGA", "SA(0.3)"]
    )
    entities = np.array([[0.5, 0.5, 1.0]])
    result = get_full_gm_field(field, entities)
    assert result[0, 3] == pytest.approx(1.0)
    assert result[0, 4] == pytest.approx(11.0)


def test_filter_csv_exposure_to_gmf_keeps_only_points_in_hull(unit_square_field):
    exposure = pd.DataFrame(
        {
            "id": ["in", "edge", "out"],
            "lon": [0.5, 0.0, 5.0],
            "lat": [0.5, 0.0, 5.0],
        }
    )
    filtered = GMField.filter_csv_exposure_to_gmf(exposure, unit_square_field)
    assert list(filtered["id"]) == ["in", "edge"]
    assert list(filtered.index) == [0, 1]  # index reset


# -------------------- ShakeMap SA helpers -------------------- #


def test_interpolate_sa_is_between_endpoints_in_loglog_space():
    y_lower = np.log(np.array([1.0, 1.0]))
    y_upper = np.log(np.array([4.0, 4.0]))
    result = GMField.interpolate_sa(np.log(0.45), 0.3, 0.6, y_lower, y_upper, number_of_rows=2)
    assert result.shape == (2,)
    assert np.all(result > 1.0)
    assert np.all(result < 4.0)


def test_extrapolate_sa_currently_clamps_to_boundary():
    """``extrapolate_sa`` uses ``np.interp``, which clamps rather than extrapolating.

    Documents the behaviour flagged in bugs.csv (BUG-011): despite its name and
    docstring, a target period outside ``[p1, p2]`` returns the nearest boundary
    value, not a linear extrapolation.
    """
    y1 = np.log(np.array([2.0]))
    y2 = np.log(np.array([1.0]))
    result = GMField.extrapolate_sa(np.log(0.15), 0.3, 0.6, y1, y2, number_of_rows=1)
    assert result[0] == pytest.approx(2.0)  # boundary value at p1, not an extrapolation


def test_interpolate_avg_sa_returns_one_value_per_row():
    periods = [0.3, 0.6, 1.0, 3.0]
    flat = {p: np.log(np.full(3, p)) for p in periods}
    result = GMField.interpolate_avg_sa(
        flat, target_period=1.5, available_periods=periods, number_of_rows=3
    )
    assert result.shape == (3,)
    assert np.all(result > 0)
