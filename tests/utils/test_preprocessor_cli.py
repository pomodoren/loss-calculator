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

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PREPROCESSOR = REPO_ROOT / "utils/preprocessor.py"


def test_preprocessor_help_exits_cleanly():
    result = subprocess.run(
        [sys.executable, str(PREPROCESSOR), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "import" in result.stdout


def test_importing_preprocessor_does_not_run_argument_parsing():
    """Regression: ``main()`` used to run at import time and raise SystemExit."""
    result = subprocess.run(
        [sys.executable, "-c", "import preprocessor"],
        cwd=str(REPO_ROOT / "utils"),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
