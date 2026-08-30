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

"""Engine for the scenario-exploration notebook.

This module turns the four loss-calculator input sources (exposure,
vulnerability, ground motion, taxonomy map) into

* a :class:`Scenario` bundle,
* a list of structured :class:`Finding` objects (:func:`run_checks`),
* the matplotlib diagnostic panels (:func:`render_panels`, delegating to
  ``plot_scenario_sources``),
* a Leaflet/folium map (:func:`build_map`),
* and small HTML fragments for a report (:func:`findings_table_html`,
  :func:`summary_table_html`).

The check conditions mirror the inline ``PRE-FLIGHT FLAGS`` in
``plot_scenario_sources.py``; keep the two in sync.
"""

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from plot_scenario_sources import (
    IMT_ORDER,
    convex_hull,
    load_exposure,
    load_ground_motion,
    load_taxonomy_map,
    load_vulnerability,
    point_in_polygon,
    read_epicentre,
)

SEVERITY_ORDER = {"critical": 0, "serious": 1, "check": 2, "info": 3}
SEVERITY_COLOUR = {
    "critical": "#e34948",
    "serious": "#eb6834",
    "check": "#eda100",
    "info": "#2a78d6",
}
OCCUPANCY_COLOUR = {"RES": "#2a78d6", "COM": "#eb6834", "IND": "#1baf7a"}


@dataclass
class Finding:
    """One thing worth a human's attention before the calculator runs."""

    severity: str  # critical | serious | check | info
    area: str  # exposure | vulnerability | hazard | combination
    title: str
    detail: str
    advice: str = ""
    points: list = field(default_factory=list)  # (lat, lon) pairs to pin on the map

    @property
    def rank(self):
        return SEVERITY_ORDER.get(self.severity, 9)


@dataclass
class Scenario:
    exposure: list
    ground_motions: list  # [(label, [node, ...], [imt, ...]), ...]
    vulnerability: dict
    taxonomy_map: dict
    epicentre: tuple  # (lon, lat)
    epicentre_basis: str
    paths: dict
    metadata: dict = field(default_factory=dict)


# -------------------- loading -------------------- #


def load_scenario(
    exposure,
    ground_motion,
    vulnerability,
    taxonomy_map,
    epicenter=None,
    runs_csv=None,
    metadata=None,
):
    """Read every source once and return a :class:`Scenario`.

    ``ground_motion`` is one path or a list of paths (one per magnitude).
    ``epicenter`` is an explicit ``(lon, lat)`` or ``None`` to read it from
    ``runs_csv`` / fall back to the ground-motion grid centroid.
    """
    gm_paths = (
        [ground_motion] if isinstance(ground_motion, (str, Path)) else list(ground_motion)
    )
    gm_paths = [str(path) for path in gm_paths]
    epicentre, basis = read_epicentre(runs_csv, epicenter, gm_paths)
    exposure_path = Path(exposure)
    loaded_metadata = _load_metadata(metadata, exposure_path)
    for path in gm_paths:
        sidecar = Path(path).with_suffix(".metadata.json")
        if sidecar.is_file():
            with sidecar.open(encoding="utf-8") as source:
                hazard_metadata = json.load(source)
            loaded_metadata.update(hazard_metadata)
    return Scenario(
        exposure=load_exposure(exposure),
        ground_motions=[load_ground_motion(path) for path in gm_paths],
        vulnerability=load_vulnerability(vulnerability),
        taxonomy_map=load_taxonomy_map(taxonomy_map),
        epicentre=epicentre,
        epicentre_basis=basis,
        paths={
            "exposure": str(exposure),
            "ground_motion": gm_paths,
            "vulnerability": str(vulnerability),
            "taxonomy_map": str(taxonomy_map),
        },
        metadata=loaded_metadata,
    )


def _load_metadata(metadata, exposure_path):
    """Load optional exposure/reference metadata, with a sidecar convention."""
    if isinstance(metadata, dict):
        return dict(metadata)
    candidate = (
        Path(metadata) if metadata else exposure_path.with_name("exposure_metadata.json")
    )
    if not candidate.is_file():
        return {}
    with candidate.open(encoding="utf-8") as source:
        payload = json.load(source)
    payload["metadata_path"] = str(candidate)
    return payload


# -------------------- summary -------------------- #


def summary_stats(scenario):
    """Headline numbers for the narrative, as an ordered ``dict``."""
    rows = scenario.exposure
    finite = [row for row in rows if row["number"] and math.isfinite(row["number"])]
    total_number = sum(row["number"] for row in finite)
    total_structural = sum(
        row["structural"] for row in rows if math.isfinite(row["structural"])
    )
    total_night = sum(row["night"] for row in rows if math.isfinite(row["night"]))
    lons = [row["lon"] for row in rows]
    lats = [row["lat"] for row in rows]
    stats = {
        "exposure rows": f"{len(rows):,}",
        "distinct entity locations": f"{len({(r['lon'], r['lat']) for r in rows}):,}",
        "distinct taxonomy strings": len({row["taxonomy"] for row in rows}),
        "occupancy classes": ", ".join(sorted({row.get("occupancy", "?") for row in rows})),
        "total buildings": f"{total_number:,.0f}",
        "total structural value": f"{total_structural:,.0f} "
        f"{scenario.metadata.get('currency', '(currency/basis unspecified)')}",
        "people inside at night (modelled)": f"{total_night:,.0f}",
        "bounding box (lon)": f"{min(lons):.4f} .. {max(lons):.4f}",
        "bounding box (lat)": f"{min(lats):.4f} .. {max(lats):.4f}",
        "epicentre (lon, lat)": f"{scenario.epicentre[0]:.4f}, {scenario.epicentre[1]:.4f}",
        "epicentre source": scenario.epicentre_basis,
        "ground-motion files": ", ".join(label for label, _, _ in scenario.ground_motions),
        "intensity measure types": ", ".join(
            sorted({imt for _, _, imts in scenario.ground_motions for imt in imts})
        ),
        "vulnerability functions": len(
            [name for name in scenario.vulnerability if name != "vulnerability_model"]
        ),
        "taxonomy-map entries": len(scenario.taxonomy_map),
    }
    reference = scenario.metadata.get("reference_population")
    if reference:
        difference = total_night - float(reference)
        stats["reference resident population"] = f"{float(reference):,.0f}"
        stats["population discrepancy"] = (
            f"{difference:+,.0f} ({difference / float(reference):+.1%})"
        )
        stats["population reference"] = scenario.metadata.get(
            "reference_population_label", "external reference"
        )
    stats["exposure dataset"] = scenario.metadata.get(
        "dataset_description", "No dataset description supplied"
    )
    return stats


# -------------------- checks -------------------- #


def run_checks(scenario):
    """Every :class:`Finding` for ``scenario``, most severe first."""
    findings = []
    findings += _check_exposure(scenario)
    findings += _check_vulnerability(scenario)
    findings += _check_hazard(scenario)
    findings += _check_combination(scenario)
    findings.sort(key=lambda finding: (finding.rank, finding.area, finding.title))
    return findings


def _check_exposure(scenario):
    rows = scenario.exposure
    findings = []

    invalid_coordinates = [
        row
        for row in rows
        if not math.isfinite(row["lon"])
        or not math.isfinite(row["lat"])
        or not -180 <= row["lon"] <= 180
        or not -90 <= row["lat"] <= 90
    ]
    if invalid_coordinates:
        findings.append(
            Finding(
                "critical",
                "exposure",
                "Invalid coordinates",
                f"{len(invalid_coordinates)} row(s) have missing or out-of-range lon/lat.",
                "Quarantine these rows before spatial interpolation.",
            )
        )

    bad_number = [row["id"] for row in rows if not (row["number"] > 0)]
    if bad_number:
        findings.append(
            Finding(
                "check",
                "exposure",
                "Rows with a non-positive building count",
                f"{len(bad_number)} row(s) have number <= 0 or non-numeric, "
                f"e.g. {', '.join(map(str, bad_number[:5]))}.",
                "These rows contribute no exposed value; drop them or fix the source.",
            )
        )
    bad_money = [
        row["id"]
        for row in rows
        if not math.isfinite(row["structural"]) or row["structural"] < 0
    ]
    if bad_money:
        findings.append(
            Finding(
                "serious",
                "exposure",
                "Rows with missing or negative structural value",
                f"{len(bad_money)} row(s), e.g. {', '.join(map(str, bad_money[:5]))}.",
                "Structural loss for these rows will be wrong or zero.",
            )
        )

    bad_night = [
        row["id"] for row in rows if not math.isfinite(row["night"]) or row["night"] < 0
    ]
    if bad_night:
        findings.append(
            Finding(
                "serious",
                "exposure",
                "Rows with missing or negative night population",
                f"{len(bad_night)} row(s), e.g. {', '.join(map(str, bad_night[:5]))}.",
                "Human-loss calculations cannot use these occupant counts safely.",
            )
        )

    bad_assets = [
        row["id"]
        for row in rows
        if "asset_count" in row
        and (
            not math.isfinite(_number(row.get("asset_count")))
            or _number(row.get("asset_count")) <= 0
        )
    ]
    if bad_assets:
        findings.append(
            Finding(
                "check",
                "exposure",
                "Rows without contributing assets",
                f"{len(bad_assets)} row(s) have asset_count <= 0 or invalid.",
                "Trace the entity-asset join; a scenario row should name at least one asset.",
            )
        )

    allowed = {"RES", "COM", "IND"}
    odd_occ = sorted({row.get("occupancy", "?") for row in rows} - allowed)
    if odd_occ:
        findings.append(
            Finding(
                "check",
                "exposure",
                "Unexpected occupancy codes",
                f"Found {', '.join(odd_occ)}; the pipeline groups occupancy into "
                "RES / COM / IND only.",
                "Confirm these are handled the way you expect downstream.",
            )
        )
    mismatch = [
        row["id"] for row in rows if row["taxonomy"].rsplit("/", 1)[-1] != row.get("occupancy")
    ]
    if mismatch:
        findings.append(
            Finding(
                "check",
                "exposure",
                "Occupancy column disagrees with the taxonomy suffix",
                f"{len(mismatch)} row(s), e.g. {', '.join(map(str, mismatch[:5]))}.",
                "One of the two is stale; they should always match.",
            )
        )

    duplicates = _duplicates([row["id"] for row in rows])
    if duplicates:
        findings.append(
            Finding(
                "check",
                "exposure",
                "Duplicate exposure ids",
                f"{len(duplicates)} id(s) repeat, e.g. {', '.join(map(str, duplicates[:5]))}.",
                "Ids should be unique per entity/function row.",
            )
        )

    findings += _check_night_occupancy(rows)
    findings += _check_structural_spread(rows)
    findings += _check_population_reference(scenario)
    return findings


def _check_population_reference(scenario):
    reference = _number(scenario.metadata.get("reference_population"))
    if not math.isfinite(reference) or reference <= 0:
        return [
            Finding(
                "info",
                "exposure",
                "No external population benchmark supplied",
                "The modelled night population cannot be checked against a dated reference.",
                "Add exposure_metadata.json with reference_population, label, URL and date.",
            )
        ]
    modelled = sum(_safe(row["night"]) for row in scenario.exposure)
    difference = modelled - reference
    ratio = difference / reference
    if abs(ratio) < 0.1:
        return []
    return [
        Finding(
            "serious" if abs(ratio) >= 0.25 else "check",
            "exposure",
            "Modelled night population differs from the reference population",
            f"Exposure has {modelled:,.0f} people versus {reference:,.0f}; discrepancy "
            f"{difference:+,.0f} ({ratio:+.1%}).",
            "Do not automatically rescale: first check the exposure vintage, occupancy "
            "definition, non-resident population and spatial coverage.",
        )
    ]


def _check_night_occupancy(rows):
    totals = {}
    for row in rows:
        bucket = totals.setdefault(row.get("occupancy", "?"), [0.0, 0.0])
        if math.isfinite(row["night"]):
            bucket[0] += row["night"]
        if math.isfinite(row["number"]) and row["number"] > 0:
            bucket[1] += row["number"]
    rate = {key: (night / number if number else 0.0) for key, (night, number) in totals.items()}
    res_rate = rate.get("RES", math.inf)
    backwards = [key for key in ("COM", "IND") if rate.get(key, 0.0) >= res_rate]
    if not backwards:
        return []
    detail = "; ".join(
        f"{key} {rate[key]:.1f}/building" for key in ("RES", "COM", "IND") if key in rate
    )
    return [
        Finding(
            "serious",
            "exposure",
            "Night occupancy per building is not residential-dominated",
            f"{detail}. At night, occupants per building should be far higher for RES "
            f"than for {', '.join(backwards)}.",
            "The 'night' field looks like a total (or daytime) occupancy, not a "
            "night-time one - fatality estimates would be misallocated.",
        )
    ]


def _check_structural_spread(rows):
    per_building = sorted(
        row["structural"] / row["number"]
        for row in rows
        if row["number"] > 0 and math.isfinite(row["structural"])
    )
    if not per_building:
        return []
    low, mid, high = per_building[0], per_building[len(per_building) // 2], per_building[-1]
    if high > 50 * mid or (low > 0 and low < mid / 50):
        return [
            Finding(
                "check",
                "exposure",
                "Structural value per building spans a wide range",
                f"{low:,.0f} .. {high:,.0f} (median {mid:,.0f}).",
                "Look for a unit or currency mix-up in the source.",
            )
        ]
    return []


def _check_vulnerability(scenario):
    findings = []
    vulnerability = scenario.vulnerability
    taxonomy_map = scenario.taxonomy_map
    exposure_taxonomies = sorted({row["taxonomy"] for row in scenario.exposure})

    unmapped = [tax for tax in exposure_taxonomies if tax not in taxonomy_map]
    if unmapped:
        findings.append(
            Finding(
                "critical",
                "vulnerability",
                "Exposure taxonomy strings missing from the taxonomy map",
                f"{len(unmapped)}: {', '.join(unmapped[:8])}"
                + ("..." if len(unmapped) > 8 else ""),
                "Every exposure taxonomy must map to a function id or the run aborts.",
            )
        )
    targets = sorted(set(taxonomy_map.values()))
    dangling = [name for name in targets if name not in vulnerability]
    if dangling:
        findings.append(
            Finding(
                "critical",
                "vulnerability",
                "Taxonomy-map targets with no vulnerability function",
                f"{len(dangling)}: {', '.join(dangling[:8])}"
                + ("..." if len(dangling) > 8 else ""),
                "The conversion column must name an <id> present in the model XML.",
            )
        )
    used = set(targets) & set(vulnerability)
    unused = sorted(
        name for name in vulnerability if name not in used and name != "vulnerability_model"
    )
    if unused:
        findings.append(
            Finding(
                "info",
                "vulnerability",
                "Vulnerability functions never referenced",
                f"{len(unused)} of "
                f"{len(vulnerability) - 1} functions are unused for this exposure.",
                "Expected when the model covers more building classes than the country has.",
            )
        )
    for name, function in vulnerability.items():
        if name == "vulnerability_model":
            continue
        imls, ratios = function.get("imv", []), function.get("lr", [])
        problems = []
        if not imls or len(imls) != len(ratios):
            problems.append("IML and mean-loss-ratio arrays are empty or differ in length")
        if any(not math.isfinite(value) for value in imls + ratios):
            problems.append("curve contains a non-finite value")
        if any(right <= left for left, right in zip(imls, imls[1:])):
            problems.append("intensity levels are not strictly increasing")
        if any(value < 0 or value > 1 for value in ratios):
            problems.append("mean loss ratios fall outside 0..1")
        if any(right < left for left, right in zip(ratios, ratios[1:])):
            problems.append("mean loss ratio decreases as shaking increases")
        if problems:
            findings.append(
                Finding(
                    "serious",
                    "vulnerability",
                    f"Questionable vulnerability curve: {name}",
                    "; ".join(problems) + ".",
                    "Review the upstream model and conversion before calculating loss.",
                )
            )
    return findings


def _check_hazard(scenario):
    findings = []
    gm = scenario.ground_motions
    available = {imt for _, _, imts in gm for imt in imts}

    hazard = scenario.metadata.get("hazard", {})
    engine = str(hazard.get("engine", "")).lower()
    if "openquake" not in engine:
        findings.append(
            Finding(
                "check",
                "hazard",
                "Hazard is not identified as an OpenQuake calculation",
                hazard.get(
                    "description",
                    "No hazard-engine provenance was supplied with these fields.",
                ),
                "Generate a scenario in OpenQuake, export gmf_data and sitemesh, then "
                "convert them with earthquake-gen/import_gmf.py.",
            )
        )

    required = {
        scenario.vulnerability[name]["imt"]
        for name in set(scenario.taxonomy_map.values())
        if name in scenario.vulnerability
    }
    missing = sorted(imt for imt in required if imt and imt not in available)
    if missing:
        findings.append(
            Finding(
                "critical",
                "hazard",
                "Ground motion is missing intensity measure types the model needs",
                f"Mapped functions need {', '.join(sorted(required))}; "
                f"the ground-motion files provide {', '.join(sorted(available))}.",
                "Add the missing gmv_ column(s) or an intensity-type map.",
            )
        )

    peak_pga = {}
    for label, nodes, imts in gm:
        if "PGA" in imts:
            values = [node["PGA"] for node in nodes if math.isfinite(node["PGA"])]
            if values:
                peak_pga[label] = max(values)
    if len(peak_pga) >= 2:
        low, high = min(peak_pga.values()), max(peak_pga.values())
        if low > 0 and high / low < 1.5:
            findings.append(
                Finding(
                    "check",
                    "hazard",
                    "Peak PGA barely changes with magnitude",
                    "Peak PGA across "
                    + ", ".join(peak_pga)
                    + f" spans only {high / low:.2f}x ({low:.2f} .. {high:.2f} g).",
                    "Near-linear magnitude scaling and/or a value cap is flattening "
                    "the set - compare against a real GMPE (e.g. an OpenQuake scenario).",
                )
            )
    for label, nodes, imts in gm:
        invalid = [
            (imt, node.get(imt))
            for node in nodes
            for imt in imts
            if not math.isfinite(node.get(imt, math.nan)) or node.get(imt, -1) < 0
        ]
        if invalid:
            findings.append(
                Finding(
                    "critical",
                    "hazard",
                    f"Ground motion {label}: invalid intensity values",
                    f"{len(invalid)} value(s) are non-finite or negative.",
                    "Reject the affected realization or regenerate/export it.",
                )
            )
        duplicate_nodes = _duplicates([(node["lon"], node["lat"]) for node in nodes])
        if duplicate_nodes:
            findings.append(
                Finding(
                    "serious",
                    "hazard",
                    f"Ground motion {label}: duplicate site coordinates",
                    f"{len(duplicate_nodes)} coordinate pair(s) repeat.",
                    "Select one OpenQuake realization/event before interpolation.",
                )
            )
        if "PGA" not in imts:
            continue
        values = [node["PGA"] for node in nodes if math.isfinite(node["PGA"])]
        if not values:
            continue
        ceiling = max(values)
        at_ceiling = sum(1 for value in values if ceiling - value < 1e-9)
        if at_ceiling / len(values) > 0.25:
            findings.append(
                Finding(
                    "check",
                    "hazard",
                    f"Ground motion {label}: PGA is saturated over much of the grid",
                    f"{at_ceiling}/{len(values)} nodes sit at the maximum {ceiling:.2f} g.",
                    "A flat field removes the spatial gradient the interpolation needs.",
                )
            )
        spread = ceiling / min(values) if min(values) else math.inf
        if spread < 2.5:
            findings.append(
                Finding(
                    "info",
                    "hazard",
                    f"Ground motion {label}: field is nearly uniform",
                    f"PGA varies only {spread:.1f}x across the whole grid.",
                    "Every asset shakes at a similar level, so losses track the "
                    "vulnerability mix more than location.",
                )
            )

    findings += _check_spectral_shape(gm)
    return findings


def _check_spectral_shape(gm):
    flat = True
    seen = False
    for _, nodes, imts in gm:
        if "PGA" not in imts:
            continue
        for imt in ("SA(0.3)", "SA(0.6)", "SA(1.0)"):
            if imt not in imts:
                continue
            ratios = [node[imt] / node["PGA"] for node in nodes if node["PGA"]]
            if not ratios:
                continue
            seen = True
            if max(ratios) - min(ratios) > 0.02 * max(ratios):
                flat = False
    if seen and flat:
        return [
            Finding(
                "info",
                "hazard",
                "Spectral shape is fixed",
                "SA(T)/PGA is constant with distance and magnitude across the grid.",
                "The spectra come from fixed ratios, not a ground-motion model; fine "
                "for a teaching scenario, not for a real event.",
            )
        ]
    return []


def _check_combination(scenario):
    label, nodes, _ = scenario.ground_motions[0]
    hull = convex_hull([(node["lon"], node["lat"]) for node in nodes])
    outside = [
        row
        for row in scenario.exposure
        if len(hull) >= 3 and not point_in_polygon(row["lon"], row["lat"], hull)
    ]
    if not outside:
        return []
    return [
        Finding(
            "serious",
            "combination",
            "Exposure lies outside the ground-motion footprint",
            f"{len(outside)} exposure row(s) fall outside the convex hull of the "
            f"{label} ground-motion grid.",
            "The calculator only keeps assets inside the hull; widen the grid or "
            "the padding so the whole portfolio is covered.",
            points=[(row["lat"], row["lon"]) for row in outside[:500]],
        )
    ]


def _duplicates(values):
    seen = set()
    repeated = []
    for value in values:
        if value in seen:
            repeated.append(value)
        seen.add(value)
    return sorted(set(repeated))


# -------------------- matplotlib panels -------------------- #


def render_panels(scenario, out_dir):
    """Write the ``plot_scenario_sources`` panels; return ``{name: Path}``.

    ``flags`` accumulated by the panels are ignored here - :func:`run_checks` is
    the structured source of truth.
    """
    import plot_scenario_sources as pss

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sink = []
    gm_paths = scenario.paths["ground_motion"]
    panels = {
        "exposure_map": lambda: pss.panel_exposure_map(
            scenario.exposure, gm_paths, out_dir, sink
        ),
        "night_per_building": lambda: pss.panel_night_per_building(
            scenario.exposure, out_dir, sink
        ),
        "structural_value": lambda: pss.panel_structural_value(
            scenario.exposure, out_dir, sink
        ),
        "taxonomy_composition": lambda: pss.panel_taxonomy_composition(
            scenario.exposure, out_dir, sink
        ),
        "vulnerability_curves": lambda: pss.panel_vulnerability_curves(
            scenario.vulnerability, scenario.taxonomy_map, gm_paths, out_dir, sink
        ),
        "coverage_matrix": lambda: pss.panel_coverage_matrix(
            scenario.exposure, scenario.taxonomy_map, scenario.vulnerability, out_dir, sink
        ),
        "choose_function_probe": lambda: pss.panel_choose_function_probe(
            scenario.paths["vulnerability"], out_dir, sink
        ),
        "ground_motion_decay": lambda: pss.panel_ground_motion_decay(
            gm_paths, scenario.epicentre, out_dir, sink
        ),
        "spectral_ratio": lambda: pss.panel_spectral_ratio(
            gm_paths, scenario.epicentre, out_dir, sink
        ),
        "ground_motion_fields": lambda: pss.panel_ground_motion_fields(
            scenario.exposure, gm_paths, out_dir, sink
        ),
    }
    return {name: builder() for name, builder in panels.items()}


# -------------------- folium map -------------------- #


def build_map(scenario, findings=None, max_markers=3000):
    """A Leaflet map with layered exposure, ground motion and flagged points."""
    import branca.colormap as cm
    import folium
    from folium.plugins import HeatMap

    rows = scenario.exposure
    findings = findings or []
    centre = [scenario.epicentre[1], scenario.epicentre[0]]
    fmap = folium.Map(location=centre, zoom_start=12, tiles="OpenStreetMap", control_scale=True)

    _add_exposure_layer(folium, fmap, rows, max_markers)
    _add_value_heat_layer(HeatMap, fmap, rows)
    _add_ground_motion_layers(folium, cm, fmap, scenario)
    _add_hull_layer(folium, fmap, scenario)

    folium.Marker(
        centre,
        tooltip="epicentre",
        popup=f"epicentre<br>{scenario.epicentre[1]:.4f}, {scenario.epicentre[0]:.4f}",
        icon=folium.Icon(color="black", icon="star"),
    ).add_to(fmap)

    flagged = [point for finding in findings for point in finding.points]
    if flagged:
        group = folium.FeatureGroup(name=f"Flagged points ({len(flagged)})", show=True)
        for lat, lon in flagged:
            folium.CircleMarker(
                [lat, lon],
                radius=6,
                color="#e34948",
                weight=2,
                fill=False,
                tooltip="outside ground-motion hull",
            ).add_to(group)
        group.add_to(fmap)

    _fit_bounds(fmap, rows)
    folium.LayerControl(collapsed=False).add_to(fmap)
    return fmap


def _add_exposure_layer(folium, fmap, rows, max_markers):
    entities = {}
    for row in rows:
        key = (round(row["lat"], 6), round(row["lon"], 6))
        bucket = entities.setdefault(
            key, {"structural": 0.0, "number": 0.0, "night": 0.0, "by_occ": {}}
        )
        bucket["structural"] += _safe(row["structural"])
        bucket["number"] += _safe(row["number"])
        bucket["night"] += _safe(row["night"])
        bucket["by_occ"][row.get("occupancy", "?")] = bucket["by_occ"].get(
            row.get("occupancy", "?"), 0.0
        ) + _safe(row["structural"])
    ranked = sorted(entities.items(), key=lambda item: -item[1]["structural"])
    if len(ranked) > max_markers:
        ranked = ranked[:max_markers]
        name = f"Exposure entities (top {max_markers} by value)"
    else:
        name = f"Exposure entities ({len(ranked)})"
    max_value = max((data["structural"] for _, data in ranked), default=1.0) or 1.0
    group = folium.FeatureGroup(name=name, show=True)
    for (lat, lon), data in ranked:
        dominant = max(data["by_occ"], key=data["by_occ"].get) if data["by_occ"] else "?"
        radius = 3 + 12 * math.sqrt(data["structural"] / max_value)
        popup = (
            f"<b>{dominant}</b><br>buildings: {data['number']:,.1f}<br>"
            f"structural: {data['structural']:,.0f}<br>night: {data['night']:,.1f}"
        )
        folium.CircleMarker(
            [lat, lon],
            radius=radius,
            color=OCCUPANCY_COLOUR.get(dominant, "#4a3aa7"),
            weight=1,
            fill=True,
            fill_opacity=0.55,
            popup=folium.Popup(popup, max_width=240),
        ).add_to(group)
    group.add_to(fmap)


def _add_value_heat_layer(HeatMap, fmap, rows):
    # Aggregate to entity locations so the layer stays light in the exported HTML.
    by_location = {}
    for row in rows:
        if not (math.isfinite(row["structural"]) and row["structural"] > 0):
            continue
        key = (round(row["lat"], 6), round(row["lon"], 6))
        by_location[key] = by_location.get(key, 0.0) + row["structural"]
    points = [[lat, lon, value] for (lat, lon), value in by_location.items()]
    if points:
        HeatMap(points, name="Structural value heat", radius=14, blur=18, show=False).add_to(
            fmap
        )


def _add_ground_motion_layers(folium, cm, fmap, scenario):
    for label, nodes, imts in scenario.ground_motions:
        if "PGA" not in imts:
            continue
        values = [node["PGA"] for node in nodes if math.isfinite(node["PGA"])]
        if not values:
            continue
        ramp = cm.LinearColormap(
            ["#ffffb2", "#fecc5c", "#fd8d3c", "#e31a1c"],
            vmin=min(values),
            vmax=max(values),
            caption=f"PGA (g) - {label}",
        )
        group = folium.FeatureGroup(name=f"Ground motion PGA - {label}", show=False)
        for node in nodes:
            pga = node["PGA"]
            tooltip = ", ".join(f"{imt} {node[imt]:.2f}" for imt in IMT_ORDER if imt in node)
            folium.CircleMarker(
                [node["lat"], node["lon"]],
                radius=9,
                color=None,
                weight=0,
                fill=True,
                fill_color=ramp(pga) if math.isfinite(pga) else "#cccccc",
                fill_opacity=0.7,
                tooltip=tooltip,
            ).add_to(group)
        group.add_to(fmap)
        ramp.add_to(fmap)


def _add_hull_layer(folium, fmap, scenario):
    label, nodes, _ = scenario.ground_motions[0]
    hull = convex_hull([(node["lon"], node["lat"]) for node in nodes])
    if len(hull) >= 3:
        folium.Polygon(
            [(lat, lon) for lon, lat in hull],
            color="#2a78d6",
            weight=2,
            fill=True,
            fill_opacity=0.05,
            popup=f"{label} ground-motion hull",
            tooltip="ground-motion hull",
        ).add_to(fmap)


def _fit_bounds(fmap, rows):
    lats = [row["lat"] for row in rows]
    lons = [row["lon"] for row in rows]
    if lats and lons:
        fmap.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]])


def _safe(value):
    return value if isinstance(value, (int, float)) and math.isfinite(value) else 0.0


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def vulnerability_notes(scenario):
    """Human-readable notes about the functions actually used by the exposure."""
    counts = {}
    for row in scenario.exposure:
        target = scenario.taxonomy_map.get(row["taxonomy"], row["taxonomy"])
        counts[target] = counts.get(target, 0.0) + _safe(row["number"])
    notes = []
    for name, buildings in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        function = scenario.vulnerability.get(name)
        if not function:
            notes.append(
                f"{name}: missing function; mapped exposure {buildings:,.1f} buildings"
            )
            continue
        ratios = function.get("lr", [])
        imls = function.get("imv", [])
        extent = (
            f"{imls[0]:g}..{imls[-1]:g} g; mean LR {min(ratios):.3f}..{max(ratios):.3f}"
            if imls and ratios
            else "incomplete curve"
        )
        notes.append(
            f"{name}: {function.get('imt') or 'unknown IMT'}, {extent}; "
            f"mapped exposure {buildings:,.1f} buildings"
        )
    return notes


# -------------------- report fragments -------------------- #


def findings_table_html(findings):
    """A standalone HTML table of findings, most severe first."""
    if not findings:
        return (
            "<p style='font-family:system-ui;color:#1baf7a'>"
            "No issues flagged. The inputs are internally consistent.</p>"
        )
    head = (
        "<table style='border-collapse:collapse;font-family:system-ui;font-size:13px'>"
        "<thead><tr>"
        "<th style='text-align:left;padding:6px 10px'>severity</th>"
        "<th style='text-align:left;padding:6px 10px'>area</th>"
        "<th style='text-align:left;padding:6px 10px'>finding</th>"
        "<th style='text-align:left;padding:6px 10px'>what to check</th>"
        "</tr></thead><tbody>"
    )
    body = []
    for finding in findings:
        colour = SEVERITY_COLOUR.get(finding.severity, "#52514e")
        body.append(
            "<tr style='border-top:1px solid #e6e6e2'>"
            f"<td style='padding:6px 10px;color:{colour};font-weight:600'>"
            f"{finding.severity.upper()}</td>"
            f"<td style='padding:6px 10px'>{finding.area}</td>"
            f"<td style='padding:6px 10px'><b>{_escape(finding.title)}</b><br>"
            f"<span style='color:#52514e'>{_escape(finding.detail)}</span></td>"
            f"<td style='padding:6px 10px;color:#52514e'>{_escape(finding.advice)}</td>"
            "</tr>"
        )
    return head + "".join(body) + "</tbody></table>"


def summary_table_html(scenario):
    stats = summary_stats(scenario)
    rows = "".join(
        "<tr style='border-top:1px solid #e6e6e2'>"
        f"<td style='padding:4px 10px;color:#52514e'>{_escape(key)}</td>"
        f"<td style='padding:4px 10px'><b>{_escape(str(value))}</b></td></tr>"
        for key, value in stats.items()
    )


def vulnerability_notes_html(scenario):
    """Render the used-function notes for the notebook and exported report."""
    items = "".join(f"<li>{_escape(note)}</li>" for note in vulnerability_notes(scenario))
    return (
        "<div style='font-family:system-ui;font-size:13px'>"
        "<p><b>Functions used by this exposure</b></p><ul>" + items + "</ul>"
        "<p style='color:#52514e'>Mean loss ratio is the expected fraction of structural "
        "value lost at an intensity level. It is not a probability of collapse and does not "
        "include uncertainty unless the consuming calculation explicitly uses it.</p></div>"
    )
    return (
        "<table style='border-collapse:collapse;font-family:system-ui;font-size:13px'>"
        + rows
        + "</table>"
    )


def findings_text(findings):
    """Plain-text rendering for logs / CI."""
    if not findings:
        return "no issues flagged"
    lines = []
    for finding in findings:
        lines.append(
            f"[{finding.severity.upper():8}] {finding.area}: {finding.title} - "
            f"{finding.detail}"
        )
    return "\n".join(lines)


def _escape(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
