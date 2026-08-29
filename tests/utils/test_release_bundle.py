#!/usr/bin/env python3
"""Tests for the scenario release bundler (``utils/release_bundle.py``)."""

import hashlib
import json
import zipfile

import release_bundle as rb


def _scenario_tree(root):
    scenario = root / "andorra"
    (scenario / "data").mkdir(parents=True)
    (scenario / "outputs").mkdir(parents=True)
    (scenario / "data" / "vulnerability_structural.xml").write_text("<nrml/>")
    (scenario / "data" / "SOURCE.md").write_text("# Source\n")
    (scenario / "outputs" / "exposure.csv").write_text("id\n1\n")
    (scenario / "outputs" / "ground_motion_mw6.csv").write_text("lon,lat\n1,2\n")
    (scenario / "outputs" / "ground_motion_mw7.csv").write_text("lon,lat\n1,2\n")
    (scenario / "outputs" / "taxonomy_mapping.csv").write_text("taxonomy,conversion\na,b\n")
    (scenario / "outputs" / "asset_vulnerability.csv").write_text(
        "asset_id,vulnerability_function\n1,b\n"
    )
    (scenario / "outputs" / "structural_loss_mw6.csv").write_text("id,loss_value\n1,10\n")
    (scenario / "outputs" / "reference_summary.txt").write_text("## Mw 6\n")
    return scenario


def _registry(root):
    registry = root / "registry"
    registry.mkdir()
    (registry / "runs.csv").write_text(
        "run_id,slug,notes\n"
        "andorra_mw6,andorra,keep\n"
        "andorra_mw7,andorra,keep\n"
        "other_mw6,other,drop\n"
    )
    (registry / "results.csv").write_text(
        "run_id,slug,loss_ratio_pct\n"
        "andorra_mw6,andorra,9.3\n"
        "andorra_mw7,andorra,14.9\n"
        "other_mw6,other,1.0\n"
    )
    return registry


def test_bundle_layout_manifest_and_registry_filter(tmp_path):
    scenario = _scenario_tree(tmp_path)
    registry = _registry(tmp_path)

    target = rb.build(
        "andorra",
        scenario,
        registry,
        ["andorra_mw6", "andorra_mw7"],
        dist_dir=tmp_path / "dist",
    )
    assert target == tmp_path / "dist" / "andorra-scenario.zip"

    with zipfile.ZipFile(target) as archive:
        names = set(archive.namelist())
        assert "inputs/vulnerability_structural.xml" in names
        assert "inputs/exposure.csv" in names
        assert {"inputs/ground_motion_mw6.csv", "inputs/ground_motion_mw7.csv"} <= names
        assert "outputs/structural_loss_mw6.csv" in names
        assert "outputs/reference_summary.txt" in names
        assert {"registry/runs.csv", "registry/results.csv", "manifest.json"} <= names

        runs = archive.read("registry/runs.csv").decode()
        assert "andorra_mw6" in runs and "andorra_mw7" in runs
        assert "other_mw6" not in runs  # only this run's rows travel with the bundle

        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["slug"] == "andorra"
        assert manifest["run_ids"] == ["andorra_mw6", "andorra_mw7"]
        for entry in manifest["contents"]:
            payload = archive.read(entry["path"])
            assert entry["bytes"] == len(payload)
            assert entry["sha256"] == hashlib.sha256(payload).hexdigest()


def test_bundle_skips_missing_files(tmp_path):
    scenario = tmp_path / "andorra"
    (scenario / "outputs").mkdir(parents=True)
    (scenario / "outputs" / "reference_summary.txt").write_text("## Mw 6\n")

    target = rb.build(
        "andorra", scenario, tmp_path / "no-registry", [], dist_dir=tmp_path / "dist"
    )
    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
    assert names == ["outputs/reference_summary.txt", "manifest.json"]
