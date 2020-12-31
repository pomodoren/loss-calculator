#!/usr/bin/python3

from setuptools import setup, find_packages

tests_require = ["pytest", "pytest-asyncio", "pytest-docker", "requests", "pytest-celery"]
linters_require = ["black>=20.8b1", "pylint", "flake8"]

setup(
    name="lossCalculator",
    version="0.1",
    description="This program computes the probabilities of occurence of different damage states for a scenario earthquake, given a ground-motion field for the area, an exposure model representing the assets in the region of interest and fragility functions that show the probability of exceeding a set of damage states, given an intensity measure level",
    license="AGPLv3+",
    install_requires=["pandas", "numpy", "scipy"],
    extras_require={
        #"tests": tests_require,
        "linters": linters_require,
    },
    packages=find_packages(),
    entry_points={"console_scripts": ["losscalculator = losscalculator.damage_calculator:main"]},
    python_requires=">=3.6",
)
