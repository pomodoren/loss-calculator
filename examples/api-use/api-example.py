import requests
import json


def main():
    # Option to combine scenario creation/run. The option to combine the `create_scenario`
    # and `run_scenario` is purely convenience for the end-user. If a scenario is already
    # created, but another loss-calculator run should be requested, this variable should be
    # `False`.
    combine_create_and_run = False

    # General params
    base_url = "http://losscalculator.openbuildingmap.org/"
    headers = {"Content-Type": "application/text"}

    # QuakeML input file
    QuakeML = open("mosbach.quakeml", "rb")

    # Scenario name that is referenced throughout the process
    # This scenario is only added once (in create_scenario).
    scenario = "Mosbach"

    # Assessment source names that should be different for each request
    loss_assessment_source = "loss-calculator_7_9_2022"
    manual_assessment_source = "damage_report_7_9_2022"

    # Spatialite output file
    db_output_file = "mosbach.db"

    if combine_create_and_run:
        # Create and run scenario. Optionally a bounding box can be given as parameter to
        # the `create_and_run_scenario` request, but if this is not given, the function uses
        # the provided QuakeML file to create a bounding box.
        requests.post(
            url=base_url + "create_and_run_scenario",
            headers=headers,
            data=QuakeML,
            params={
                "scenario": scenario,
                "description": "Test model of Mosbach",
                "assessment_source": loss_assessment_source,
            },
        )
    else:
        bbox = {
            "lon_min": 8.63706,
            "lat_min": 49.34848,
            "lon_max": 8.77422,
            "lat_max": 49.47723,
        }
        # Create scenario
        requests.post(
            url=base_url + "create_scenario",
            headers=headers,
            params={
                "scenario": scenario,
                "description": "Test model of Mosbach",
                "boundingbox": bbox,
            },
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
    requests.post(
        url=base_url + "create_damage_assessment_report",
        params={"scenario": scenario, "assessment_source": manual_assessment_source},
        files={"damage_report": open("damage_report.json", "rb")},
    )

    # Get Spatialite (SQLite) database output
    output = requests.get(
        url=base_url + "get_scenario_database",
        params={"scenario": scenario},
    )

    with open(db_output_file, "wb") as f:
        f.write(output.content)


if __name__ == "__main__":
    main()
