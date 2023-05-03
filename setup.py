#!/usr/bin/python3

from setuptools import setup, find_packages

tests_require = ["pytest"]
linters_require = ["black>=22.8.0", "pylint", "flake8"]

setup(
    name="losscalculator",
    version="0.1",
    description="Compute damage-state probabilities for assets in scenario earthquakes",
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
        "requests~=2.26",
        "uvicorn~=0.15",
        "obspy~=1.3",
        "geopy~=2.2.0",
        "aiohttp~=3.8.1",
        "python-multipart~=0.0.5",
        "python-jose[cryptography]~=3.3.0",
        "passlib[bcrypt]~=1.7.0",
        "databaselib@https://git.gfz-potsdam.de/dynamicexposure/coding/database-lib/-/archive/14-timeout-value-defualt-should-be-0/database-lib-14-timeout-value-defualt-should-be-0.zip",  # noqa: E501
        "exposurelib@https://git.gfz-potsdam.de/dynamicexposure/globaldynamicexposure/exposure-lib/-/archive/feature/damage_indexes/exposure-lib-feature-damage_indexes.zip",  # noqa: E501
        "taxonomylib@https://git.gfz-potsdam.de/dynamicexposure/globaldynamicexposure/taxonomy-lib/-/archive/main/taxonomy-lib-main.zip",  # noqa: E501
    ],
    extras_require={"tests": tests_require, "linters": linters_require},
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "losscalculator = losscalculator.loss_calculator:command_line_interface",
            "damagecalculator = losscalculator.damage_calculator:command_line_interface",
        ]
    },
    python_requires="<3.10,>=3.6",
)
