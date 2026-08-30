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

"""Execute scenario_exploration.ipynb headless and export an HTML report.

Parameters given on the command line are injected into the notebook's
``parameters`` cell; anything omitted keeps the notebook default (the bundled
Andorra scenario). The executed notebook is run with its own directory as the
working directory, so its repo-root autodetection and ``_panels/`` scratch dir
behave exactly as in an interactive session.
"""

import argparse
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter

REPO = Path(__file__).resolve().parents[1]
DEFAULT_NOTEBOOK = (
    REPO / "docs" / "examples" / "scenario_exploration" / "scenario_exploration.ipynb"
)


def build_parameter_source(args):
    lines = ["# --- parameters (injected by run_scenario_report.py) ---"]
    lines.append(f"exposure = {_literal(args.exposure)}")
    if args.ground_motion:
        lines.append(f"ground_motion = {[str(path) for path in args.ground_motion]!r}")
    else:
        lines.append("ground_motion = None")
    lines.append(f"vulnerability = {_literal(args.vulnerability)}")
    lines.append(f"taxonomy_map = {_literal(args.taxonomy_map)}")
    lines.append(
        f"epicenter = {tuple(args.epicenter)!r}" if args.epicenter else "epicenter = None"
    )
    lines.append(f"runs_csv = {_literal(args.runs_csv)}")
    return "\n".join(lines)


def _literal(value):
    return repr(str(value)) if value else "None"


def inject_parameters(notebook, source):
    for cell in notebook.cells:
        if cell.cell_type == "code" and "parameters" in cell.metadata.get("tags", []):
            cell.source = source
            return
    raise SystemExit("notebook has no cell tagged 'parameters'")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exposure")
    parser.add_argument("--ground-motion", action="append")
    parser.add_argument("--vulnerability")
    parser.add_argument("--taxonomy-map")
    parser.add_argument("--runs-csv")
    parser.add_argument("--epicenter", nargs=2, type=float, metavar=("LON", "LAT"))
    parser.add_argument("--notebook", default=str(DEFAULT_NOTEBOOK))
    parser.add_argument(
        "--out",
        default=str(DEFAULT_NOTEBOOK.with_suffix(".html")),
        help="HTML report path (default: next to the notebook)",
    )
    parser.add_argument(
        "--save-executed",
        action="store_true",
        help="also write the executed notebook next to --out",
    )
    parser.add_argument("--timeout", type=int, default=600)
    args = parser.parse_args()

    notebook_path = Path(args.notebook).resolve()
    notebook = nbformat.read(notebook_path, as_version=4)
    inject_parameters(notebook, build_parameter_source(args))

    NotebookClient(
        notebook,
        timeout=args.timeout,
        kernel_name="python3",
        resources={"metadata": {"path": str(notebook_path.parent)}},
    ).execute()

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    body, _ = HTMLExporter(exclude_input=False).from_notebook_node(notebook)
    out.write_text(body, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1_000_000:.1f} MB)")

    if args.save_executed:
        executed = out.with_suffix(".executed.ipynb")
        nbformat.write(notebook, executed)
        print(f"wrote {executed}")


if __name__ == "__main__":
    main()
