from losscalculator.damage_calculator import command_line_interface
import requests
import random
import json


def main():
    # Option to combine scenario creation/run
    combine_create_and_run = False

    # General params
    base_url = "http://losscalculator.openbuildingmap.org/"
    headers = {"Content-Type": "application/text"}

    # QuakeML input file
    QuakeML = open("attica.quakeml", "rb")

    # Scenario name that is referenced throughout the process
    # This scenario is only added once (in create_scenario).
    scenario = "attica"

    # Assessment source names that should be different for each request
    loss_assessment_source = "loss-calculator_7_9_2022"
    manual_assessment_source = "damage_report_7_9_2022"

    # Spatialite output file
    db_output_file = "attica.db"

    if combine_create_and_run:
        # Create and run scenario
        requests.post(
            url=base_url + "create_and_run_scenario",
            headers=headers,
            data=QuakeML,
            params={
                "scenario": scenario,
                "description": "Test model of attica",
                "assessment_source": loss_assessment_source,
            },
        )
    else:
        # Create scenario
        r = requests.post(
            url=base_url + "create_scenario",
            headers=headers,
            data=QuakeML,
            params={"scenario": scenario, "description": "Test model of attica"},
        )

        # Run scenario
        requests.post(
            url=base_url + "run_scenario",
            headers=headers,
            data=QuakeML,
            params={"scenario": scenario, "assessment_source": loss_assessment_source},
        )

    # Update mission planning
    updated_osm_ids = [655774755, 574890904, 574890960, 655831669]
    updated_status = 1
    requests.post(
        url=base_url + "update_mission_planning_status",
        params={"scenario": scenario, "status": updated_status},
        data=json.dumps(updated_osm_ids),
    )

    # Create damage assessment report
    r = requests.post(
        url=base_url + "create_damage_assessment_report",
        params={"scenario": scenario, "assessment_source": manual_assessment_source},
        files={"damage_report": open("damage_report.json", "rb")},
    )

    # Get Spatialite (SQLite) database output
    output = requests.get(
        url=base_url + "get_scenario_database",
        params={"scenario": "attica"},
    )

    with open(db_output_file, "wb") as f:
        f.write(output.content)


if __name__ == "__main__":
    main()
