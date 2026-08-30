#!/usr/bin/env python3
"""Prepare a compact entity/function earthquake-loss scenario from exposure-share SQLite.

Derivation, step by step:

1. Read every ``assets`` row and score it against the vulnerability model's
   function IDs (``choose_function``): material match via ``MATERIAL_FALLBACKS``,
   plus bonuses for occupancy and lateral-load-system agreement. The best
   function is recorded per asset in ``asset_vulnerability.csv``.
2. Join ``entity_assets`` -> ``entities`` -> ``assets`` for the requested ISO
   3166 code and aggregate, per (entity, chosen function), the building count and
   the count-weighted ``CST`` (structural value) and ``OPN`` (night occupants).
   Entity centroids come from ``X/Y(Centroid(geometry))`` in EPSG:4326.
3. Emit ``exposure.csv`` (one row per entity/function), ``taxonomy_mapping.csv``
   (GEM-style taxonomy -> function ID), and one ``ground_motion_mw<m>.csv`` per
   requested magnitude: a 9x9 grid over the exposure bounding box padded 0.04
   deg, with PGA/SA in g from the deterministic ``scenario_motion`` distance-decay
   function. ``exposure.csv`` and ``taxonomy_mapping.csv`` do not depend on
   magnitude and are written once.

All monetary values keep the exposure model's original, unspecified currency.
This is a reproducible teaching scenario, not a hazard forecast.
"""

import argparse
import csv
import json
import math
import sqlite3
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree

MATERIAL_FALLBACKS = {
    "CR": ("CR", "MUR", "MR"),
    "S": ("S", "CR", "MUR"),
    "W": ("W", "MUR", "MR"),
    "MR": ("MR", "MUR", "CR"),
    "MUR": ("MUR", "MR", "CR"),
    "M": ("MUR", "MR", "CR"),
    "E": ("MUR", "MR", "CR"),
    "ER": ("MUR", "MR", "CR"),
    None: ("MUR", "MR", "CR", "W"),
}


def load_functions(path):
    root = ElementTree.parse(path).getroot()
    return sorted(
        element.attrib["id"]
        for element in root.iter()
        if element.tag.endswith("vulnerabilityFunction")
    )


def occupancy_group(value):
    if value == "RES":
        return "RES"
    if (value or "").startswith(("IND", "AGR")):
        return "IND"
    return "COM"


def choose_function(taxonomy, functions):
    material = taxonomy.get("MAT")
    occupancy = occupancy_group(taxonomy.get("OCC"))
    llr = taxonomy.get("LLR")
    fallbacks = MATERIAL_FALLBACKS.get(material, MATERIAL_FALLBACKS[None])

    def score(function_id):
        function_material = function_id.split("/", 1)[0].split("+")[0]
        material_score = (
            20 - fallbacks.index(function_material) if function_material in fallbacks else 0
        )
        use_score = 8 if function_id.endswith("/" + occupancy) else 0
        system_score = 4 if llr and f"/{llr}/" in function_id else 0
        return material_score + use_score + system_score

    selected = max(functions, key=lambda function_id: (score(function_id), function_id))
    if score(selected) < 18:
        raise ValueError(f"No compatible vulnerability function for taxonomy {taxonomy}")
    return selected


def standard_taxonomy(function_id):
    parts = function_id.split("/")
    return "/".join([parts[0], *parts[2:]])


def haversine_km(lon, lat, event_lon, event_lat):
    radius = 6371.0
    phi1, phi2 = math.radians(lat), math.radians(event_lat)
    dphi = phi2 - phi1
    dlambda = math.radians(event_lon - lon)
    value = (
        math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(value))


def scenario_motion(lon, lat, epicenter, magnitude):
    """Deterministic teaching scenario; values are in g and are not a calibrated GMPE.

    An exponential distance decay from the epicentre with an assumed 8 km
    effective depth, capped per intensity type. Returns (PGA, SA(0.3), SA(0.6),
    SA(1.0)).
    """
    distance = math.sqrt(haversine_km(lon, lat, *epicenter) ** 2 + 8.0**2)
    pga = min(0.65, 0.78 * math.exp(-distance / 28.0) * (magnitude / 6.0))
    return pga, min(1.2, pga * 1.55), min(1.0, pga * 1.30), min(0.8, pga * 0.90)


def prepare(args):
    output = Path(args.output_directory)
    output.mkdir(parents=True, exist_ok=True)
    functions = load_functions(args.vulnerability)
    connection = sqlite3.connect(f"file:{Path(args.database).resolve()}?mode=ro", uri=True)
    connection.enable_load_extension(True)
    connection.load_extension("mod_spatialite")
    taxonomies = {
        row[0]: json.loads(row[1])
        for row in connection.execute("SELECT id, taxonomy FROM taxonomies")
    }
    function_by_asset = {}
    for asset_id, taxonomy_id in connection.execute("SELECT id, taxonomy_id FROM assets"):
        function_by_asset[asset_id] = choose_function(taxonomies[taxonomy_id], functions)

    rows = defaultdict(
        lambda: {"number": 0.0, "structural": 0.0, "night": 0.0, "assets": set()}
    )
    statement = """
        SELECT e.id, X(Centroid(e.geometry)), Y(Centroid(e.geometry)),
               a.id, a.attributes, ea.number
        FROM entity_assets ea
        JOIN entities e ON e.id = ea.entity_id
        JOIN assets a ON a.id = ea.asset_id
        WHERE e.iso_3166 = ?
    """
    for entity_id, lon, lat, asset_id, raw_attributes, number in connection.execute(
        statement, (args.iso3,)
    ):
        attributes = json.loads(raw_attributes)
        function_id = function_by_asset[asset_id]
        key = (entity_id, lon, lat, function_id)
        rows[key]["number"] += number
        rows[key]["structural"] += number * attributes.get("CST", 0.0)
        rows[key]["night"] += number * attributes.get("OPN", 0.0)
        rows[key]["assets"].add(asset_id)
    connection.close()

    with (output / "asset_vulnerability.csv").open("w", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["asset_id", "vulnerability_function"])
        writer.writerows(sorted(function_by_asset.items()))

    with (output / "exposure.csv").open("w", newline="") as target:
        fields = [
            "id",
            "lon",
            "lat",
            "taxonomy",
            "number",
            "structural",
            "night",
            "id_1",
            "asset_count",
            "occupancy",
        ]
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        for index, ((entity_id, lon, lat, function_id), values) in enumerate(rows.items(), 1):
            writer.writerow(
                {
                    "id": f"{args.iso3}_{entity_id}_{index}",
                    "lon": lon,
                    "lat": lat,
                    "taxonomy": standard_taxonomy(function_id),
                    "number": values["number"],
                    "structural": values["structural"],
                    "night": values["night"],
                    "id_1": entity_id,
                    "asset_count": len(values["assets"]),
                    "occupancy": function_id.rsplit("/", 1)[-1],
                }
            )

    used_functions = sorted({key[3] for key in rows})
    with (output / "taxonomy_mapping.csv").open("w", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["taxonomy", "conversion"])
        writer.writerows((standard_taxonomy(item), item) for item in used_functions)

    if args.skip_ground_motion:
        print(
            f"Prepared {args.iso3}: {len(rows):,} entity/function rows, "
            f"{len(function_by_asset)} assets; preserved externally generated ground motion"
        )
        return

    lons, lats = [key[1] for key in rows], [key[2] for key in rows]
    bounds = min(lons) - 0.04, min(lats) - 0.04, max(lons) + 0.04, max(lats) + 0.04
    epicenter = (
        (args.epicenter_lon, args.epicenter_lat)
        if args.epicenter_lon is not None
        else ((bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2)
    )
    grid = [
        (
            bounds[0] + (bounds[2] - bounds[0]) * x / 8,
            bounds[1] + (bounds[3] - bounds[1]) * y / 8,
        )
        for y in range(9)
        for x in range(9)
    ]
    # The grid geometry is magnitude-independent; only the shaking values change.
    for magnitude in args.magnitude:
        name = f"ground_motion_mw{magnitude:g}.csv"
        with (output / name).open("w", newline="") as target:
            writer = csv.writer(target)
            writer.writerow(
                ["lon", "lat", "gmv_PGA", "gmv_SA(0.3)", "gmv_SA(0.6)", "gmv_SA(1.0)"]
            )
            for lon, lat in grid:
                writer.writerow([lon, lat, *scenario_motion(lon, lat, epicenter, magnitude)])
    magnitudes = ", ".join(f"Mw {m:g}" for m in args.magnitude)
    print(
        f"Prepared {args.iso3}: {len(rows):,} entity/function rows, "
        f"{len(function_by_asset)} assets, ground motion for {magnitudes}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--vulnerability", required=True)
    parser.add_argument("--iso3", required=True)
    parser.add_argument("--output-directory", required=True)
    parser.add_argument(
        "--magnitude",
        type=float,
        nargs="+",
        default=[6.0, 7.0, 8.0],
        help="One or more moment magnitudes; writes a ground_motion_mw<m>.csv for each",
    )
    parser.add_argument("--epicenter-lon", type=float)
    parser.add_argument("--epicenter-lat", type=float)
    parser.add_argument(
        "--skip-ground-motion",
        action="store_true",
        help="write exposure/mappings but preserve externally generated hazard files",
    )
    args = parser.parse_args()
    if (args.epicenter_lon is None) != (args.epicenter_lat is None):
        parser.error("epicenter longitude and latitude must be supplied together")
    prepare(args)


if __name__ == "__main__":
    main()
