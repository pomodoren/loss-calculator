#!/usr/bin/env python3
"""Prepare, run, and convert configured OpenQuake scenarios."""

import argparse
import json
import os
import subprocess
from pathlib import Path

import generate
import import_gmf

ROOT = Path(__file__).resolve().parent


def _new_export(export_dir, pattern, before):
    candidates = set(export_dir.glob(pattern)) - before
    if len(candidates) != 1:
        raise RuntimeError(
            f"expected one new {pattern} in {export_dir}, found {len(candidates)}"
        )
    return candidates.pop()


def _config(workspace):
    workspace.mkdir(parents=True, exist_ok=True)
    config = workspace / "openquake.cfg"
    config.write_text(
        "[distribution]\n"
        "oq_distribute = no\n"
        "serialize_jobs = 1\n\n"
        "[dbserver]\n"
        f"file = {workspace / 'db.sqlite3'}\n"
        "host = 127.0.0.1\nport = 1908\nreceiver_host =\n"
        "receiver_ports = 1912-1930\nauthkey = changeme\n\n"
        "[directory]\nshared_dir =\ncustom_tmp = /tmp\n"
        "mosaic_dir =\nmosaic_boundaries_file =\n",
        encoding="utf-8",
    )
    return config


def _enrich_metadata(output, slug, scenario, event):
    sidecar = output.with_suffix(".metadata.json")
    metadata = json.loads(sidecar.read_text(encoding="utf-8"))
    metadata["hazard"].update(
        {
            "scenario": slug,
            "scenario_name": scenario["name"],
            "event": event["id"],
            "magnitude": event["magnitude"],
            "rake": event["rake"],
            "dip": event["dip"],
            "nominal_center": scenario["center"],
            "gsim": scenario["gsim"],
            "vs30_m_per_s": scenario["vs30"],
            "z1pt4_m": scenario.get("z1pt4"),
            "source_config": "earthquake-gen/scenarios.json",
            "status": "illustrative hypothetical stress test; not calibrated",
        }
    )
    for key in (
        "fault_id",
        "fault_id_property",
        "fault_file",
        "fault_catalog",
        "fault_slip_type",
        "fault_dip_direction",
        "rupture_length_km",
        "upper_depth",
        "lower_depth",
    ):
        if key in event:
            metadata["hazard"][key] = event[key]
    sidecar.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def run_scenario(slug, scenario, oq, workspace, output_root, event_filter=None):
    generate.prepare(slug, scenario)
    scenario_dir = ROOT / "scenarios" / slug
    environment = os.environ.copy()
    environment.update(
        {
            "OQ_CONFIG_FILE": str(_config(workspace)),
            "OQ_DATADIR": str(workspace),
            "MPLCONFIGDIR": "/tmp/openquake-mpl",
        }
    )
    for event in scenario["events"]:
        if event_filter and event["id"] not in event_filter:
            continue
        resolved_event = generate.resolve_event(scenario, event)
        event_id = event["id"]
        export_dir = scenario_dir / "exports" / event_id
        export_dir.mkdir(parents=True, exist_ok=True)
        old_gmfs = set(export_dir.glob("gmf-data_*.csv"))
        old_sites = set(export_dir.glob("sitemesh_*.csv"))
        subprocess.run(
            [
                str(oq),
                "engine",
                "--run",
                str(scenario_dir / f"job_{event_id}.ini"),
                "--exports",
                "csv",
            ],
            cwd=ROOT.parent,
            env=environment,
            check=True,
        )
        gmf = _new_export(export_dir, "gmf-data_*.csv", old_gmfs)
        sites = _new_export(export_dir, "sitemesh_*.csv", old_sites)
        output = Path(output_root) / slug / f"ground_motion_{event_id}.csv"
        import_gmf.convert(gmf, sites, output)
        _enrich_metadata(output, slug, scenario, resolved_event)
        print(f"imported {slug}/{event_id} -> {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="+", help="scenario slug or 'all'")
    parser.add_argument("--oq", default=ROOT.parent / ".venv-openquake/bin/oq")
    parser.add_argument("--workspace", default=ROOT.parent / ".openquake")
    parser.add_argument("--output", default=ROOT / "outputs")
    parser.add_argument(
        "--event", action="append", help="run only this event id (repeat for several)"
    )
    args = parser.parse_args()
    oq = Path(args.oq).resolve()
    if not oq.is_file():
        raise SystemExit(f"OpenQuake executable not found: {oq}")
    scenarios = generate.load_scenarios()
    selected = list(scenarios) if "all" in args.scenario else args.scenario
    unknown = set(selected) - set(scenarios)
    if unknown:
        raise SystemExit(f"unknown scenario(s): {', '.join(sorted(unknown))}")
    # A fresh calculation database avoids an interrupted OpenQuake job leaving
    # later invocations stuck forever in its queue.
    workspace = Path(args.workspace).resolve() / f"run-{os.getpid()}"
    for slug in selected:
        available = {event["id"] for event in scenarios[slug]["events"]}
        if args.event and not set(args.event) <= available:
            unknown_events = sorted(set(args.event) - available)
            raise SystemExit(f"unknown event(s) for {slug}: {', '.join(unknown_events)}")
        run_scenario(slug, scenarios[slug], oq, workspace, args.output, args.event)


if __name__ == "__main__":
    main()
