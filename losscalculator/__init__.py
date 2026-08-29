#!/usr/bin/python3

# Copyright (c) 2020-2021:
#  Helmholtz-Zentrum Potsdam Deutsches GeoForschungsZentrum GFZ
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


from importlib.metadata import version, PackageNotFoundError

from losscalculator.core import (
    FragilityModel,
    GMField,
    LossLib,
    VulnerabilityModel,
    get_full_gm_field,
)
from losscalculator.shakemapservice import ShakemapiService

try:
    __version__ = version("losscalculator")
except PackageNotFoundError:
    __version__ = "unknown version"

__all__ = [
    "FragilityModel",
    "GMField",
    "get_full_gm_field",
    "ShakemapiService",
    "VulnerabilityModel",
    "LossLib",
]
