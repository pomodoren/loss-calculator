#!/usr/bin/python3

from setuptools import setup, find_packages

tests_require = ["pytest"]
linters_require = ["black>=20.8b1", "pylint", "flake8"]

setup(
    name="losscalculator",
    version="0.1",
    description="Compute damage-state probabilities for assets in scenario earthquakes",
    license="AGPLv3+",
    install_requires=[
        "pandas~=1.3.5",
        "numpy~=1.21",
        "scipy~=1.7",
        "shapely~=1.8",
        "pyproj~=3.3",
        "pygeotile~=1.0",
        "geopandas~=0.10",
        "exposurelib@https://git.gfz-potsdam.de/dynamicexposure/globaldynamicexposure/exposure-lib/-/archive/master/exposure-lib-master.zip",  # noqa: E501
    ],
    extras_require={"tests": tests_require, "linters": linters_require},
    packages=find_packages(),
    entry_points={
        "console_scripts": [
            "losscalculator = losscalculator.damage_calculator:command_line_interface"
        ]
    },
    python_requires="<3.10,>=3.6",
)
