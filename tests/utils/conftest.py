"""Make the standalone scripts under ``utils/`` importable by their module name.

``utils/`` is a directory of scripts rather than an installed package, so the test
process adds it to ``sys.path`` and imports each script by basename.
"""

import sys
from pathlib import Path

UTILS_DIR = Path(__file__).resolve().parents[2] / "utils"
EARTHQUAKE_GEN_DIR = Path(__file__).resolve().parents[2] / "earthquake-gen"

if str(UTILS_DIR) not in sys.path:
    sys.path.insert(0, str(UTILS_DIR))
if str(EARTHQUAKE_GEN_DIR) not in sys.path:
    sys.path.insert(0, str(EARTHQUAKE_GEN_DIR))
