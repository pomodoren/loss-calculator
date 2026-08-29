#!/usr/bin/env python3
"""Tests for the country-scenario run registry (``utils/scenario_registry.py``)."""

import scenario_registry as sr


def _run_row(slug, magnitude, **overrides):
    row = {field: "" for field in sr.RUN_FIELDS}
    row.update(
        run_id=sr.run_id(slug, magnitude),
        slug=slug,
        iso3=slug[:3].upper(),
        magnitude=f"{magnitude:g}",
        command="buildingloss",
    )
    row.update(overrides)
    return row


def _result_row(slug, magnitude, loss=1.0, **overrides):
    row = {field: "" for field in sr.RESULT_FIELDS}
    row.update(
        run_id=sr.run_id(slug, magnitude),
        slug=slug,
        magnitude=f"{magnitude:g}",
        scenario_structural_loss=f"{loss:.2f}",
    )
    row.update(overrides)
    return row


def test_run_id_is_stable_and_magnitude_normalised():
    assert sr.run_id("andorra", 6.0) == "andorra_mw6"
    assert sr.run_id("andorra", 7) == sr.run_id("andorra", 7.0) == "andorra_mw7"


def test_rel_path_is_repo_relative_and_posix():
    inside = sr.ROOT / "docs" / "examples" / "x.csv"
    assert sr.rel_path(inside) == "docs/examples/x.csv"
    assert sr.rel_path("/tmp/elsewhere.csv") == "/tmp/elsewhere.csv"


def test_upsert_creates_both_files_with_headers(tmp_path):
    sr.upsert([_run_row("aaa", 6)], [_result_row("aaa", 6)], registry_dir=tmp_path)

    runs_text = (tmp_path / sr.RUNS_FILE).read_text().splitlines()
    assert runs_text[0] == ",".join(sr.RUN_FIELDS)
    assert (tmp_path / sr.RESULTS_FILE).read_text().splitlines()[0] == ",".join(
        sr.RESULT_FIELDS
    )
    assert [r["run_id"] for r in sr.read_runs(tmp_path)] == ["aaa_mw6"]
    assert [r["run_id"] for r in sr.read_results(tmp_path)] == ["aaa_mw6"]


def test_upsert_replaces_only_the_given_runs(tmp_path):
    sr.upsert(
        [_run_row("keep", 6), _run_row("edit", 6, notes="old")],
        [_result_row("keep", 6), _result_row("edit", 6, loss=10.0)],
        registry_dir=tmp_path,
    )
    # Re-run just "edit" with a new value; "keep" must survive untouched.
    sr.upsert(
        [_run_row("edit", 6, notes="new"), _run_row("edit", 7, notes="new")],
        [_result_row("edit", 6, loss=99.0), _result_row("edit", 7, loss=1.0)],
        registry_dir=tmp_path,
    )

    runs = {r["run_id"]: r for r in sr.read_runs(tmp_path)}
    results = {r["run_id"]: r for r in sr.read_results(tmp_path)}
    assert set(runs) == {"edit_mw6", "edit_mw7", "keep_mw6"}
    assert runs["keep_mw6"]["notes"] == ""
    assert runs["edit_mw6"]["notes"] == "new"
    assert results["edit_mw6"]["scenario_structural_loss"] == "99.00"


def test_upsert_sorts_rows_by_slug_then_magnitude(tmp_path):
    sr.upsert(
        [_run_row("bravo", 8), _run_row("alpha", 10), _run_row("alpha", 6)],
        [_result_row("bravo", 8), _result_row("alpha", 10), _result_row("alpha", 6)],
        registry_dir=tmp_path,
    )
    assert [r["run_id"] for r in sr.read_runs(tmp_path)] == [
        "alpha_mw6",
        "alpha_mw10",
        "bravo_mw8",
    ]


def test_read_helpers_return_empty_when_absent(tmp_path):
    assert sr.read_runs(tmp_path) == []
    assert sr.read_results(tmp_path) == []
