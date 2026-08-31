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
docs_require = ["mkdocs-material>=9.5,<10", "mkdocs-jupyter>=0.25,<0.26"]

setup(
    name="losscalculator",
    description="Compute building damage probabilities, structural loss and fatalities for"
    + "scenario earthquakes",
    license="AGPLv3+",
    install_requires=[
        "pandas>=2.1,<3",
        "numpy>=1.26,<3",
        "scipy>=1.11,<2",
        "shapely>=2,<3",
        "pyproj>=3.6,<4",
        "pygeotile>=1,<2",
        "geopandas>=0.14,<2",
        "fiona>=1.9,<2",
        "fastapi>=0.110,<1",
        "requests>=2.31,<3",
        "uvicorn>=0.27,<1",
        "obspy>=1.4,<2",
        "geopy>=2.4,<3",
        "aiohttp>=3.9,<4",
        "python-multipart>=0.0.9,<1",
        "h5py>=3.10,<4",
        "exposurelib>=2.3,<26",
        "databaselib>=24.7,<25",
        "taxonomylib>=1.1.7,<26",
        "httpx>=0.27,<1",
    ],
    extras_require={
        "tests": tests_require,
        "linters": linters_require,
        "docs": docs_require,
    },
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "losscalculator = losscalculator.engine:command_line_interface",
            # "taxonomyfinder = utils.unmapped_taxonomy_string_finder:command_line_interface",
        ]
    },
    python_requires=">=3.10",
)
