import requests
import json
import os


def main():
    # Option to combine scenario creation/run. The option to combine the `create_scenario`
    # and `run_scenario` is purely convenience for the end-user. If a scenario is already
    # created, but another loss-calculator run should be requested, this variable should be
    # `False`.
    combine_create_and_run = False

    # General params
    base_url = "http://losscalculator.openbuildingmap.org/"

    # QuakeML input file
    QuakeML = open("athens.quakeml", "rb")

    # Scenario name that is referenced throughout the process
    # This scenario is only added once (in create_scenario).
    scenario = "Athens"

    # Assessment source names that should be different for each request
    loss_assessment_source = "loss-calculator"
    manual_assessment_source = "damage_report"

    # Spatialite output file
    db_output_file = "athens.db"

    username = os.environ.get("username", None)
    password = os.environ.get("password", None)

    r = requests.post(
        url=base_url + "token",
        headers={"Content-Type": "application/x-www-form-urlencoded", "token_type": "bearer"},
        data={"username": username, "password": password},
    )

    if r.status_code != 200:
        r.raise_for_status()

    token = "bearer " + r.json()["access_token"]
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/plain",
        "Authorization": token,
    }

    r = requests.post(
        url=base_url + "update_user_password",
        headers=headers,
        params={"password": "LOKI_TEST_API"},
    )
    print(r.content)

    # Get available scenarios
    output = requests.get(
        url=base_url + "get_scenarios",
        headers=headers,
        params={"scenario": scenario},
    )
    print(output.content)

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
                "boundingbox": "",
                "description": "Test model of Athens",
                "assessment_source": loss_assessment_source,
            },
        )
    else:
        bbox = {
            "lon_min": 23.64759,
            "lat_min": 37.97848,
            "lon_max": 23.68521,
            "lat_max": 38.01400,
        }

        # Create scenario
        r = requests.post(
            url=base_url + "create_scenario",
            headers=headers,
            params={
                "scenario": scenario,
                "description": "Test model of Athens",
            },
            json=bbox,
        )
        if r.status_code != 200:
            r.raise_for_status()

        # Run scenario
        requests.post(
            url=base_url + "run_scenario",
            headers={"Content-Type": "application/text", "Authorization": token},
            data=QuakeML,
            params={"scenario": scenario, "assessment_source": loss_assessment_source},
        )

    # Update mission planning
    updated_osm_ids = [82482673, 209090749, 216092203, 216092204]
    updated_status = 1
    requests.post(
        url=base_url + "update_mission_planning_status",
        headers=headers,
        params={"scenario": scenario, "status": updated_status},
        data=json.dumps(updated_osm_ids),
    )

    # Create damage assessment report
    requests.post(
        url=base_url + "create_damage_assessment_report",
        headers=headers,
        params={"scenario": scenario, "assessment_source": manual_assessment_source},
        files={"damage_report": open("damage_report.json", "rb")},
    )

    # Get full damage assessment report (including materials)
    output = requests.get(
        url=base_url + "get_damage_assessment_report",
        headers=headers,
        params={"scenario": scenario},
    )
    print(output.content)

    # Get damage assessments report of one status
    output = requests.get(
        url=base_url + "get_damage_assessment_status",
        headers=headers,
        params={"scenario": scenario, "status": "pending"},
    )
    print(output.content)

    # Get main material and probability
    output = requests.get(
        url=base_url + "get_building_main_material",
        headers=headers,
        params={"scenario": scenario},
    )
    print(output.content)

    # Get Spatialite (SQLite) database output
    output = requests.get(
        url=base_url + "get_scenario_database",
        headers=headers,
        params={"scenario": scenario},
    )

    with open(db_output_file, "wb") as f:
        f.write(output.content)


if __name__ == "__main__":
    main()
