#!/usr/bin/env python3

# Copyright (c) 2020-2025:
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

"""
Core calculation library for the loss calculator.

This subpackage holds the domain logic that turns a ground-motion field, an
exposure model and a set of resistance functions into damage-state
probabilities and loss ratios. It has no command-line or web-API concerns; the
:mod:`losscalculator.engine` and :mod:`losscalculator.api` modules wire these
pieces together.

Modules:
    fragility_model:
        ``FragilityModel`` -- damage-state probabilities from fragility
        functions (continuous log-normal CDFs or discrete tables).
    vulnerability_model:
        ``VulnerabilityModel`` -- loss ratios interpolated from vulnerability
        functions.
    ground_motion:
        ``GMField`` and ``get_full_gm_field`` -- loading, spatial interpolation
        and ShakeMap handling of ground-motion fields.
    losslib:
        ``LossLib`` -- the result-table schema and insert helpers used when the
        exposure input is a SpatiaLite database.
"""

from losscalculator.core.fragility_model import FragilityModel
from losscalculator.core.ground_motion import GMField, get_full_gm_field
from losscalculator.core.losslib import LossLib
from losscalculator.core.vulnerability_model import VulnerabilityModel

__all__ = [
    "FragilityModel",
    "GMField",
    "get_full_gm_field",
    "LossLib",
    "VulnerabilityModel",
]
