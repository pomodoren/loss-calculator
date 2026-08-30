#!/usr/bin/env python3
"""Convert one OpenQuake scenario GMF realization to loss-calculator CSV.

OpenQuake exports scenario ground motions as a GMF table (``sid``/``site_id``,
``eid``/``event_id``, optional ``rlzi``, and ``gmv_<IMT>`` columns) plus a site
mesh table associating site ids with WGS84 longitude/latitude. This adapter joins
the two tables, selects exactly one event/realization, and writes the calculator's
``lon,lat,gmv_*`` format. A JSON sidecar records the selection and provenance.
"""

import argparse
import csv
import json
import math
from pathlib import Path


def _rows(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(line for line in source if not line.startswith("#")))


def _column(row, names):
    for name in names:
        if name in row:
            return name
    return None


def convert(gmf_path, sites_path, output_path, event_id=None, realization=None):
    """Convert and return metadata; reject ambiguous event/realization selections."""
    gmfs, sites = _rows(gmf_path), _rows(sites_path)
    if not gmfs or not sites:
        raise ValueError("OpenQuake GMF and site mesh must both contain data rows")
    site_key = _column(gmfs[0], ("site_id", "sid", "custom_site_id"))
    mesh_key = _column(sites[0], ("site_id", "sid", "custom_site_id"))
    event_key = _column(gmfs[0], ("event_id", "eid"))
    realization_key = _column(gmfs[0], ("rlz_id", "rlzi", "realization"))
    if not site_key or not mesh_key:
        raise ValueError("OpenQuake files need a site_id/sid/custom_site_id column")
    imts = [name for name in gmfs[0] if name.startswith("gmv_")]
    if not imts:
        raise ValueError("OpenQuake GMF contains no gmv_<IMT> columns")

    selected_event = _select(gmfs, event_key, event_id, "event")
    selected_rlz = _select(gmfs, realization_key, realization, "realization")
    selected = [
        row
        for row in gmfs
        if (not event_key or row[event_key] == selected_event)
        and (not realization_key or row[realization_key] == selected_rlz)
    ]
    mesh = {row[mesh_key]: row for row in sites}
    unknown = sorted({row[site_key] for row in selected if row[site_key] not in mesh})
    if unknown:
        raise ValueError(f"GMF refers to {len(unknown)} site ids absent from the site mesh")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=["lon", "lat", *imts], lineterminator="\n")
        writer.writeheader()
        for row in sorted(selected, key=lambda item: item[site_key]):
            site = mesh[row[site_key]]
            record = {"lon": site["lon"], "lat": site["lat"]}
            for imt in imts:
                value = float(row[imt])
                if not math.isfinite(value) or value < 0:
                    raise ValueError(f"invalid {imt} for site {row[site_key]}: {row[imt]}")
                record[imt] = value
            writer.writerow(record)

    metadata = {
        "hazard": {
            "engine": "OpenQuake Engine",
            "description": "Scenario ground-motion field exported by OpenQuake",
            "gmf_export": str(gmf_path),
            "site_mesh_export": str(sites_path),
            "event_id": selected_event,
            "realization": selected_rlz,
            "intensity_measure_types": [name[4:] for name in imts],
            "site_count": len(selected),
        }
    }
    sidecar = output.with_suffix(".metadata.json")
    sidecar.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def _select(rows, key, requested, label):
    if not key:
        return None
    values = sorted({row[key] for row in rows})
    if requested is not None:
        wanted = str(requested)
        if wanted not in values:
            raise ValueError(f"OpenQuake {label} {wanted} is not present")
        return wanted
    if len(values) != 1:
        raise ValueError(
            f"OpenQuake export has {len(values)} {label}s; select one with --{label}"
        )
    return values[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gmf", required=True, help="OpenQuake gmf_data CSV export")
    parser.add_argument("--sites", required=True, help="OpenQuake sitemesh CSV export")
    parser.add_argument("--output", required=True, help="loss-calculator ground-motion CSV")
    parser.add_argument("--event", help="event_id/eid to select when the export has several")
    parser.add_argument("--realization", help="rlz_id/rlzi to select when there are several")
    args = parser.parse_args()
    metadata = convert(args.gmf, args.sites, args.output, args.event, args.realization)
    print(
        f"wrote {args.output}: {metadata['hazard']['site_count']} OpenQuake sites, "
        f"event {metadata['hazard']['event_id']}, realization "
        f"{metadata['hazard']['realization']}"
    )


if __name__ == "__main__":
    main()
