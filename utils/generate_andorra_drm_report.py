#!/usr/bin/env python3
"""Generate a policy-oriented DRM report for the Andorra Mw 8 scenario."""

import argparse
import json
import math
import sqlite3
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd

CATEGORY = {
    "EDU": "Education",
    "GOV": "Government / emergency service",
    "MED": "Medical",
    "LIF": "Lifeline",
    "IND": "Industrial",
}


def category(occupancy):
    return next((label for prefix, label in CATEGORY.items() if occupancy.startswith(prefix)), None)


def load_entities(database):
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    rows = []
    for entity_id, building_id, attributes, taxonomy in connection.execute(
        "SELECT id, building_id, attributes, taxonomy FROM entities"
    ):
        attributes = json.loads(attributes or "{}")
        taxonomy = json.loads(taxonomy or "{}")
        if not isinstance(taxonomy, dict):
            continue
        occupancy = taxonomy.get("OCC", "")
        policy_category = category(occupancy)
        if policy_category:
            rows.append(
                {
                    "id_1": entity_id,
                    "osm_building_id": building_id,
                    "detailed_occupancy": occupancy,
                    "policy_category": policy_category,
                    "occupancy_source": attributes.get("OCC_source", "unspecified"),
                }
            )
    connection.close()
    return pd.DataFrame(rows)


def osm_labels(path):
    if not path:
        return {}
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    labels = {}
    for element in payload.get("elements", []):
        if element.get("type") != "way":
            continue
        tags = element.get("tags", {})
        labels[str(element["id"])] = {
            "name": tags.get("name") or tags.get("operator") or "",
            "amenity": tags.get("amenity") or tags.get("government") or "",
        }
    return labels


def haversine(a, b):
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    value = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 12_742 * math.asin(math.sqrt(value))


def spatially_distinct(frame, count=10, separation_km=1.5):
    selected = []
    for row in frame.sort_values("loss", ascending=False).itertuples():
        point = (row.lon, row.lat)
        if all(haversine(point, (other.lon, other.lat)) >= separation_km for other in selected):
            selected.append(row)
        if len(selected) == count:
            break
    return pd.DataFrame([row._asdict() for row in selected])


def osrm_table(origins, destinations, base):
    points = list(origins.itertuples()) + list(destinations.itertuples())
    coordinates = ";".join(f"{row.lon:.6f},{row.lat:.6f}" for row in points)
    query = urlencode(
        {
            "sources": ";".join(map(str, range(len(origins)))),
            "destinations": ";".join(map(str, range(len(origins), len(points)))),
            "annotations": "duration,distance",
        }
    )
    with urlopen(
        f"{base.rstrip('/')}/table/v1/driving/{coordinates}?{query}", timeout=90
    ) as response:
        result = json.load(response)
    if result.get("code") != "Ok":
        raise RuntimeError(f"OSRM returned {result.get('code')}: {result.get('message', '')}")
    return result


def money(value):
    return f"{value:,.0f}"


def markdown_table(rows, columns):
    lines = [
        "| " + " | ".join(label for _, label in columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(row[key]) for key, _ in columns) + " |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--loss", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--assets-csv")
    parser.add_argument(
        "--osm-pois", help="Optional Overpass JSON used only for names and responder identification"
    )
    parser.add_argument(
        "--osrm-base", help="Optional OSRM server, e.g. https://router.project-osrm.org"
    )
    args = parser.parse_args()

    loss = pd.read_csv(args.loss, comment="#")
    locations = loss.groupby(["id_1", "lon", "lat"], as_index=False).agg(
        loss=("loss_value", "sum"), value=("structural", "sum"), people=("night", "sum")
    )
    entities = load_entities(args.database).merge(locations, on="id_1", how="left")
    labels = osm_labels(args.osm_pois)
    entities["name"] = entities.osm_building_id.map(
        lambda value: labels.get(str(value), {}).get("name", "")
    )
    entities["amenity"] = entities.osm_building_id.map(
        lambda value: labels.get(str(value), {}).get("amenity", "")
    )
    entities["loss_ratio"] = entities.loss / entities.value
    entities["priority_score"] = entities.loss * (
        1 + entities.policy_category.isin(["Medical", "Lifeline"])
    )

    if args.assets_csv:
        output = Path(args.assets_csv)
        output.parent.mkdir(parents=True, exist_ok=True)
        entities.sort_values("priority_score", ascending=False).to_csv(output, index=False)

    portfolio_loss = loss.loss_value.sum()
    portfolio_value = loss.structural.sum()
    summary = entities.groupby("policy_category").agg(
        entities=("id_1", "count"), loss=("loss", "sum"), value=("value", "sum")
    )
    summary["ratio"] = summary.loss / summary.value

    priority = (
        entities[entities.policy_category != "Industrial"]
        .sort_values("priority_score", ascending=False)
        .groupby("policy_category", group_keys=False)
        .head(5)
        .sort_values("priority_score", ascending=False)
    )
    industrial = (
        entities[entities.policy_category == "Industrial"]
        .sort_values("loss", ascending=False)
        .head(10)
    )
    hotspots = spatially_distinct(locations, 10)

    access_rows = []
    osrm_note = "OSRM was not run."
    if args.osrm_base:
        responders = entities[entities.amenity.isin(["fire_station", "hospital"])].drop_duplicates(
            "osm_building_id"
        )
        if responders.empty:
            responders = (
                entities[entities.policy_category == "Medical"]
                .sort_values("loss", ascending=False)
                .head(6)
            )
        routed_assets = priority.groupby("policy_category", group_keys=False).head(2)
        destinations = pd.concat(
            [routed_assets, hotspots.head(7)], ignore_index=True
        ).drop_duplicates(["lon", "lat"])
        table = osrm_table(responders, destinations, args.osrm_base)
        for j, destination in enumerate(destinations.itertuples()):
            choices = [
                (table["durations"][i][j], table["distances"][i][j], responders.iloc[i])
                for i in range(len(responders))
                if table["durations"][i][j] is not None
            ]
            if not choices:
                continue
            duration, distance, origin = min(choices, key=lambda item: item[0])
            destination_name = getattr(destination, "name", "")
            destination_type = getattr(destination, "policy_category", "")
            access_rows.append(
                {
                    "target": (
                        destination_name
                        if pd.notna(destination_name) and destination_name
                        else f"entity {int(destination.id_1)}"
                    ),
                    "type": (
                        destination_type
                        if pd.notna(destination_type) and destination_type
                        else "loss hotspot"
                    ),
                    "origin": origin["name"] or f"entity {int(origin.id_1)}",
                    "minutes": f"{duration / 60:.1f}",
                    "km": f"{distance / 1000:.1f}",
                }
            )
        osrm_note = f"OSRM baseline routing evaluated {len(responders)} responder locations and {len(destinations)} priority destinations."

    category_rows = []
    for name, row in summary.sort_values("loss", ascending=False).iterrows():
        category_rows.append(
            {
                "category": name,
                "entities": int(row.entities),
                "loss": money(row.loss),
                "value": money(row.value),
                "ratio": f"{row.ratio:.1%}",
            }
        )
    asset_rows = []
    for row in priority.itertuples():
        asset_rows.append(
            {
                "entity": int(row.id_1),
                "osm": f"[{row.osm_building_id}](https://www.openstreetmap.org/way/{row.osm_building_id})",
                "type": f"{row.policy_category} ({row.detailed_occupancy})",
                "loss": money(row.loss),
                "ratio": f"{row.loss_ratio:.1%}",
                "location": f"{row.lat:.5f}, {row.lon:.5f}",
            }
        )
    industrial_rows = []
    for row in industrial.itertuples():
        industrial_rows.append(
            {
                "entity": int(row.id_1),
                "osm": row.osm_building_id,
                "loss": money(row.loss),
                "value": money(row.value),
                "ratio": f"{row.loss_ratio:.1%}",
                "location": f"{row.lat:.5f}, {row.lon:.5f}",
            }
        )
    hotspot_rows = []
    for rank, row in enumerate(hotspots.itertuples(), 1):
        hotspot_rows.append(
            {
                "rank": rank,
                "entity": int(row.id_1),
                "loss": money(row.loss),
                "value": money(row.value),
                "people": f"{row.people:,.1f}",
                "location": f"{row.lat:.5f}, {row.lon:.5f}",
            }
        )

    report = f"""# Andorra Mw 8 DRM policy report

Generated from the repository's illustrative Andorra Mw 8 structural-loss scenario. Monetary units and valuation basis are unspecified. This is a screening report, not an operational damage forecast.

## Executive decision brief

- Portfolio structural loss: **{money(portfolio_loss)}** of **{money(portfolio_value)}** exposed value (**{portfolio_loss / portfolio_value:.3%}**).
- Immediate field verification should start with the critical-asset table below, then the spatially separated high-loss locations. Rank is based on modelled structural loss; medical and lifeline assets receive a simple continuity-of-service multiplier in the downloadable screening CSV.
- Commercial exposure has the largest occupancy-level loss ratio; residential exposure carries most absolute loss. The detailed OSM-derived classes below isolate schools, government, medical, lifeline and industrial entities that the calculator's simplified `RES/COM/IND` output otherwise hides.
- {osrm_note} Travel times are undamaged-network baselines only. They do **not** model debris, bridge failure, slope failure, congestion, road capacity, or emergency vehicle restrictions.

## Priority asset classes

{markdown_table(category_rows, [('category', 'Class'), ('entities', 'Entities'), ('loss', 'Structural loss'), ('value', 'Exposed value'), ('ratio', 'Loss ratio')])}

## Spatially distributed high-loss areas

These are high-loss entity locations separated by at least 1.5 km, so the list does not collapse into a single dense urban cluster.

{markdown_table(hotspot_rows, [('rank', 'Rank'), ('entity', 'Entity'), ('loss', 'Loss'), ('value', 'Value'), ('people', 'Night occupants'), ('location', 'Lat, lon')])}

## Schools, government, medical and lifeline priorities

{markdown_table(asset_rows, [('entity', 'Entity'), ('osm', 'OSM building'), ('type', 'Type'), ('loss', 'Loss'), ('ratio', 'Loss ratio'), ('location', 'Lat, lon')])}

## Industrial priorities

{markdown_table(industrial_rows, [('entity', 'Entity'), ('osm', 'OSM building'), ('loss', 'Loss'), ('value', 'Value'), ('ratio', 'Loss ratio'), ('location', 'Lat, lon')])}

## Accessibility screening

{markdown_table(access_rows, [('target', 'Target'), ('type', 'Type'), ('origin', 'Nearest routed responder'), ('minutes', 'Baseline min'), ('km', 'Road km')]) if access_rows else 'No OSRM results were generated.'}

### Street maintenance and response policy

1. Inspect access roads serving the highest-ranked medical, lifeline, school and government entities before reopening them to general traffic.
2. Protect redundancy: verify at least two usable approaches to each medical and lifeline site where the road topology permits it.
3. Treat the OSRM times as a pre-event benchmark. Re-run routing with closures after rapid road/bridge inspections; only then designate response corridors.
4. Do not infer a street's earthquake damage from nearby building loss. Add road, retaining-wall, bridge, tunnel, landslide and debris inventories plus fragility models before assigning maintenance priority by expected physical damage.

## Lifeline overload policy

The scenario estimates structural loss, not service capacity. "Overwhelmed" cannot be calculated from this dataset alone. Use the identified `LIF*` and `MED*` entities as a field-verification shortlist, then add demand, designed capacity, backup power/water, interdependencies and restoration time. Prioritize any asset with both high structural loss and no substitute service area.

## Method and limitations

- Entity loss is the sum of all entity/function rows in `structural_loss_mw8.csv`.
- Detailed use comes from `entities.taxonomy.OCC`; the report records whether occupancy was OSM-derived. OSM way IDs are retained as `building_id`.
- The Mw 8 rupture is explicitly a stress test and has not been validated as a locally credible rupture.
- Loss ratios are expected structural-loss fractions, not collapse probabilities.
- Currency, valuation vintage, road fragility, casualties, downtime, network capacity and cascading failures are outside the current model.
"""
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
