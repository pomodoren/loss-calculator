#!/usr/bin/env python3
"""A small CSV registry of loss-calculator runs, for comparing scenarios later.

Two flat files live side by side under ``docs/examples/countries/registry/``:

``runs.csv``
    One row per ``(scenario, magnitude)`` run: the annotations (slug, ISO 3166
    code, country, command, magnitude, epicentre) and the path to every input
    the calculator consumed and every output it produced.

``results.csv``
    One wide row per run with the headline numbers
    (``entity_function_results``, ``exposed_structural_value``,
    ``scenario_structural_loss``, ``portfolio_loss_ratio``) so scenarios can be
    sorted and compared without opening the multi-hundred-MB result CSVs.

Both join on ``run_id`` (``"<slug>_mw<magnitude>"``, e.g. ``andorra_mw6``).
:func:`upsert` rewrites only the rows for the scenarios it is given and leaves
every other row untouched, so re-running one country does not disturb the rest.

Paths are stored repo-root-relative with POSIX separators. The large result and
exposure CSVs they point at stay git-ignored; these two index files are tracked.
"""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_DIR = ROOT / "docs" / "examples" / "countries" / "registry"

RUNS_FILE = "runs.csv"
RESULTS_FILE = "results.csv"

RUN_FIELDS = [
    "run_id",
    "created_at",
    "slug",
    "iso3",
    "country",
    "command",
    "magnitude",
    "epicenter_lon",
    "epicenter_lat",
    "epicenter_basis",
    "interpolation",
    "assessment_source",
    "hazard_source",
    "calculator_version",
    "exposure_input",
    "ground_motion_input",
    "vulnerability_input",
    "taxonomy_map_input",
    "asset_vulnerability_input",
    "result_output",
    "summary_output",
    "notes",
]

RESULT_FIELDS = [
    "run_id",
    "slug",
    "iso3",
    "country",
    "magnitude",
    "entity_function_results",
    "exposed_structural_value",
    "scenario_structural_loss",
    "portfolio_loss_ratio",
    "loss_ratio_pct",
    "currency",
]


def run_id(slug, magnitude):
    """The ``run_id`` shared by a scenario's ``runs.csv`` and ``results.csv`` rows."""
    return f"{slug}_mw{float(magnitude):g}"


def rel_path(path):
    """``path`` as a repo-root-relative POSIX string (unchanged if already outside)."""
    path = Path(path)
    try:
        return (path if not path.is_absolute() else path.resolve()).relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).as_posix()


def _read(path, fields):
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return [{key: row.get(key, "") for key in fields} for row in csv.DictReader(handle)]


def _sort_key(row):
    try:
        magnitude = float(row.get("magnitude") or 0.0)
    except ValueError:
        magnitude = 0.0
    return (row.get("slug", ""), magnitude, row.get("run_id", ""))


def _write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=fields, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        for row in sorted(rows, key=_sort_key):
            writer.writerow({key: row.get(key, "") for key in fields})


def _merge(path, fields, new_rows):
    incoming = {row["run_id"] for row in new_rows}
    kept = [row for row in _read(path, fields) if row["run_id"] not in incoming]
    _write(path, fields, kept + list(new_rows))


def read_runs(registry_dir=None):
    """Every ``runs.csv`` row as a list of dicts (``[]`` when the file is absent)."""
    return _read(Path(registry_dir or REGISTRY_DIR) / RUNS_FILE, RUN_FIELDS)


def read_results(registry_dir=None):
    """Every ``results.csv`` row as a list of dicts (``[]`` when the file is absent)."""
    return _read(Path(registry_dir or REGISTRY_DIR) / RESULTS_FILE, RESULT_FIELDS)


def upsert(run_rows, result_rows, registry_dir=None):
    """Replace the given runs' rows in ``runs.csv``/``results.csv``, keep the rest.

    ``run_rows`` and ``result_rows`` are lists of dicts keyed by :data:`RUN_FIELDS`
    / :data:`RESULT_FIELDS`; each must carry a ``run_id``. Rows for any other
    ``run_id`` already on disk are preserved. Both files are rewritten sorted by
    ``(slug, magnitude, run_id)``. Defaults to :data:`REGISTRY_DIR`.
    """
    registry_dir = Path(registry_dir or REGISTRY_DIR)
    _merge(registry_dir / RUNS_FILE, RUN_FIELDS, run_rows)
    _merge(registry_dir / RESULTS_FILE, RESULT_FIELDS, result_rows)
