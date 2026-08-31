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

import pytest

import run_country_examples as rce
import summarize_country_loss as scl

REPO_ROOT = Path(__file__).resolve().parents[2]

EXPECTED_ISO3 = {"andorra": "AND"}


# -------------------- wrapper wiring -------------------- #


def test_countries_table_matches_folders_on_disk():
    # A scenario folder is one with an index.md; `registry/` holds the run
    # registry CSVs, not a scenario.
    on_disk = {
        slug for slug in EXPECTED_ISO3 if (REPO_ROOT / "docs" / slug / "index.md").is_file()
    }
    assert set(rce.COUNTRIES) == on_disk


def test_country_iso3_codes(country_slug):
    assert rce.COUNTRIES[country_slug].iso3 == EXPECTED_ISO3[country_slug]


def test_only_andorra_overrides_the_epicentre():
    assert rce.COUNTRIES["andorra"].epicenter == (1.5218, 42.5078)
    for slug, country in rce.COUNTRIES.items():
        if slug != "andorra":
            assert country.epicenter is None


def test_country_dir_has_tracked_inputs(country_slug):
    base = REPO_ROOT / "data" / country_slug / "vulnerability"
    assert (base / "vulnerability_structural.xml").is_file()
    assert (base / "SOURCE.md").is_file()


def test_help_runs():
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "utils/run_country_examples.py"), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "andorra" in result.stdout


def test_magnitudes_and_tags():
    assert rce.MAGNITUDES == (6.0, 7.0, 8.0)
    assert rce.mw_tag(6.0) == "mw6"
    assert rce.mw_tag(7.5) == "mw7.5"


# -------------------- committed reference artifacts -------------------- #

METRICS = {
    "Entity/function results",
    "Exposed structural value",
    "Scenario structural loss",
    "Portfolio loss ratio",
}


def _sections(summary_path):
    """Parse the combined reference summary into {section label: {metric: float}}."""
    sections = {}
    current = None
    for line in summary_path.read_text().splitlines():
        line = line.strip()
        if line.startswith("## "):
            current = sections.setdefault(line[3:], {})
        elif line and not line.startswith("#") and current is not None:
            key, _, raw = line.partition(":")
            current[key.strip()] = float(raw.strip().rstrip("%").replace(",", ""))
    return sections


def test_reference_summary_has_a_section_per_magnitude(country_reference_summary):
    assert country_reference_summary.is_file()
    assert set(_sections(country_reference_summary)) == {"Mw 6", "Mw 7", "Mw 8"}


def test_reference_summary_each_section_is_internally_consistent(country_reference_summary):
    for label, values in _sections(country_reference_summary).items():
        assert set(values) == METRICS, label
        exposed = values["Exposed structural value"]
        loss = values["Scenario structural loss"]
        assert values["Entity/function results"] > 0
        assert 0 < loss <= exposed
        assert values["Portfolio loss ratio"] == pytest.approx(100 * loss / exposed, abs=1e-3)


def test_reference_summary_loss_does_not_shrink_with_magnitude(country_reference_summary):
    sections = _sections(country_reference_summary)
    losses = [sections[f"Mw {m}"]["Scenario structural loss"] for m in (6, 7, 8)]
    assert losses[0] <= losses[1] <= losses[2]
    assert losses[0] < losses[2]  # some growth between the extremes
    # Exposed value is magnitude-independent.
    exposed = {sections[f"Mw {m}"]["Exposed structural value"] for m in (6, 7, 8)}
    assert len(exposed) == 1


def test_reference_outputs_present(country_slug):
    outputs = rce.country_dir(country_slug) / "outputs"
    hazard = rce.ROOT / "data" / country_slug / "hazard"
    for name in [
        "ground_motion_mw6.csv",
        "ground_motion_mw7.csv",
        "ground_motion_mw8.csv",
    ]:
        assert (hazard / name).is_file(), name

    for name in [
        "taxonomy_mapping.csv",
        "asset_vulnerability.csv",
        "reference_summary.txt",
    ]:
        assert (outputs / name).is_file(), name


# -------------------- summariser math -------------------- #


def _result_csv(path, rows):
    lines = ["# command: buildingloss", "id,structural,loss_value"]
    lines += [f"{name},{structural},{loss}" for name, structural, loss in rows]
    path.write_text("\n".join(lines) + "\n")
    return path


def test_summarize_country_loss_totals(tmp_path):
    csv = _result_csv(tmp_path / "result.csv", [("a", 100.0, 10.0), ("b", 300.0, 60.0)])
    lines = scl.summarize(str(csv))
    assert lines[0] == "Entity/function results: 2"
    assert "400.00" in lines[1]
    assert "70.00" in lines[2]
    assert lines[3] == "Portfolio loss ratio: 17.5000%"


def test_combined_report_has_one_section_per_entry(tmp_path):
    low = _result_csv(tmp_path / "mw6.csv", [("a", 100.0, 10.0)])
    high = _result_csv(tmp_path / "mw8.csv", [("a", 100.0, 40.0)])
    report = scl.combined_report("Example scenarios", [("Mw 6", low), ("Mw 8", high)])
    assert report.startswith("# Example scenarios\n")
    assert "## Mw 6" in report and "## Mw 8" in report
    assert "Portfolio loss ratio: 10.0000%" in report
    assert "Portfolio loss ratio: 40.0000%" in report


def test_combined_report_round_trips_through_parse_reference_summary(tmp_path):
    low = _result_csv(tmp_path / "mw6.csv", [("a", 100.0, 10.0), ("b", 300.0, 60.0)])
    high = _result_csv(tmp_path / "mw8.csv", [("a", 100.0, 55.0)])
    report = scl.combined_report("Example", [("Mw 6", low), ("Mw 8", high)])

    parsed = scl.parse_reference_summary(report)
    assert set(parsed) == {"6", "8"}
    assert parsed["6"]["entity_function_results"] == 2
    assert parsed["6"]["exposed_structural_value"] == pytest.approx(400.0)
    assert parsed["6"]["portfolio_loss_ratio"] == pytest.approx(0.175)
    assert parsed["8"]["portfolio_loss_ratio"] == pytest.approx(0.55)


def test_parse_reference_summary_ignores_a_sectionless_summary():
    assert (
        scl.parse_reference_summary("Entity/function results: 5\nPortfolio loss ratio: 1%")
        == {}
    )


def test_reference_summaries_on_disk_parse(country_reference_summary):
    parsed = scl.parse_reference_summary(country_reference_summary.read_text())
    assert set(parsed) == {"6", "7", "8"}
    for metrics in parsed.values():
        assert metrics["entity_function_results"] > 0
        assert 0 < metrics["portfolio_loss_ratio"] <= 1


def test_andorra_reference_summary_records_openquake_provenance(country_reference_summary):
    first_two = country_reference_summary.read_text().splitlines()[:2]
    assert "OpenQuake" in first_two[0]
    assert "KothaEtAl2020Site" in first_two[1]
