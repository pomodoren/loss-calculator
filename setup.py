#!/usr/bin/python3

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


from setuptools import setup, find_packages

tests_require = ["pytest"]
linters_require = ["black", "pylint", "flake8", "pytest"]

setup(
    name="losscalculator",
    description="Compute building damage probabilities, structural loss and fatalities for"
    + "scenario earthquakes",
    license="AGPLv3+",
    install_requires=[
        "pandas~=1.4.1",
        "numpy~=1.22",
        "scipy~=1.8",
        "shapely~=1.8",
        "pyproj~=3.3",
        "pygeotile~=1.0",
        "geopandas~=0.10",
        "fiona<=1.8.21",
        "fastapi~=0.70",
        "requests~=2.30",
        "uvicorn~=0.15",
        "obspy~=1.3",
        "geopy~=2.2.0",
        "aiohttp~=3.9.1",
        "python-multipart~=0.0.5",
        "h5py~=3.8.0",
        "exposurelib>=2.3.0,<25.1",
        "taxonomylib>=1.1.7",
        "httpx~=0.24",
    ],
    extras_require={"tests": tests_require, "linters": linters_require},
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "losscalculator = losscalculator.loss_calculator:command_line_interface",
            "damagecalculator = losscalculator.damage_calculator:command_line_interface",
            "taxonomyfinder = utils.unmapped_taxonomy_string_finder:command_line_interface",
        ]
    },
    python_requires=">=3.8",
)
