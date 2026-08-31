#!/usr/bin/env python3

# Copyright (c) 2025:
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

"""Shared fixtures pointing at the bundled example data.

Every path fixture is session-scoped and returns a :class:`pathlib.Path`. Inputs
that are always in the repository (the tile example, each country's vulnerability
model, the committed reference artifacts) resolve directly; inputs that are
git-ignored because of their size (the country ``exposure.sqlite`` databases)
resolve through a fixture that skips the test when the file is absent.
"""

from pathlib import Path

import pytest

#: Country example slugs, in the order run_country_examples.py iterates them.
COUNTRY_SLUGS = ["andorra"]

COUNTRY_ISO3 = {"andorra": "AND"}


# -------------------- repository roots -------------------- #


@pytest.fixture(scope="session")
def repo_root(pytestconfig) -> Path:
    return Path(pytestconfig.rootpath)


@pytest.fixture(scope="session")
def examples_dir(repo_root) -> Path:
    return repo_root / "docs" / "legacy"


@pytest.fixture(scope="session")
def countries_dir(repo_root) -> Path:
    return repo_root / "docs"


# -------------------- tile example inputs -------------------- #


@pytest.fixture(scope="session")
def tile_dir(examples_dir) -> Path:
    return examples_dir / "example_tile" / "damage_calculation" / "data"


@pytest.fixture(scope="session")
def fragility_xml(tile_dir) -> Path:
    return tile_dir / "fragility_ESRM20_various_IM.xml"


@pytest.fixture(scope="session")
def ground_motion_csv(tile_dir) -> Path:
    return tile_dir / "ground_motion_field.csv"


@pytest.fixture(scope="session")
def taxonomy_map_csv(tile_dir) -> Path:
    return tile_dir / "esrm20_exposure_vulnerability_mapping.csv"


@pytest.fixture(scope="session")
def tile_exposure_db(examples_dir) -> Path:
    """A small committed SpatiaLite exposure database ('legacy calculator' schema)."""
    return examples_dir / "example_tile" / "preprocessing" / "reference_exposure_tile.db"


# -------------------- per-country fixtures -------------------- #


@pytest.fixture(params=COUNTRY_SLUGS)
def country_slug(request) -> str:
    """Parametrised over every bundled country example."""
    return request.param


@pytest.fixture
def country_dir(countries_dir, country_slug) -> Path:
    return countries_dir / country_slug


@pytest.fixture
def country_vulnerability_xml(country_dir) -> Path:
    return country_dir.parents[1] / "data" / country_dir.name / "vulnerability" / "vulnerability_structural.xml"


@pytest.fixture
def country_reference_summary(country_dir) -> Path:
    return country_dir / "outputs" / "reference_summary.txt"


@pytest.fixture(scope="session")
def andorra_vulnerability_xml(countries_dir) -> Path:
    """Non-parametrised handle for tests that assert on specific Andorra functions."""
    return countries_dir.parent / "data" / "andorra" / "vulnerability" / "vulnerability_structural.xml"


@pytest.fixture(scope="session")
def andorra_exposure_db(countries_dir) -> Path:
    """The git-ignored Andorra exposure-share database.

    Skips the test when absent so a fresh checkout still passes; regenerate its
    inputs with ``make run-andorra-risk``.
    """
    path = countries_dir.parent / "data" / "andorra" / "exposure" / "exposure.sqlite"
    if not path.is_file():
        pytest.skip("Andorra exposure.sqlite is git-ignored; run `make run-andorra-risk`")
    return path
