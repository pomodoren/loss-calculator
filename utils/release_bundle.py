#!/usr/bin/env python3
"""Package a completed scenario run into a self-contained ``dist/<slug>-scenario.zip``.

The "lean" bundle carries the calculator inputs and outputs plus this run's rows
from the scenario registry and a ``manifest.json`` -- enough to reuse a run's
numbers and re-run ``buildingloss`` elsewhere, without the multi-hundred-MB source
``exposure.sqlite``.

Archive layout::

    inputs/    vulnerability_structural.xml, SOURCE.md, exposure.csv,
               ground_motion_mw*.csv, taxonomy_mapping.csv, asset_vulnerability.csv
    outputs/   structural_loss_mw*.csv, reference_summary.txt
    registry/  runs.csv, results.csv   (only this run's rows)
    manifest.json

Missing files are skipped and noted in the manifest, so the bundle still builds
from a ``--from-existing`` refresh that never regenerated the git-ignored CSVs.
"""

import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = ROOT / "dist"
REGISTRY_DIR = ROOT / "docs" / "examples" / "countries" / "registry"
COUNTRIES_DIR = ROOT / "docs" / "examples" / "countries"

# (archive directory, glob relative to the scenario folder). Order is the archive order.
INPUT_GLOBS = [
    ("inputs", "data/vulnerability_structural.xml"),
    ("inputs", "data/SOURCE.md"),
    ("inputs", "outputs/exposure.csv"),
    ("inputs", "outputs/ground_motion_mw*.csv"),
    ("inputs", "outputs/taxonomy_mapping.csv"),
    ("inputs", "outputs/asset_vulnerability.csv"),
]
OUTPUT_GLOBS = [
    ("outputs", "outputs/structural_loss_mw*.csv"),
    ("outputs", "outputs/reference_summary.txt"),
]


def _sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve(scenario_dir, patterns):
    """``[(archive_dir, Path)]`` for every existing file matched by ``patterns``."""

    resolved = []
    for archive_dir, pattern in patterns:
        for path in sorted(scenario_dir.glob(pattern)):
            if path.is_file():
                resolved.append((archive_dir, path))
    return resolved


def _filtered_registry_csv(registry_dir, name, run_ids):
    """The header plus the rows of ``registry_dir/name`` whose ``run_id`` is wanted."""

    path = Path(registry_dir) / name
    if not path.is_file():
        return None
    wanted = set(run_ids)
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        rows = [row for row in reader if row.get("run_id") in wanted]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def build(slug, scenario_dir, registry_dir, run_ids, dist_dir=DIST_DIR):
    """Write ``dist_dir/<slug>-scenario.zip`` and return its path."""

    scenario_dir = Path(scenario_dir)
    dist_dir = Path(dist_dir)
    dist_dir.mkdir(parents=True, exist_ok=True)
    target = dist_dir / f"{slug}-scenario.zip"
    run_ids = list(run_ids)

    manifest = {
        "slug": slug,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scenario_dir": scenario_dir.name,
        "run_ids": run_ids,
        "contents": [],
    }

    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for archive_dir, path in _resolve(scenario_dir, INPUT_GLOBS + OUTPUT_GLOBS):
            arcname = f"{archive_dir}/{path.name}"
            archive.write(path, arcname)
            manifest["contents"].append(
                {"path": arcname, "bytes": path.stat().st_size, "sha256": _sha256_file(path)}
            )
        for name in ("runs.csv", "results.csv"):
            text = _filtered_registry_csv(registry_dir, name, run_ids)
            if text is None:
                continue
            arcname = f"registry/{name}"
            archive.writestr(arcname, text)
            encoded = text.encode("utf-8")
            manifest["contents"].append(
                {
                    "path": arcname,
                    "bytes": len(encoded),
                    "sha256": hashlib.sha256(encoded).hexdigest(),
                }
            )
        archive.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")

    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slug", help="Scenario folder name under docs/examples/countries/")
    args = parser.parse_args()

    runs_csv = REGISTRY_DIR / "runs.csv"
    run_ids = []
    if runs_csv.is_file():
        with runs_csv.open(newline="", encoding="utf-8") as handle:
            run_ids = [
                row["run_id"] for row in csv.DictReader(handle) if row.get("slug") == args.slug
            ]
    target = build(args.slug, COUNTRIES_DIR / args.slug, REGISTRY_DIR, run_ids)
    print(f"wrote {target.relative_to(ROOT)} ({target.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
