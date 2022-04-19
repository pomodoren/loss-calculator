from fastapi import FastAPI, Body, HTTPException
import logging


logger = logging.getLogger(__name__)

# the api can be started (after installation) with
#
#    uvicorn --host 0.0.0.0 losscalculator.api.exposure:app

app = FastAPI()


@app.get("/")
async def greeting() -> str:
    return f"Welcome to the exposure API"


@app.get("/exposure")
async def exposure(lat_min, lon_min, lat_max, lon_max):
    """request exposure from our exposure_database.
    this is the data used by other users to submit damage reports
    posted against
    """
    # exposure_database = ...# mockup
    # exposure_data = exposure_database.query(
    #     lat_min, lon_min, lat_max, lon_max
    # )

    # taras csv exposure file
    return exposure_data


@app.post("/report_damage")
async def report_damage(osm_id, damage_state, method, date):
    """This endpoint allows users to add damage reports into our system
    """
    logger.info(f"somebody reported damage for building {osm_id}")
    assert method in ("manual", "automatic", "inspection")
    if osm_id not in damage_database.osm_ids:
        return HTTPException(status_code=500, detail="We don't know that building, yet.")

    damage_database.update_damage(osm_id, damage_state, method, date)

    return "thank you"


@app.get("/damage-report")
async def damage_report(latitude_min: float, latitude_max: float, longitude_min: float, longitude_max: float):
    # This endpoint delivers damage reports for a given bounding box
    taras_file = ...
    return taras_file
