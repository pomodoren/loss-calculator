#!/usr/bin/env python3
"""Create Andorra workshop maps linking rupture, shaking, buildings, and loss."""

import argparse
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

NRML = "{http://openquake.org/xmlns/nrml/0.5}"
GML = "{http://www.opengis.net/gml}"


def _rupture(path):
    root = ET.parse(path).getroot()
    rupture = root.find(f"{NRML}simpleFaultRupture")
    hypocenter = rupture.find(f"{NRML}hypocenter")
    positions = rupture.find(f".//{GML}posList").text.split()
    trace = [
        (float(positions[index]), float(positions[index + 1]))
        for index in range(0, len(positions), 2)
    ]
    return {
        "magnitude": float(rupture.find(f"{NRML}magnitude").text),
        "rake": float(rupture.find(f"{NRML}rake").text),
        "dip": float(rupture.find(f".//{NRML}dip").text),
        "hypocenter": (float(hypocenter.attrib["lon"]), float(hypocenter.attrib["lat"])),
        "trace": trace,
    }


def _buildings(loss_path):
    rows = pd.read_csv(loss_path, comment="#")
    rows["id_1"] = rows["id_1"].astype(str)
    grouped = rows.groupby("id_1", as_index=False).agg(
        lon=("lon", "first"),
        lat=("lat", "first"),
        pga=("PGA", "first"),
        structural=("structural", "sum"),
        night=("night", "sum"),
        loss=("loss_value", "sum"),
        occupancy=("occupancy", lambda values: ",".join(sorted(set(values)))),
    )
    grouped["loss_ratio"] = grouped["loss"] / grouped["structural"].where(
        grouped["structural"] > 0
    )
    return grouped


def _hazard(path):
    return pd.read_csv(path)


def _base(axis, buildings, title):
    axis.scatter(buildings.lon, buildings.lat, s=1, c="#c6c4bd", alpha=0.35, rasterized=True)
    axis.set(title=title, xlabel="Longitude", ylabel="Latitude", aspect="equal")


def workshop_map(hazard, buildings, rupture, output):
    figure, axes = plt.subplots(2, 3, figsize=(15, 9), constrained_layout=True)

    _base(axes[0, 0], buildings, f"Source and PGA grid — Mw {rupture['magnitude']:g}")
    points = axes[0, 0].scatter(
        hazard.lon, hazard.lat, c=hazard.gmv_PGA, cmap="magma_r", s=45, edgecolor="none"
    )
    trace_lon, trace_lat = zip(*rupture["trace"])
    axes[0, 0].plot(trace_lon, trace_lat, color="#00a7b5", linewidth=3, label="surface trace")
    axes[0, 0].scatter(
        *rupture["hypocenter"], marker="*", s=130, color="#ffe25b", edgecolor="black",
        label="hypocentre"
    )
    middle_index = (len(rupture["trace"]) - 1) // 2
    left = rupture["trace"][middle_index]
    right = rupture["trace"][middle_index + 1]
    trace_middle = ((left[0] + right[0]) / 2, (left[1] + right[1]) / 2)
    dx = (right[0] - left[0]) * math.cos(math.radians(trace_middle[1]))
    dy = right[1] - left[1]
    norm = math.hypot(dx, dy)
    # OpenQuake simple faults dip to the right of the ordered trace. Catalogues
    # without a dip-direction field therefore require this explicit assumption.
    arrow = (0.07 * dy / norm, -0.07 * dx / norm)
    axes[0, 0].annotate(
        "modelled dip side\n(trace-order assumption)",
        xy=(trace_middle[0] + arrow[0], trace_middle[1] + arrow[1]),
        xytext=trace_middle,
        arrowprops={"arrowstyle": "->", "color": "#00a7b5", "lw": 2},
        ha="center",
    )
    axes[0, 0].legend(frameon=False, loc="lower right")
    figure.colorbar(points, ax=axes[0, 0], label="PGA (g)", shrink=0.8)

    _base(axes[0, 1], buildings, "Shaking interpolated at buildings")
    shaking = axes[0, 1].scatter(
        buildings.lon, buildings.lat, c=buildings.pga, cmap="magma_r", s=3, rasterized=True
    )
    figure.colorbar(shaking, ax=axes[0, 1], label="Building PGA (g)", shrink=0.8)

    panels = (
        (axes[0, 2], buildings.structural, "Structural value density", "Structural value"),
        (axes[1, 0], buildings.night, "Modelled night-population density", "People"),
        (axes[1, 1], buildings.loss, "Modelled structural-loss density", "Loss value"),
        (axes[1, 2], buildings.loss_ratio, "Mean building loss ratio", "Loss ratio"),
    )
    for axis, values, title, label in panels:
        _base(axis, buildings, title)
        reducer = sum if label != "Loss ratio" else lambda data: sum(data) / len(data)
        hexbins = axis.hexbin(
            buildings.lon,
            buildings.lat,
            C=values,
            reduce_C_function=reducer,
            gridsize=24,
            mincnt=1,
            cmap="viridis",
        )
        figure.colorbar(hexbins, ax=axis, label=label, shrink=0.8)

    figure.suptitle(
        "Andorra exposure workshop: source → shaking → concentrated impact",
        fontsize=15,
    )
    figure.savefig(output / "andorra-building-impact-map.svg")
    plt.close(figure)


def workshop_eda(buildings, output):
    figure, axes = plt.subplots(1, 3, figsize=(14, 4.5), constrained_layout=True)
    occupancy = (
        buildings.assign(occupancy=buildings.occupancy.str.split(",").str[0])
        .groupby("occupancy")[["structural", "night", "loss"]]
        .sum()
        .sort_values("loss", ascending=False)
    )
    occupancy.loss.plot.bar(ax=axes[0], color="#df5b35")
    axes[0].set(title="Loss by occupancy class", xlabel="Occupancy", ylabel="Loss value")
    axes[0].tick_params(axis="x", rotation=30)

    axes[1].scatter(
        buildings.structural,
        buildings.loss,
        c=buildings.pga,
        s=5,
        alpha=0.45,
        cmap="magma_r",
        rasterized=True,
    )
    axes[1].set(
        title="Building value, shaking, and loss",
        xlabel="Structural value",
        ylabel="Loss value",
        xscale="log",
        yscale="log",
    )

    ranked = buildings.sort_values("loss", ascending=False).loss.reset_index(drop=True)
    share_buildings = (ranked.index + 1) / len(ranked)
    share_loss = ranked.cumsum() / ranked.sum()
    axes[2].plot(share_buildings, share_loss, color="#2a78d6", linewidth=2)
    axes[2].plot([0, 1], [0, 1], linestyle="--", color="#888888")
    axes[2].set(
        title="Concentration of portfolio loss",
        xlabel="Share of buildings, highest loss first",
        ylabel="Cumulative share of loss",
        xlim=(0, 1),
        ylim=(0, 1),
    )
    axes[2].grid(alpha=0.25)
    figure.savefig(output / "andorra-building-impact-eda.svg")
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ground-motion", required=True)
    parser.add_argument("--loss", required=True)
    parser.add_argument("--rupture", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    buildings = _buildings(args.loss)
    workshop_map(_hazard(args.ground_motion), buildings, _rupture(args.rupture), output)
    workshop_eda(buildings, output)
    print(f"wrote 2 Andorra workshop figures for {len(buildings):,} buildings to {output}")


if __name__ == "__main__":
    main()
