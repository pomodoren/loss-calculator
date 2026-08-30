#!/usr/bin/env python3
"""Generate OpenQuake job, site, and simple-fault rupture files from JSON."""

import argparse
import csv
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rupture_length_km(magnitude, scaling="generic"):
    """Wells & Coppersmith (1994) surface-rupture length."""
    if scaling == "reverse":
        return 10 ** (-2.42 + 0.58 * magnitude)
    if scaling == "generic":
        return 10 ** (-3.22 + 0.69 * magnitude)
    raise ValueError(f"unsupported rupture scaling: {scaling}")


def _linspace(start, stop, count):
    if count == 1:
        return [start]
    return [start + index * (stop - start) / (count - 1) for index in range(count)]


def write_sites(config, target):
    west, south, east, north = config["bounds"]
    nx, ny = config["grid"]
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["site_id", "lon", "lat"])
        site_id = 0
        for lon in _linspace(west, east, nx):
            for lat in _linspace(south, north, ny):
                writer.writerow([site_id, lon, lat])
                site_id += 1
    return nx * ny


def _distance_km(left, right):
    latitude = (left[1] + right[1]) / 2
    dx = (right[0] - left[0]) * 111.32 * math.cos(math.radians(latitude))
    dy = (right[1] - left[1]) * 111.32
    return math.hypot(dx, dy)


def _cumulative_distances(trace):
    distances = [0.0]
    for left, right in zip(trace, trace[1:]):
        distances.append(distances[-1] + _distance_km(left, right))
    return distances


def _point_at(trace, distances, position):
    for index in range(len(trace) - 1):
        if position <= distances[index + 1]:
            width = distances[index + 1] - distances[index]
            fraction = (position - distances[index]) / width if width else 0
            return tuple(
                trace[index][axis]
                + fraction * (trace[index + 1][axis] - trace[index][axis])
                for axis in (0, 1)
            )
    return tuple(trace[-1])


def _clip_trace(trace, center, length_km):
    distances = _cumulative_distances(trace)
    total = distances[-1]
    if length_km > total:
        raise ValueError(
            f"requested {length_km:.1f} km rupture exceeds {total:.1f} km fault trace"
        )
    center_index = min(range(len(trace)), key=lambda index: _distance_km(trace[index], center))
    start = max(0.0, min(distances[center_index] - length_km / 2, total - length_km))
    stop = start + length_km
    clipped = [_point_at(trace, distances, start)]
    clipped.extend(
        point for point, distance in zip(trace, distances) if start < distance < stop
    )
    clipped.append(_point_at(trace, distances, stop))
    return clipped


def _central_value(value, label):
    match = re.search(r"[-+]?\d+(?:\.\d+)?", str(value))
    if not match:
        raise ValueError(f"fault property {label} has no numeric central value: {value}")
    return float(match.group())


def _fault_feature(reference):
    source = ROOT / reference["file"]
    collection = json.loads(source.read_text(encoding="utf-8"))
    matches = [
        feature
        for feature in collection["features"]
        if str(feature["properties"].get(reference["id_property"])) == str(reference["id"])
    ]
    if len(matches) != 1:
        raise ValueError(
            f"expected one fault {reference['id']} in {source}, found {len(matches)}"
        )
    feature = matches[0]
    if feature["geometry"]["type"] != "LineString":
        raise ValueError("fault-backed simple ruptures require a GeoJSON LineString")
    return source, feature


def resolve_event(config, event):
    resolved = dict(event)
    if not event.get("use_fault"):
        return resolved
    reference = config.get("fault")
    if not reference:
        raise ValueError(f"event {event['id']} requests a fault but scenario defines none")
    source, feature = _fault_feature(reference)
    properties = feature["properties"]
    scaling = event.get("rupture_scaling", config.get("rupture_scaling", "generic"))
    length = rupture_length_km(event["magnitude"], scaling)
    trace = _clip_trace(feature["geometry"]["coordinates"], config["center"], length)
    resolved.update(
        {
            "dip": _central_value(properties["average_dip"], "average_dip"),
            "rake": _central_value(properties["average_rake"], "average_rake"),
            "upper_depth": _central_value(properties["upper_seis_depth"], "upper_seis_depth"),
            "lower_depth": _central_value(properties["lower_seis_depth"], "lower_seis_depth"),
            "trace": trace,
            "fault_id": reference["id"],
            "fault_id_property": reference["id_property"],
            "fault_file": str(source.relative_to(ROOT.parent)),
            "fault_catalog": properties.get("catalog_name"),
            "fault_slip_type": properties.get("slip_type"),
            "fault_dip_direction": properties.get("dip_dir"),
            "rupture_length_km": length,
        }
    )
    return resolved


def rupture_xml(config, event):
    event = resolve_event(config, event)
    lon, lat = config["center"]
    dip = event["dip"]
    upper_depth = event.get("upper_depth", 2)
    lower_depth = event.get("lower_depth", 25)
    if "trace" in event:
        trace = event["trace"]
        distances = _cumulative_distances(trace)
        trace_middle = _point_at(trace, distances, distances[-1] / 2)
        dx = (trace[-1][0] - trace[0][0]) * math.cos(math.radians(trace_middle[1]))
        dy = trace[-1][1] - trace[0][1]
        norm = math.hypot(dx, dy)
        right_east, right_north = dy / norm, -dx / norm
        horizontal = (13.5 - upper_depth) / math.tan(math.radians(dip))
        lon = trace_middle[0] + right_east * horizontal / (
            111.32 * math.cos(math.radians(trace_middle[1]))
        )
        lat = trace_middle[1] + right_north * horizontal / 111.32
    else:
        half_lon = rupture_length_km(
            event["magnitude"], config.get("rupture_scaling", "generic")
        ) / (2 * 111.32 * math.cos(math.radians(lat)))
        trace_lat = lat - 0.1229 if dip < 90 else lat
        trace = [(lon + half_lon, trace_lat), (lon - half_lon, trace_lat)]
    positions = "\n        ".join(f"{point[0]:.6f} {point[1]:.6f}" for point in trace)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<nrml xmlns:gml="http://www.opengis.net/gml"
      xmlns="http://openquake.org/xmlns/nrml/0.5">
  <simpleFaultRupture>
    <magnitude>{event['magnitude']:g}</magnitude>
    <rake>{event['rake']:g}</rake>
    <hypocenter lat="{lat}" lon="{lon}" depth="13.5"/>
    <simpleFaultGeometry>
      <gml:LineString><gml:posList>
        {positions}
      </gml:posList></gml:LineString>
      <dip>{dip:g}</dip>
      <upperSeismoDepth>{upper_depth:g}</upperSeismoDepth>
      <lowerSeismoDepth>{lower_depth:g}</lowerSeismoDepth>
    </simpleFaultGeometry>
  </simpleFaultRupture>
</nrml>
"""


def job_ini(config, event):
    event_id = event["id"]
    return f"""[general]
description = {config['name']} {event_id} illustrative OpenQuake median scenario
calculation_mode = scenario

[rupture]
rupture_model_file = rupture_{event_id}.xml
rupture_mesh_spacing = 1.0

[sites]
sites_csv = sites.csv

[site_params]
reference_vs30_type = inferred
reference_vs30_value = {config['vs30']}.0
reference_depth_to_2pt5km_per_sec = 5.0
reference_depth_to_1pt0km_per_sec = 100.0
reference_depth_to_1pt4km_per_sec = {config.get('z1pt4', 250)}.0

[hazard_calculation]
random_seed = 42
truncation_level = 0
maximum_distance = 300
gsim = {config['gsim']}
intensity_measure_types = PGA, SA(0.3), SA(0.6), SA(1.0)
number_of_ground_motion_fields = 1
ground_motion_correlation_model =
ground_motion_correlation_params =

[output]
export_dir = exports/{event_id}
"""


def load_scenarios(path=ROOT / "scenarios.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def prepare(slug, config, root=ROOT / "scenarios"):
    output = Path(root) / slug
    output.mkdir(parents=True, exist_ok=True)
    count = write_sites(config, output / "sites.csv")
    for event in config["events"]:
        event_id = event["id"]
        (output / f"rupture_{event_id}.xml").write_text(
            rupture_xml(config, event), encoding="utf-8"
        )
        (output / f"job_{event_id}.ini").write_text(job_ini(config, event), encoding="utf-8")
    print(f"prepared {slug}: {len(config['events'])} event(s), {count} sites")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="+", help="scenario slug or 'all'")
    args = parser.parse_args()
    scenarios = load_scenarios()
    selected = list(scenarios) if "all" in args.scenario else args.scenario
    unknown = set(selected) - set(scenarios)
    if unknown:
        raise SystemExit(f"unknown scenario(s): {', '.join(sorted(unknown))}")
    for slug in selected:
        prepare(slug, scenarios[slug])


if __name__ == "__main__":
    main()
