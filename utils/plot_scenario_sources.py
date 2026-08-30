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

"""Exploratory graphs of a loss-calculator scenario's *input* sources.

Run this before ``run_country_examples`` / ``main.py`` to eyeball the exposure,
vulnerability and ground-motion inputs against one another. Every panel is built
to surface a specific class of mistake; a short PRE-FLIGHT FLAGS summary is also
printed to stdout so the script is usable in CI.

Inputs may be given as a scenario directory laid out like the release bundle
(``<dir>/inputs/{exposure.csv,ground_motion_mw*.csv,vulnerability_structural.xml,
taxonomy_mapping.csv}`` and an optional ``<dir>/registry/runs.csv``) or as
explicit paths. Nothing is written except PNGs under ``--out``.
"""

import argparse
import csv
import math
import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Polygon as MplPolygon  # noqa: E402

# -------------------- palette (validated data-viz reference instance) -------------------- #

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
MUTED = "#52514e"
GRID = "#e6e6e2"
FLAG = "#e34948"
OK = "#1baf7a"
# Categorical slots in fixed order; colour follows the entity, never its rank.
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7"]
OCCUPANCY_COLOUR = {"RES": "#2a78d6", "COM": "#eb6834", "IND": "#1baf7a"}
# Magnitude is an ordered magnitude, so a single-hue ramp, low -> high = light -> dark.
MAGNITUDE_RAMP = ["#9ec5f4", "#3987e5", "#184f95"]

IMT_ORDER = ["PGA", "SA(0.3)", "SA(0.6)", "SA(1.0)"]
EARTH_RADIUS_KM = 6371.0

# Occupancy codes worth probing through choose_function: the four that map cleanly
# plus the ones that are silently folded into COM / IND.
PROBE_OCCUPANCIES = ["RES", "COM", "IND", "AGR", "ASS1", "GOV", "EDU1", "HEA2"]
# Materials: the ones choose_function knows, then ones that hit the None fallback.
PROBE_MATERIALS = ["CR", "S", "W", "MR", "MUR", "PC", "SRC", "ADO", "CB", "MATO"]


# -------------------- loading -------------------- #


def resolve_inputs(args):
    """Fill missing paths from ``--scenario-dir`` using the release-bundle layout."""
    exposure = args.exposure
    ground_motions = list(args.ground_motion or [])
    vulnerability = args.vulnerability
    taxonomy_map = args.taxonomy_map
    runs_csv = args.runs_csv

    if args.scenario_dir:
        base = Path(args.scenario_dir)
        inputs = base / "inputs" if (base / "inputs").is_dir() else base
        exposure = exposure or _first(inputs, ["exposure.csv"])
        vulnerability = vulnerability or _first(inputs, ["vulnerability_structural.xml"])
        taxonomy_map = taxonomy_map or _first(inputs, ["taxonomy_mapping.csv"])
        if not ground_motions:
            ground_motions = sorted(str(p) for p in inputs.glob("ground_motion_*.csv"))
        if runs_csv is None:
            candidate = base / "registry" / "runs.csv"
            runs_csv = str(candidate) if candidate.is_file() else None

    missing = [
        name
        for name, value in [
            ("exposure", exposure),
            ("ground-motion", ground_motions),
            ("vulnerability", vulnerability),
            ("taxonomy-map", taxonomy_map),
        ]
        if not value
    ]
    if missing:
        raise SystemExit(f"missing required input(s): {', '.join(missing)}")
    return exposure, ground_motions, vulnerability, taxonomy_map, runs_csv


def _first(directory, names):
    for name in names:
        path = Path(directory) / name
        if path.is_file():
            return str(path)
    return None


def read_csv_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def load_exposure(path):
    rows = read_csv_rows(path)
    for row in rows:
        for key in ("lon", "lat", "number", "structural", "night"):
            row[key] = _float(row.get(key))
    return rows


def _float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def load_ground_motion(path):
    """Return ``(label, [{lon,lat,IMT:value,...}], [imt,...])`` for one GM CSV."""
    rows = read_csv_rows(path)
    imts = [
        header[4:] for header in (rows[0].keys() if rows else []) if header.startswith("gmv_")
    ]
    parsed = []
    for row in rows:
        record = {"lon": _float(row["lon"]), "lat": _float(row["lat"])}
        for imt in imts:
            record[imt] = _float(row[f"gmv_{imt}"])
        parsed.append(record)
    label = Path(path).stem.replace("ground_motion_", "") or Path(path).stem
    return label, parsed, imts


def load_vulnerability(path):
    """``{function_id: {"imt": str, "imv": [float], "lr": [float]}}``."""
    root = ElementTree.parse(path).getroot()
    functions = {}
    for element in root.iter():
        if not element.tag.endswith("vulnerabilityFunction"):
            continue
        entry = {"imt": None, "imv": [], "lr": []}
        for child in element:
            if child.tag.endswith("imls"):
                entry["imt"] = child.attrib.get("imt")
                entry["imv"] = [float(token) for token in child.text.split()]
            elif child.tag.endswith("meanLRs"):
                entry["lr"] = [float(token) for token in child.text.split()]
        functions[element.attrib["id"]] = entry
    return functions


def load_taxonomy_map(path):
    rows = read_csv_rows(path)
    return {row["taxonomy"]: row.get("conversion", row["taxonomy"]) for row in rows}


def read_epicentre(runs_csv, explicit, ground_motions):
    if explicit:
        return tuple(explicit), "given on the command line"
    if runs_csv and Path(runs_csv).is_file():
        for row in read_csv_rows(runs_csv):
            try:
                return (
                    float(row["epicenter_lon"]),
                    float(row["epicenter_lat"]),
                ), f"registry runs.csv ({row.get('run_id', '?')})"
            except (KeyError, ValueError):
                continue
    _, nodes, _ = load_ground_motion(ground_motions[0])
    lons = [node["lon"] for node in nodes]
    lats = [node["lat"] for node in nodes]
    return (
        (min(lons) + max(lons)) / 2,
        (min(lats) + max(lats)) / 2,
    ), "ground-motion grid centroid (fallback)"


# -------------------- geometry helpers -------------------- #


def haversine_km(lon, lat, event_lon, event_lat):
    phi1, phi2 = math.radians(lat), math.radians(event_lat)
    dphi = math.radians(event_lat - lat)
    dlambda = math.radians(event_lon - lon)
    inner = (
        math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(inner))


def convex_hull(points):
    points = sorted(set(points))
    if len(points) <= 2:
        return points

    def cross(origin, first, second):
        return (first[0] - origin[0]) * (second[1] - origin[1]) - (first[1] - origin[1]) * (
            second[0] - origin[0]
        )

    lower = []
    for point in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper = []
    for point in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def point_in_polygon(x, y, polygon):
    inside = False
    count = len(polygon)
    for index in range(count):
        x1, y1 = polygon[index]
        x2, y2 = polygon[(index + 1) % count]
        if (y1 > y) != (y2 > y):
            crossing = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < crossing:
                inside = not inside
    return inside


# -------------------- styling -------------------- #


def new_figure(rows, cols, width, height, title):
    figure, axes = plt.subplots(rows, cols, figsize=(width, height))
    figure.patch.set_facecolor(SURFACE)
    figure.suptitle(title, fontsize=13, fontweight="bold", color=INK, x=0.02, ha="left")
    return figure, axes


def style_axes(ax, title=None):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(True, color=GRID, linewidth=0.6, alpha=1.0)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=10, color=INK, loc="left")


def save(figure, out_dir, name, flags_line):
    figure.text(
        0.02,
        0.005,
        flags_line,
        fontsize=7.5,
        color=MUTED,
        ha="left",
        va="bottom",
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        figure.tight_layout(rect=(0, 0.03, 1, 0.95))
    path = Path(out_dir) / name
    figure.savefig(path, dpi=130, facecolor=SURFACE)
    plt.close(figure)
    return path


# -------------------- panels -------------------- #


def panel_exposure_map(exposure, ground_motions, out_dir, flags):
    _, nodes, _ = load_ground_motion(ground_motions[0])
    gm_points = [(node["lon"], node["lat"]) for node in nodes]
    hull = convex_hull(gm_points)

    outside = [row for row in exposure if not point_in_polygon(row["lon"], row["lat"], hull)]
    if outside:
        flags.append(
            f"CRITICAL exposure: {len(outside)} entity row(s) fall outside the "
            "ground-motion hull and will be dropped before calculation"
        )

    occupancies = [
        key
        for key in ("RES", "COM", "IND")
        if any(row.get("occupancy") == key for row in exposure)
    ]
    occupancies += sorted({row.get("occupancy", "?") for row in exposure} - set(occupancies))
    figure, axes = new_figure(
        1,
        len(occupancies),
        4.6 * len(occupancies),
        4.9,
        "Exposure locations vs ground-motion coverage (one panel per occupancy)",
    )
    if len(occupancies) == 1:
        axes = [axes]
    gm_x = [point[0] for point in gm_points]
    gm_y = [point[1] for point in gm_points]
    for ax, occupancy in zip(axes, occupancies):
        subset = [row for row in exposure if row.get("occupancy") == occupancy]
        style_axes(ax, f"{occupancy}  ({len(subset):,} rows)")
        if len(hull) >= 3:
            ax.add_patch(
                MplPolygon(
                    hull,
                    closed=True,
                    facecolor=CATEGORICAL[0],
                    alpha=0.06,
                    edgecolor=CATEGORICAL[0],
                    linewidth=1.0,
                )
            )
        ax.scatter(
            gm_x, gm_y, marker="s", s=22, facecolors="none", edgecolors=MUTED, linewidths=0.6
        )
        ax.scatter(
            [row["lon"] for row in subset],
            [row["lat"] for row in subset],
            s=5,
            color=OCCUPANCY_COLOUR.get(occupancy, CATEGORICAL[3]),
            alpha=0.45,
            linewidths=0,
        )
        outside_ids = {id(row) for row in outside}
        outside_here = [row for row in subset if id(row) in outside_ids]
        if outside_here:
            ax.scatter(
                [row["lon"] for row in outside_here],
                [row["lat"] for row in outside_here],
                s=60,
                facecolors="none",
                edgecolors=FLAG,
                linewidths=1.3,
            )
        ax.set_xlabel("longitude", color=MUTED, fontsize=8)
        ax.set_aspect("equal", adjustable="datalim")
    axes[0].set_ylabel("latitude", color=MUTED, fontsize=8)
    line = (
        f"{len(exposure):,} entity rows | {len(gm_points)} GM nodes | "
        f"{len(outside)} outside hull (red rings)"
    )
    return save(figure, out_dir, "01_exposure_map.png", line)


def panel_night_per_building(exposure, out_dir, flags):
    totals = defaultdict(lambda: {"night": 0.0, "number": 0.0})
    for row in exposure:
        bucket = totals[row.get("occupancy", "?")]
        bucket["night"] += row["night"]
        bucket["number"] += row["number"]

    order = [key for key in ("RES", "COM", "IND") if key in totals]
    order += sorted(key for key in totals if key not in order)
    per_building = [
        totals[key]["night"] / totals[key]["number"] if totals[key]["number"] else 0.0
        for key in order
    ]
    night_pop = [totals[key]["night"] for key in order]

    res_rate = per_building[order.index("RES")] if "RES" in order else math.inf
    backwards = [
        key
        for key, rate in zip(order, per_building)
        if key in ("COM", "IND") and rate >= res_rate
    ]
    if backwards:
        flags.append(
            "SERIOUS exposure: night occupants per building are >= the residential "
            f"rate for {', '.join(backwards)} - the 'night' field looks like total, "
            "not night-time, occupancy"
        )

    figure, axes = new_figure(
        1, 2, 11, 4.6, "Night-time occupancy by occupancy class (exposure.csv)"
    )
    colours = [
        FLAG if key in backwards else OCCUPANCY_COLOUR.get(key, CATEGORICAL[3]) for key in order
    ]
    style_axes(axes[0], "occupants per building at night")
    axes[0].bar(order, per_building, color=colours, width=0.6)
    for index, value in enumerate(per_building):
        axes[0].text(
            index, value, f" {value:.1f}", ha="center", va="bottom", fontsize=8, color=INK
        )
    axes[0].axhline(res_rate, color=MUTED, linewidth=1.0)
    axes[0].text(
        len(order) - 0.5,
        res_rate,
        " RES rate",
        ha="right",
        va="bottom",
        fontsize=7.5,
        color=MUTED,
    )
    style_axes(axes[1], "total night population")
    axes[1].bar(order, night_pop, color=colours, width=0.6)
    for index, value in enumerate(night_pop):
        axes[1].text(
            index,
            value,
            f" {value:,.0f}",
            ha="center",
            va="bottom",
            fontsize=8,
            color=INK,
        )
    if backwards:
        figure.text(
            0.5,
            0.9,
            "expected at night: RES per-building rate well above COM and IND",
            ha="center",
            fontsize=8,
            color=FLAG,
        )
    line = " | ".join(
        f"{key}: {rate:.1f}/bldg, {pop:,.0f} people"
        for key, rate, pop in zip(order, per_building, night_pop)
    )
    return save(figure, out_dir, "02_night_per_building.png", line)


def panel_structural_value(exposure, out_dir, flags):
    per_building = [
        row["structural"] / row["number"]
        for row in exposure
        if row["number"] > 0 and math.isfinite(row["structural"])
    ]
    per_building.sort()
    if not per_building:
        return None
    median = per_building[len(per_building) // 2]
    low, high = per_building[0], per_building[-1]
    if high > 50 * median or low < median / 50:
        flags.append(
            "CHECK exposure: structural value per building spans a wide range "
            f"({low:,.0f} .. {high:,.0f}, median {median:,.0f}) - look for unit or "
            "currency mix-ups"
        )

    figure, axes = new_figure(1, 2, 11, 4.6, "Structural value per building (exposure.csv)")
    style_axes(axes[0], "distribution (log scale)")
    positive = [value for value in per_building if value > 0]
    bins = _log_bins(positive, 40)
    axes[0].hist(positive, bins=bins, color=CATEGORICAL[0], alpha=0.85)
    axes[0].set_xscale("log")
    axes[0].axvline(median, color=INK, linewidth=1.2)
    axes[0].text(
        median,
        0,
        f" median {median:,.0f}",
        rotation=90,
        va="bottom",
        ha="left",
        fontsize=7.5,
        color=INK,
    )
    axes[0].set_xlabel("value per building", color=MUTED, fontsize=9)

    by_occ = defaultdict(list)
    for row in exposure:
        if row["number"] > 0:
            by_occ[row.get("occupancy", "?")].append(row["structural"] / row["number"])
    order = [key for key in ("RES", "COM", "IND") if key in by_occ]
    order += sorted(key for key in by_occ if key not in order)
    medians = [sorted(by_occ[key])[len(by_occ[key]) // 2] for key in order]
    style_axes(axes[1], "median by occupancy")
    axes[1].barh(
        order,
        medians,
        color=[OCCUPANCY_COLOUR.get(key, CATEGORICAL[3]) for key in order],
        height=0.55,
    )
    for index, value in enumerate(medians):
        axes[1].text(value, index, f" {value:,.0f}", va="center", fontsize=8, color=INK)
    axes[1].set_xlabel("value per building", color=MUTED, fontsize=9)
    line = f"median {median:,.0f} | min {low:,.0f} | max {high:,.0f} | n={len(per_building):,}"
    return save(figure, out_dir, "03_structural_value.png", line)


def _log_bins(values, count):
    positive = [value for value in values if value > 0]
    if not positive:
        return count
    low, high = math.log10(min(positive)), math.log10(max(positive))
    if high <= low:
        return count
    step = (high - low) / count
    return [10 ** (low + step * index) for index in range(count + 1)]


def panel_taxonomy_composition(exposure, out_dir, flags):
    rows_by_tax = Counter()
    number_by_tax = defaultdict(float)
    value_by_tax = defaultdict(float)
    for row in exposure:
        tax = row["taxonomy"]
        rows_by_tax[tax] += 1
        number_by_tax[tax] += row["number"]
        value_by_tax[tax] += row["structural"]

    order = [tax for tax, _ in sorted(number_by_tax.items(), key=lambda kv: kv[1])]
    total_rows = sum(rows_by_tax.values()) or 1
    total_number = sum(number_by_tax.values()) or 1
    total_value = sum(value_by_tax.values()) or 1

    for tax in order:
        number_share = number_by_tax[tax] / total_number
        value_share = value_by_tax[tax] / total_value
        if number_share > 0 and value_share > 0.05 and value_share / number_share > 3:
            flags.append(
                f"CHECK exposure: taxonomy '{tax}' holds "
                f"{value_share:.0%} of value but only {number_share:.0%} of buildings"
            )

    figure, axes = new_figure(
        1, 3, 13, max(3.2, 0.42 * len(order) + 1.4), "Taxonomy composition (exposure.csv)"
    )
    series = [
        ("share of rows", [rows_by_tax[t] / total_rows for t in order], CATEGORICAL[6]),
        (
            "share of buildings",
            [number_by_tax[t] / total_number for t in order],
            CATEGORICAL[0],
        ),
        (
            "share of structural value",
            [value_by_tax[t] / total_value for t in order],
            CATEGORICAL[1],
        ),
    ]
    for ax, (title, values, colour) in zip(axes, series):
        style_axes(ax, title)
        ax.barh(range(len(order)), values, color=colour, height=0.6)
        ax.set_xlim(0, max(values) * 1.15 if values else 1)
        for index, value in enumerate(values):
            ax.text(value, index, f" {value:.0%}", va="center", fontsize=7.5, color=INK)
    axes[0].set_yticks(range(len(order)))
    axes[0].set_yticklabels(order, fontsize=7.5, color=INK)
    for ax in axes[1:]:
        ax.set_yticks(range(len(order)))
        ax.set_yticklabels([])
    line = f"{len(order)} distinct taxonomy strings across {total_rows:,} rows"
    return save(figure, out_dir, "04_taxonomy_composition.png", line)


def panel_vulnerability_curves(vulnerability, taxonomy_map, ground_motions, out_dir, flags):
    used = sorted(set(taxonomy_map.values()))
    unknown = [name for name in used if name not in vulnerability]
    if unknown:
        flags.append(
            f"CRITICAL vulnerability: {len(unknown)} taxonomy-map target(s) have no "
            f"vulnerability function: {', '.join(unknown[:5])}"
        )
    unused = sorted(set(vulnerability) - set(used) - {"vulnerability_model"})

    gm_values = defaultdict(list)
    for path in ground_motions:
        _, nodes, imts = load_ground_motion(path)
        for imt in imts:
            gm_values[imt].extend(node[imt] for node in nodes if math.isfinite(node[imt]))

    figure, axes = new_figure(
        2, 2, 12, 8, "Vulnerability functions in use vs the ground-motion range they see"
    )
    axes = axes.ravel()
    for ax, imt in zip(axes, IMT_ORDER):
        style_axes(ax, imt)
        names = [
            name for name in used if name in vulnerability and vulnerability[name]["imt"] == imt
        ]
        band = gm_values.get(imt)
        if band:
            ax.axvspan(min(band), max(band), color=CATEGORICAL[3], alpha=0.18)
            ax.text(
                max(band),
                -0.01,
                f"GM {min(band):.2f}-{max(band):.2f} g ",
                fontsize=7.5,
                color=MUTED,
                va="bottom",
                ha="right",
            )
        for index, name in enumerate(names):
            entry = vulnerability[name]
            ax.plot(
                entry["imv"],
                entry["lr"],
                color=CATEGORICAL[index % len(CATEGORICAL)],
                linewidth=1.6,
                label=_short_function(name),
            )
        right = max(2.5, 1.7 * max(band)) if band else 2.5
        ax.set_xlim(0, right)
        ax.set_ylim(-0.03, 1.03)
        ax.set_xlabel("intensity (g)", color=MUTED, fontsize=8)
        ax.set_ylabel("mean loss ratio", color=MUTED, fontsize=8)
        if names:
            ax.legend(frameon=False, fontsize=7, labelcolor=INK, loc="lower right")
        else:
            ax.text(
                0.5,
                0.5,
                "no function uses this IMT",
                ha="center",
                transform=ax.transAxes,
                fontsize=8,
                color=MUTED,
            )
        _flag_saturated_band(ax, names, vulnerability, band, imt, flags)
    line = (
        f"{len(used)} functions mapped, {len(unused)} of "
        f"{len(vulnerability) - 1} never used"
    )
    return save(figure, out_dir, "05_vulnerability_curves.png", line)


def _flag_saturated_band(ax, names, vulnerability, band, imt, flags):
    if not names or not band:
        return
    low, high = min(band), max(band)
    fractions = []
    for name in names:
        entry = vulnerability[name]
        fractions.append(_interp(entry["imv"], entry["lr"], low))
        fractions.append(_interp(entry["imv"], entry["lr"], high))
    if fractions and min(fractions) > 0.85:
        flags.append(
            f"CHECK hazard/vulnerability: for {imt} every mapped curve is already "
            f">85% loss over the whole GM range ({low:.2f}-{high:.2f} g) - the "
            "scenario only samples the saturated tail, so magnitude barely matters"
        )


def _interp(xs, ys, value):
    if not xs:
        return math.nan
    if value <= xs[0]:
        return ys[0]
    if value >= xs[-1]:
        return ys[-1]
    for index in range(1, len(xs)):
        if xs[index] >= value:
            span = xs[index] - xs[index - 1]
            weight = 0 if span == 0 else (value - xs[index - 1]) / span
            return ys[index - 1] + weight * (ys[index] - ys[index - 1])
    return ys[-1]


def _short_function(function_id):
    parts = function_id.split("/")
    if len(parts) >= 2:
        return f"{parts[0]}/{parts[-1]}"
    return function_id


def panel_coverage_matrix(exposure, taxonomy_map, vulnerability, out_dir, flags):
    exposure_taxonomies = sorted({row["taxonomy"] for row in exposure})
    conversions = sorted(set(taxonomy_map.values()))
    function_ids = sorted(name for name in vulnerability if name != "vulnerability_model")

    unmapped = [tax for tax in exposure_taxonomies if tax not in taxonomy_map]
    dangling = [name for name in conversions if name not in vulnerability]
    unused = [name for name in function_ids if name not in conversions]
    if unmapped:
        flags.append(
            f"CRITICAL taxonomy-map: {len(unmapped)} exposure taxonomy string(s) are "
            f"not in the map: {', '.join(unmapped[:5])}"
        )

    height = max(4.0, 0.32 * max(len(exposure_taxonomies), len(function_ids)) + 1.5)
    figure, ax = new_figure(
        1, 1, 12, height, "Taxonomy coverage: exposure -> map -> vulnerability"
    )
    style_axes(ax)
    ax.axis("off")
    columns = {
        "exposure taxonomy": (0.02, exposure_taxonomies),
        "map conversion": (0.4, conversions),
        "vulnerability function": (0.78, function_ids),
    }
    positions = {}
    for title, (x, items) in columns.items():
        ax.text(x, 1.0, title, fontsize=9, fontweight="bold", color=INK, transform=ax.transAxes)
        for index, name in enumerate(items):
            y = 0.95 - (index + 1) * 0.9 / (max(len(items), 1) + 1)
            positions[(title, name)] = (x, y)
            bad = (
                (title == "exposure taxonomy" and name in unmapped)
                or (title == "map conversion" and name in dangling)
                or (title == "vulnerability function" and name in unused)
            )
            ax.text(
                x,
                y,
                name,
                fontsize=7,
                color=FLAG if bad else INK,
                transform=ax.transAxes,
                family="monospace",
            )
    for tax in exposure_taxonomies:
        conversion = taxonomy_map.get(tax)
        if conversion and ("exposure taxonomy", tax) in positions:
            _connect(
                ax,
                positions[("exposure taxonomy", tax)],
                positions.get(("map conversion", conversion)),
                FLAG if conversion in dangling else GRID,
            )
        if conversion in vulnerability:
            _connect(
                ax,
                positions.get(("map conversion", conversion)),
                positions.get(("vulnerability function", conversion)),
                GRID,
            )
    line = (
        f"{len(unmapped)} unmapped | {len(dangling)} dangling conversions | "
        f"{len(unused)} unused functions"
    )
    return save(figure, out_dir, "06_coverage_matrix.png", line)


def _connect(ax, start, end, colour):
    if not start or not end:
        return
    ax.plot(
        [start[0] + 0.16, end[0] - 0.01],
        [start[1], end[1]],
        color=colour,
        linewidth=0.7,
        transform=ax.transAxes,
    )


def panel_choose_function_probe(vulnerability_path, out_dir, flags):
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from prepare_country_scenario import (  # noqa: E402
            choose_function,
            load_functions,
            occupancy_group,
        )
    except Exception as error:  # pragma: no cover - defensive
        flags.append(f"INFO: choose_function probe skipped ({error})")
        return None

    functions = load_functions(vulnerability_path)
    scores = [[math.nan] * len(PROBE_OCCUPANCIES) for _ in PROBE_MATERIALS]
    labels = [[""] * len(PROBE_OCCUPANCIES) for _ in PROBE_MATERIALS]
    for r, material in enumerate(PROBE_MATERIALS):
        for c, occupancy in enumerate(PROBE_OCCUPANCIES):
            taxonomy = {"MAT": material, "OCC": occupancy, "LLR": None}
            try:
                chosen = choose_function(taxonomy, functions)
                chosen_material = chosen.split("/", 1)[0].split("+")[0]
                # Flag when the chosen function's material is not the asset's.
                mark = "" if chosen_material == material else "*"
                labels[r][c] = f"{chosen_material}{mark}"
                scores[r][c] = _probe_score(chosen, material, occupancy, occupancy_group)
            except ValueError:
                labels[r][c] = "x"
                scores[r][c] = 0.0

    figure, axes = new_figure(
        1,
        2,
        13,
        5.6,
        "choose_function behaviour probe (occupancy grouping + material fallback)",
    )
    strip = axes[0]
    style_axes(strip, "occupancy_group() result")
    groups = [occupancy_group(code) for code in PROBE_OCCUPANCIES]
    strip.bar(
        PROBE_OCCUPANCIES,
        [1] * len(PROBE_OCCUPANCIES),
        color=[OCCUPANCY_COLOUR.get(group, CATEGORICAL[3]) for group in groups],
        width=0.7,
    )
    for index, group in enumerate(groups):
        strip.text(index, 0.5, group, ha="center", va="center", fontsize=8, color="white")
    strip.set_yticks([])
    strip.tick_params(axis="x", rotation=45)
    collapsed = sorted(
        code
        for code, group in zip(PROBE_OCCUPANCIES, groups)
        if code not in ("RES", "COM", "IND") and group == "COM"
    )
    if collapsed:
        flags.append(
            "INFO vulnerability mapping: occupancy codes "
            f"{', '.join(collapsed)} are all folded into COM by occupancy_group()"
        )

    grid = axes[1]
    style_axes(grid, "chosen function's material (* = differs from asset, x = no match)")
    image = grid.imshow(scores, cmap="Blues", aspect="auto", vmin=0, vmax=28)
    grid.set_xticks(range(len(PROBE_OCCUPANCIES)))
    grid.set_xticklabels(PROBE_OCCUPANCIES, rotation=45, fontsize=8)
    grid.set_yticks(range(len(PROBE_MATERIALS)))
    grid.set_yticklabels(PROBE_MATERIALS, fontsize=8)
    grid.set_ylabel("asset material", color=MUTED, fontsize=8)
    for r in range(len(PROBE_MATERIALS)):
        for c in range(len(PROBE_OCCUPANCIES)):
            value = scores[r][c]
            if value == 0:
                colour = FLAG
            elif value >= 20:
                colour = "white"
            else:
                colour = INK
            grid.text(c, r, labels[r][c], ha="center", va="center", fontsize=7.5, color=colour)
    figure.colorbar(
        image, ax=grid, fraction=0.045, pad=0.02, label="match score (>=18 accepted)"
    )
    weak = sum(1 for row in scores for value in row if 0 < value <= 18)
    if weak:
        flags.append(
            f"CHECK vulnerability mapping: {weak} probed material/occupancy pair(s) "
            "match a vulnerability function only at or below the acceptance threshold"
        )
    line = (
        "cell = chosen function's material (* = fell back off the asset material, "
        "x = no compatible function); red text = borderline or no match"
    )
    return save(figure, out_dir, "07_choose_function_probe.png", line)


def _probe_score(function_id, material, occupancy, occupancy_group):
    from prepare_country_scenario import MATERIAL_FALLBACKS  # noqa: E402

    fallbacks = MATERIAL_FALLBACKS.get(material, MATERIAL_FALLBACKS[None])
    function_material = function_id.split("/", 1)[0].split("+")[0]
    material_score = (
        20 - fallbacks.index(function_material) if function_material in fallbacks else 0
    )
    use_score = 8 if function_id.endswith("/" + occupancy_group(occupancy)) else 0
    return material_score + use_score


def panel_ground_motion_decay(ground_motions, epicentre, out_dir, flags):
    series = []
    for path in ground_motions:
        label, nodes, imts = load_ground_motion(path)
        for node in nodes:
            node["distance"] = haversine_km(
                node["lon"], node["lat"], epicentre[0], epicentre[1]
            )
        series.append((label, sorted(nodes, key=lambda item: item["distance"]), imts))
    series.sort(key=lambda item: item[0])
    ramp = _ramp_for(len(series))

    figure, axes = new_figure(2, 2, 12, 8, "Ground-motion decay with distance, by magnitude")
    axes = axes.ravel()
    for ax, imt in zip(axes, IMT_ORDER):
        style_axes(ax, imt)
        present = False
        for (label, nodes, imts), colour in zip(series, ramp):
            if imt not in imts:
                continue
            present = True
            # Points only: the grid is 2-D, so intensity at a given epicentral
            # distance has real azimuthal spread that a connecting line would hide.
            ax.scatter(
                [node["distance"] for node in nodes],
                [node[imt] for node in nodes],
                color=colour,
                s=16,
                linewidths=0,
                label=label,
            )
        ax.set_xlabel("epicentral distance (km)", color=MUTED, fontsize=8)
        ax.set_ylabel("intensity (g)", color=MUTED, fontsize=8)
        ax.set_ylim(bottom=0)
        if present:
            ax.legend(frameon=False, fontsize=7.5, labelcolor=INK, markerscale=2)
        else:
            ax.text(
                0.5,
                0.5,
                "not in ground-motion files",
                ha="center",
                transform=ax.transAxes,
                fontsize=8,
                color=MUTED,
            )

    _flag_weak_scaling(series, flags)
    line = f"epicentre {epicentre[0]:.4f}, {epicentre[1]:.4f}"
    return save(figure, out_dir, "08_ground_motion_decay.png", line)


def _flag_weak_scaling(series, flags):
    pga = {}
    for label, nodes, imts in series:
        if "PGA" in imts:
            values = [node["PGA"] for node in nodes if math.isfinite(node["PGA"])]
            if values:
                pga[label] = max(values)
    if len(pga) >= 2:
        low = min(pga.values())
        high = max(pga.values())
        if low > 0 and high / low < 1.5:
            flags.append(
                "CHECK hazard: peak PGA changes by "
                f"{high / low:.2f}x across all supplied magnitudes - near-linear "
                "magnitude scaling and/or capping is flattening the set"
            )


def panel_spectral_ratio(ground_motions, epicentre, out_dir, flags):
    figure, ax = new_figure(
        1, 1, 9, 5, "Spectral ratios SA(T)/PGA vs distance (synthetic-hazard tell)"
    )
    style_axes(ax)
    ratios_flat = True
    any_series = False
    for path_index, path in enumerate(sorted(ground_motions)):
        label, nodes, imts = load_ground_motion(path)
        if "PGA" not in imts:
            continue
        for node in nodes:
            node["distance"] = haversine_km(
                node["lon"], node["lat"], epicentre[0], epicentre[1]
            )
        nodes.sort(key=lambda item: item["distance"])
        for imt_index, imt in enumerate(("SA(0.3)", "SA(0.6)", "SA(1.0)")):
            if imt not in imts:
                continue
            any_series = True
            ratio = [node[imt] / node["PGA"] for node in nodes if node["PGA"]]
            distance = [node["distance"] for node in nodes if node["PGA"]]
            ax.plot(
                distance,
                ratio,
                color=CATEGORICAL[imt_index],
                linewidth=1.4,
                marker="o",
                markersize=2,
                label=f"{imt}/PGA" if path_index == 0 else None,
            )
            if ratio and (max(ratio) - min(ratio)) > 0.02 * max(ratio):
                ratios_flat = False
    ax.set_xlabel("epicentral distance (km)", color=MUTED, fontsize=9)
    ax.set_ylabel("SA(T) / PGA", color=MUTED, fontsize=9)
    if any_series:
        ax.legend(frameon=False, fontsize=8, labelcolor=INK)
    if any_series and ratios_flat:
        flags.append(
            "INFO hazard: SA(T)/PGA is constant with distance and magnitude - the "
            "spectral shape is fixed by construction, not from a GMPE"
        )
    return save(
        figure,
        out_dir,
        "09_spectral_ratio.png",
        "flat lines => spectral shape is not distance/magnitude dependent",
    )


def panel_ground_motion_fields(exposure, ground_motions, out_dir, flags):
    loaded = [load_ground_motion(path) for path in ground_motions]
    loaded = [item for item in loaded if "PGA" in item[2]]
    loaded.sort(key=lambda item: item[0])
    if not loaded:
        return None
    all_pga = [
        node["PGA"] for _, nodes, _ in loaded for node in nodes if math.isfinite(node["PGA"])
    ]
    vmin, vmax = min(all_pga), max(all_pga)
    exp_lon = [row["lon"] for row in exposure]
    exp_lat = [row["lat"] for row in exposure]
    bbox = [
        (min(exp_lon), min(exp_lat)),
        (max(exp_lon), min(exp_lat)),
        (max(exp_lon), max(exp_lat)),
        (min(exp_lon), max(exp_lat)),
    ]

    figure, axes = new_figure(
        1, len(loaded), 4.6 * len(loaded), 4.8, "PGA field per magnitude (shared scale)"
    )
    if len(loaded) == 1:
        axes = [axes]
    scatter = None
    for ax, (label, nodes, _) in zip(axes, loaded):
        style_axes(ax, label)
        scatter = ax.scatter(
            [node["lon"] for node in nodes],
            [node["lat"] for node in nodes],
            c=[node["PGA"] for node in nodes],
            cmap="Blues",
            vmin=vmin,
            vmax=vmax,
            s=120,
            edgecolors=MUTED,
            linewidths=0.4,
        )
        ax.add_patch(MplPolygon(bbox, closed=True, fill=False, edgecolor=FLAG, linewidth=1.0))
        ax.set_aspect("equal", adjustable="datalim")
        ax.set_xlabel("longitude", color=MUTED, fontsize=8)
    axes[0].set_ylabel("latitude", color=MUTED, fontsize=8)
    figure.colorbar(scatter, ax=axes, fraction=0.02, pad=0.04, label="PGA (g)")
    spread = vmax / vmin if vmin else math.inf
    if spread < 2.5:
        flags.append(
            f"INFO hazard: PGA varies only {spread:.1f}x across the whole grid and "
            "all magnitudes - the field is nearly uniform over the exposure"
        )
    return save(
        figure,
        out_dir,
        "10_ground_motion_fields.png",
        f"PGA {vmin:.2f}-{vmax:.2f} g | red outline = exposure bounding box",
    )


def _ramp_for(count):
    if count <= 1:
        return [MAGNITUDE_RAMP[-1]]
    if count <= 3:
        return MAGNITUDE_RAMP[:count]
    cmap = matplotlib.colormaps["Blues"]
    return [cmap(0.35 + 0.6 * index / (count - 1)) for index in range(count)]


# -------------------- entry point -------------------- #


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--scenario-dir", help="release-bundle-style directory")
    parser.add_argument("--exposure")
    parser.add_argument(
        "--ground-motion",
        action="append",
        help="ground-motion CSV; repeat for several magnitudes",
    )
    parser.add_argument("--vulnerability")
    parser.add_argument("--taxonomy-map")
    parser.add_argument("--runs-csv", help="registry runs.csv, for the epicentre")
    parser.add_argument("--epicenter", nargs=2, type=float, metavar=("LON", "LAT"))
    parser.add_argument("--out", default="build/scenario-diagnostics")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit non-zero if any CRITICAL/SERIOUS flag is raised",
    )
    args = parser.parse_args()

    exposure_path, ground_motions, vulnerability_path, taxonomy_path, runs_csv = resolve_inputs(
        args
    )
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    exposure = load_exposure(exposure_path)
    taxonomy_map = load_taxonomy_map(taxonomy_path)
    vulnerability = load_vulnerability(vulnerability_path)
    epicentre, epicentre_basis = read_epicentre(runs_csv, args.epicenter, ground_motions)

    flags = []
    written = [
        panel_exposure_map(exposure, ground_motions, out_dir, flags),
        panel_night_per_building(exposure, out_dir, flags),
        panel_structural_value(exposure, out_dir, flags),
        panel_taxonomy_composition(exposure, out_dir, flags),
        panel_vulnerability_curves(vulnerability, taxonomy_map, ground_motions, out_dir, flags),
        panel_coverage_matrix(exposure, taxonomy_map, vulnerability, out_dir, flags),
        panel_choose_function_probe(vulnerability_path, out_dir, flags),
        panel_ground_motion_decay(ground_motions, epicentre, out_dir, flags),
        panel_spectral_ratio(ground_motions, epicentre, out_dir, flags),
        panel_ground_motion_fields(exposure, ground_motions, out_dir, flags),
    ]

    print(f"\nwrote {sum(1 for item in written if item)} figures to {out_dir}/")
    print(f"epicentre: {epicentre[0]:.4f}, {epicentre[1]:.4f} ({epicentre_basis})")
    print("\n-------------------- PRE-FLIGHT FLAGS --------------------")
    if not flags:
        print("  none")
    for flag in flags:
        print(f"  - {flag}")
    print()

    severe = [flag for flag in flags if flag.split()[0] in ("CRITICAL", "SERIOUS")]
    if args.strict and severe:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
