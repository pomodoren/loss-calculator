#!/usr/bin/env python3
"""Plot exploratory spatial, distance, spectral, distribution, and IMT checks."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
SCENARIO_EVENTS = {
    "andorra": "mw7",
    "durres": "mw6.4",
    "hiroshima": "mw6.5",
    "tokyo": "mw7.3",
    "istanbul": "mw7.2",
}
PERIOD_COLUMNS = (
    (0.0, "gmv_PGA"),
    (0.3, "gmv_SA(0.3)"),
    (0.6, "gmv_SA(0.6)"),
    (1.0, "gmv_SA(1.0)"),
)


def _load(path):
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def _distance_km(lon, lat, center):
    """Adequate local-grid horizontal distance for diagnostics, not rupture distance."""
    center_lon, center_lat = center
    dx = (lon - center_lon) * 111.32 * math.cos(math.radians(center_lat))
    dy = (lat - center_lat) * 111.32
    return math.hypot(dx, dy)


def _data(input_root):
    scenarios = json.loads((ROOT / "scenarios.json").read_text(encoding="utf-8"))
    result = {}
    for slug, event in SCENARIO_EVENTS.items():
        path = Path(input_root) / slug / f"ground_motion_{event}.csv"
        if not path.is_file():
            print(f"skipping {slug}: missing {path}")
            continue
        result[slug] = (scenarios[slug], _load(path))
    if not result:
        raise FileNotFoundError(f"no configured scenario outputs found below {input_root}")
    return result


def _panel_axes(count):
    columns = 3
    rows = math.ceil(count / columns)
    figure, axes = plt.subplots(
        rows, columns, figsize=(14, 4 * rows), constrained_layout=True, squeeze=False
    )
    panels = list(axes.flat)
    for axis in panels[count:]:
        axis.set_visible(False)
    return figure, panels[:count]


def spatial_maps(data, output):
    figure, axes = _panel_axes(len(data))
    values = [float(row["gmv_PGA"]) for _, rows in data.values() for row in rows]
    for axis, (_, (scenario, rows)) in zip(axes, data.items()):
        points = axis.scatter(
            [float(row["lon"]) for row in rows],
            [float(row["lat"]) for row in rows],
            c=[float(row["gmv_PGA"]) for row in rows],
            vmin=min(values),
            vmax=max(values),
            cmap="magma_r",
            s=45,
        )
        axis.scatter(*scenario["center"], marker="*", s=110, c="#00b7c7", edgecolor="black")
        axis.set(title=scenario["name"], xlabel="Longitude", ylabel="Latitude")
    figure.colorbar(points, ax=axes, label="PGA (g)", shrink=0.85)
    figure.savefig(output / "pga-spatial-maps.svg")
    plt.close(figure)


def attenuation_plots(data, output):
    figure, axes = _panel_axes(len(data))
    for axis, (_, (scenario, rows)) in zip(axes, data.items()):
        pairs = sorted(
            (
                _distance_km(float(row["lon"]), float(row["lat"]), scenario["center"]),
                float(row["gmv_PGA"]),
            )
            for row in rows
        )
        axis.scatter(*zip(*pairs), s=20, alpha=0.75, color="#df5b35")
        axis.set(
            title=scenario["name"],
            xlabel="Horizontal distance to nominal centre (km)",
            ylabel="PGA (g)",
            yscale="log",
        )
        axis.grid(alpha=0.25)
    figure.savefig(output / "pga-distance-check.svg")
    plt.close(figure)


def spectra_plots(data, output):
    figure, axes = _panel_axes(len(data))
    for axis, (_, (scenario, rows)) in zip(axes, data.items()):
        ordered = sorted(
            rows,
            key=lambda row: _distance_km(
                float(row["lon"]), float(row["lat"]), scenario["center"]
            ),
        )
        selections = (
            ("nearest", ordered[0]),
            ("middle", ordered[len(ordered) // 2]),
            ("farthest", ordered[-1]),
        )
        for label, row in selections:
            axis.plot(
                [period for period, _ in PERIOD_COLUMNS],
                [float(row[column]) for _, column in PERIOD_COLUMNS],
                marker="o",
                label=label,
            )
        axis.set(
            title=scenario["name"],
            xlabel="Oscillator period (s; PGA shown at 0)",
            ylabel="Spectral acceleration (g)",
        )
        axis.grid(alpha=0.25)
        axis.legend(frameon=False)
    figure.savefig(output / "response-spectra-check.svg")
    plt.close(figure)


def distribution_plots(data, output):
    figure, axes = plt.subplots(2, 2, figsize=(10, 8), constrained_layout=True)
    labels = [scenario["name"] for scenario, _ in data.values()]
    for axis, (period, column) in zip(axes.flat, PERIOD_COLUMNS):
        samples = [
            [float(row[column]) for row in rows]
            for _, rows in data.values()
        ]
        axis.boxplot(samples, labels=labels, showmeans=True)
        title = "PGA" if period == 0 else f"SA({period:g} s)"
        axis.set(title=title, ylabel="Acceleration (g)")
        axis.tick_params(axis="x", rotation=20)
        axis.grid(axis="y", alpha=0.25)
    figure.savefig(output / "imt-distributions.svg")
    plt.close(figure)


def exceedance_plots(data, output):
    figure, axis = plt.subplots(figsize=(8, 5), constrained_layout=True)
    for _, (scenario, rows) in data.items():
        values = sorted(float(row["gmv_PGA"]) for row in rows)
        exceedance = [(len(values) - rank) / len(values) for rank in range(len(values))]
        axis.step(values, exceedance, where="post", label=scenario["name"])
    axis.set(
        title="Empirical spatial PGA exceedance",
        xlabel="PGA threshold (g)",
        ylabel="Fraction of grid sites exceeding threshold",
        yscale="log",
    )
    axis.grid(alpha=0.25)
    axis.legend(frameon=False)
    figure.savefig(output / "pga-spatial-exceedance.svg")
    plt.close(figure)


def correlation_plots(data, output):
    figure, axes = _panel_axes(len(data))
    names = ["PGA", "SA0.3", "SA0.6", "SA1.0"]
    for axis, (_, (scenario, rows)) in zip(axes, data.items()):
        columns = [[float(row[column]) for row in rows] for _, column in PERIOD_COLUMNS]
        correlations = [[_correlation(left, right) for right in columns] for left in columns]
        image = axis.imshow(correlations, vmin=-1, vmax=1, cmap="coolwarm")
        axis.set(title=scenario["name"], xticks=range(4), yticks=range(4))
        axis.set_xticklabels(names, rotation=35, ha="right")
        axis.set_yticklabels(names)
        for row_index, row in enumerate(correlations):
            for column_index, value in enumerate(row):
                axis.text(column_index, row_index, f"{value:.2f}", ha="center", va="center")
    figure.colorbar(image, ax=axes, label="Pearson correlation", shrink=0.85)
    figure.savefig(output / "imt-correlations.svg")
    plt.close(figure)


def _correlation(left, right):
    left_mean = sum(left) / len(left)
    right_mean = sum(right) / len(right)
    numerator = sum((x - left_mean) * (y - right_mean) for x, y in zip(left, right))
    left_scale = math.sqrt(sum((x - left_mean) ** 2 for x in left))
    right_scale = math.sqrt(sum((y - right_mean) ** 2 for y in right))
    denominator = left_scale * right_scale
    return numerator / denominator if denominator else float("nan")


def _quantile(values, fraction):
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


def write_summary(data, output):
    fields = (
        "scenario",
        "event",
        "imt",
        "count",
        "unique",
        "minimum",
        "p05",
        "p25",
        "median",
        "mean",
        "p75",
        "p95",
        "maximum",
        "std_dev",
    )
    with (output / "eda-summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for slug, (scenario, rows) in data.items():
            for _, column in PERIOD_COLUMNS:
                values = [float(row[column]) for row in rows]
                writer.writerow(
                    {
                        "scenario": scenario["name"],
                        "event": SCENARIO_EVENTS[slug],
                        "imt": column[4:],
                        "count": len(values),
                        "unique": len(set(values)),
                        "minimum": f"{min(values):.8g}",
                        "p05": f"{_quantile(values, 0.05):.8g}",
                        "p25": f"{_quantile(values, 0.25):.8g}",
                        "median": f"{statistics.median(values):.8g}",
                        "mean": f"{statistics.mean(values):.8g}",
                        "p75": f"{_quantile(values, 0.75):.8g}",
                        "p95": f"{_quantile(values, 0.95):.8g}",
                        "maximum": f"{max(values):.8g}",
                        "std_dev": f"{statistics.stdev(values):.8g}",
                    }
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default=ROOT / "outputs")
    parser.add_argument("--output", default=ROOT.parent / "docs/earthquake-gen/images")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    data = _data(args.input)
    spatial_maps(data, output)
    attenuation_plots(data, output)
    spectra_plots(data, output)
    distribution_plots(data, output)
    exceedance_plots(data, output)
    correlation_plots(data, output)
    write_summary(data, output)
    print(f"wrote 6 validation figures and EDA summary to {output}")


if __name__ == "__main__":
    main()
