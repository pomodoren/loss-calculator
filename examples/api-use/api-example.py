from losscalculator.damage_calculator import command_line_interface
import requests
import random
import json


def main():
    # Option to combine scenario creation/run
    combine_create_and_run = True

    # General params
    base_url = "http://127.0.0.1:8000/"
    headers = {"Content-Type": "application/text"}

    # QuakeML input file
    QuakeML = open("tests/data/test_exposuremodel/attica.quakeml", 'rb')

    # Scenario name that is referenced throughout the process
    scenario = "attica"

    # Assessment source names that should be different for each request
    loss_assessment_source = "loss-calculator run 1"
    manual_assessment_source = "damage report 1"

    # Spatialite output file
    db_output_file = "attica.db"

    if combine_create_and_run:
        # Create and run scenario
        requests.post(url=base_url + "create_and_run_scenario",
                      headers=headers,
                      data=QuakeML,
                      params={"scenario": scenario,
                              "description": "Test model of attica",
                              "assessment_source": loss_assessment_source})
    else:
        # Create scenario
        r = requests.post(url=base_url + "create_scenario",
                          headers=headers,
                          data=QuakeML,
                          params={"scenario": scenario,
                                  "description": "Test model of attica"})

        # Run scenario
        requests.post(url=base_url + "run_scenario",
                      headers=headers,
                      data=QuakeML,
                      params={"scenario": scenario,
                              "assessment_source": loss_assessment_source})

    # Update mission planning
    updated_osm_ids = [45404497, 45404498, 751883199, 751865286]
    updated_status = 1
    requests.post(url=base_url + "update_mission_planning_status",
                  params={"scenario": scenario,
                          "status": updated_status},
                  data=json.dumps(updated_osm_ids)
                  )

    # Create damage assessment report
    r = requests.post(url=base_url + "create_damage_assessment_report",
                  params={"scenario": scenario,
                          "assessment_source": manual_assessment_source},
                  files={'damage_report': open('same_damage_report.json', 'rb')}
                  )

    # Get Spatialite (Sqlite) database output
    output = requests.get(
        url=base_url + "get_scenario_database",
        params={"scenario": "attica"},
    )

    with open(db_output_file, "wb") as f:
        f.write(output.content)


if __name__ == "__main__":
    main()
