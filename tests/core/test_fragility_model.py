#!/usr/bin/env python3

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

import numpy as np
import pytest

from losscalculator.core.fragility_model import FragilityModel

IM_TYPES = ["PGA", "SA(0.3)", "SA(0.6)", "SA(1.0)"]


@pytest.fixture
def xml_model(fragility_xml):
    return FragilityModel.load_from_xml(str(fragility_xml), im_types=IM_TYPES)


def discrete_model():
    """A hand-built discrete fragility model with four limit states on PGA."""
    functions = {
        "TAX": {
            "format": "discrete",
            "imt": "PGA",
            "imv": np.array([0.1, 0.2, 0.3]),
            "slight": np.array([0.0, 0.3, 0.6]),
            "moderate": np.array([0.0, 0.2, 0.5]),
            "extensive": np.array([0.0, 0.1, 0.3]),
            "complete": np.array([0.0, 0.05, 0.15]),
        }
    }
    return FragilityModel(
        fragility_functions=functions,
        gm_type_column_map={"PGA": 0},
        intensity_type_map={"PGA": "PGA"},
        taxonomy_map={},
        limit_states=["slight", "moderate", "extensive", "complete"],
    )


# -------------------- loaders / parsing -------------------- #


def test_load_from_xml_metadata(xml_model):
    assert xml_model.limit_states == ["slight", "moderate", "extensive", "complete"]
    assert xml_model.num_limit_states == 4
    assert len(xml_model) > 0
    assert xml_model.asset_category == "buildings"
    assert xml_model.loss_category == "structural"


def test_load_from_xml_function_shape(xml_model):
    function = xml_model.fragility_functions["CR_LDUAL-DUH_H1"]
    assert function["format"] == "continuous"
    assert function["imt"] == "PGA"
    for state in xml_model.limit_states:
        assert "function" in function[state]


def test_map_im_to_columns_matches_gmf_order(xml_model):
    assert xml_model.gm_type_column_map["PGA"] == 0
    assert xml_model.gm_type_column_map["SA(0.6)"] == 2


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("AvgSa(0.4s)", "SA(0.4)"),
        ("SA(1.0s) [g]", "SA(1.0)"),
        ("PGA [g]", "PGA"),
        ("gmv_PGA", "PGA"),
        ("SA(0.3) (g)", "SA(0.3)"),
    ],
)
def test_reformat_imt_from_csv(raw, expected):
    assert FragilityModel.reformat_imt_from_csv(raw) == expected


# -------------------- continuous __call__ -------------------- #


def test_continuous_call_return_contract(xml_model):
    poes, poos, im_value, im_type = xml_model("CR_LDUAL-DUH_H1", [1.0, 0.0, 0.0, 0.0])
    assert im_type == "PGA"
    assert len(poes) == 4
    assert len(poos) == 5
    # Probabilities of exceedance are non-increasing across ordered limit states.
    assert np.all(np.diff(poes) <= 1e-9)
    # Probabilities of occurrence partition unity.
    assert poos.sum() == pytest.approx(1.0, abs=1e-6)


def test_continuous_call_monotonic_in_intensity(xml_model):
    low, _, _, _ = xml_model("CR_LDUAL-DUH_H1", [0.05, 0.0, 0.0, 0.0])
    high, _, _, _ = xml_model("CR_LDUAL-DUH_H1", [3.0, 0.0, 0.0, 0.0])
    assert np.all(high >= low - 1e-9)
    assert high[0] > low[0]


def test_continuous_call_clips_to_max_iml(xml_model):
    _, _, im_value, _ = xml_model("CR_LDUAL-DUH_H1", [100.0, 0.0, 0.0, 0.0])
    assert im_value == pytest.approx(5.0)  # maxIML from the XML


def test_call_raises_when_required_im_type_absent(xml_model):
    # The function needs PGA; drop it from the column map to simulate a GMF without PGA.
    xml_model.gm_type_column_map = {"SA(2.0)": 0}
    with pytest.raises(ValueError, match="Necessary intensity measure type PGA"):
        xml_model("CR_LDUAL-DUH_H1", [0.3])


# -------------------- discrete __call__ (regression) -------------------- #


def test_discrete_below_range_does_not_crash():
    """Regression: the low-intensity discrete branch used ``len(int)`` and raised."""
    model = discrete_model()
    poes, poos, im_value, im_type = model("TAX", [0.05])
    assert im_type == "PGA"
    assert list(poes) == [0.0, 0.0, 0.0, 0.0]
    assert poos[0] == pytest.approx(1.0)
    assert poos.sum() == pytest.approx(1.0)


def test_discrete_interpolates_within_range():
    model = discrete_model()
    poes, _, im_value, _ = model("TAX", [0.15])
    assert im_value == pytest.approx(0.15)
    # slight PoE interpolated halfway between 0.0 and 0.3.
    assert poes[0] == pytest.approx(0.15)


def test_discrete_above_range_uses_last_value():
    model = discrete_model()
    poes, poos, _, _ = model("TAX", [0.9])
    assert poes[0] == pytest.approx(0.6)
    assert poos.sum() == pytest.approx(1.0)


# -------------------- consequence model -------------------- #


def test_compute_loss_ratio_from_consequence():
    import pandas as pd

    model = discrete_model()
    consequence = pd.DataFrame(
        {"Taxonomy": ["TAX"], "DS0": [0.0], "DS1": [0.1], "DS2": [0.5], "DS3": [1.0]}
    )
    loss_ratio = model.compute_loss_ratio_from_consequence(
        "TAX", [0.0, 0.2, 0.1, 0.05], consequence
    )
    assert loss_ratio == pytest.approx(0.0 * 0.0 + 0.2 * 0.1 + 0.1 * 0.5 + 0.05 * 1.0)
