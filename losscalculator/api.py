import argparse
import json
import logging
import os
import requests

from typing import Union, List
from datetime import timedelta
from fastapi import FastAPI, Body, HTTPException, File, Depends, status
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from obspy.io.quakeml.core import Unpickler, Pickler
from exposurelib.database import SpatiaLiteExposure
from pydantic import BaseModel

from losscalculator.damage_calculator import damage_calculator
from losscalculator.shakemapservice import ShakemapiService
from losscalculator.user_handler import UserHandler, Token, User

logger = logging.getLogger(__name__)

QuakeMLUnpickler = Unpickler()
QuakeMLPicker = Pickler()


class BoundingBox(BaseModel):
    """
    The `BoundingBox` class implements a `BaseModel` for a bounding box that is used by the
    `create_scenario` POST request.
    """

    lon_min: float
    lon_max: float
    lat_min: float
    lat_max: float


class LosscalculatorApi(FastAPI):
    """
    The loss-calculator API communicates with end-users and is able to run the loss-calculator,
    update mission plannings and integrate damage reports into an exposure database.

    Attributes:
        data_dir (str):
            Directory pathname where all data is stored.
        exposure_database (str):
            Filepath to the source Spatialite exposure database.
        config (str):
            Filepath to the configuration file. This filepath is inside the
            `data_dir` directory.
    """

    def __init__(self, data_dir: str = None, exposure_database: str = None):
        super().__init__()
        self.data_dir = data_dir
        self.exposure_database = exposure_database
        if self.data_dir is None:
            logger.warning("Missing parameter: data_dir. Using current directory...")
            self.data_dir = os.getcwd()

        if self.exposure_database is None:
            logger.warning("Missing parameter: exposure_database. Using default `exposure.db`")
            self.exposure_database = "exposure.db"

        self.config = self.load_json()

    def add_scenario_to_config(
        self,
        name: str,
        description: str,
        exposure_model_database: str,
        exposure_model_config: str,
        overwrite: bool = False,
    ):
        """
        Adds a scenario to the config file. A scenario should be added to the config file for
        each earthquake scenario. Using a scenario, one can run the loss-calculator, manage
        a mission planning or save damage reports.

        Args:
            name (str):
                Name of the scenario
            description (str):
                Description of the scenario
            exposure_model_database (str):
                Filepath of the scenario exposure model database
            exposure_model_config (str):
                The name of the exposure model configuration that defines the taxonomy
                mapping and fragility functions
            overwrite (bool):
                Defines if a scenario can be overwritten.
        """

        if self.scenario_exists(name) and not overwrite:
            return None

        if not self.exposure_model_config_exists(exposure_model_config):
            logger.warning(
                f"Exposure model config {exposure_model_config} does not exist. Returning..."
            )
            return None

        self.config["scenarios"][name] = {
            "description": description,
            "exposure_database_filepath": exposure_model_database,
            "exposure_model_config": exposure_model_config,
        }
        self.write_json()

    def add_exposure_model_to_config(
        self,
        name: str,
        description: str,
        fragility_source: str,
        taxonomy_source: str,
        use_xml_fragilities: bool = True,
        overwrite: bool = False,
    ):
        """
        Adds an exposure model config to the config file

        Args:
            name (str):
                Name of the exposure model configuration
            description (str):
                Description of the exposure model configuration
            fragility_source (str):
                Filepath of the fragility-functions file
            taxonomy_source (str):
                Filepath of the taxonomy-mapping file
            use_xml_fragilities (bool):
                Defines if an XML file is used for the fragility functions
            overwrite (bool):
                Defines if an exposure model config can be overwritten.
        """

        if self.exposure_model_config_exists(name) and not overwrite:
            logger.warning(f"Exposure model {name} exists already. Returning...")
            return

        exposure_model_config = {
            "fragility_source": fragility_source,
            "taxonomy_map_filepath": taxonomy_source,
            "use_xml_fragilities": use_xml_fragilities,
        }
        self.config["exposure_model_configs"][name] = {
            "description": description,
            "config": exposure_model_config,
        }

        self.write_json()

    def load_json(self):
        """
        Imports the JSON configuration file.

        Returns:
            JSON configuration
        """

        if os.path.exists(self.config_file):
            with open(self.config_file, "r") as f:
                config = json.load(f)
            return config

        logger.warning(
            f"Data config not found in {self.config_file}. Writing empty config file..."
        )
        return self.add_standard_config()

    def get_exposure_model_config(self, name: str):
        """
        Returns an exposure model configuration.

        Args:
            name (str):
                Name of the exposure model configuration
        """

        if not self.exposure_model_config_exists(name):
            return None
        return self.config["exposure_model_configs"][name]["config"]

    def get_template_quakeml(self):
        """
        Returns a QuakeML file used as template
        """

        return self.config["template_quakeml"]

    def get_scenario_config(self, name: str):
        """
        Returns a scenario configuration

        Args:
            name (str):
                Name of the scenario
        """

        if not self.scenario_exists(name):
            return None

        scenario = self.config["scenarios"][name]
        exposure_model_name = scenario["exposure_model_config"]
        exp_model = self.get_exposure_model_config(exposure_model_name).copy()
        exp_model["exposure_database_filepath"] = scenario["exposure_database_filepath"]
        return exp_model

    def get_exposure_model_database(self, scenario_name: str):
        """
        Returns the exposure model database of a scenario

        Args:
            scenario_name (str):
                Name of the scenario
        """

        if not self.scenario_exists(scenario_name):
            raise HTTPException(
                status_code=500, detail=f"Scenario {scenario_name} does not exist"
            )

        if not self.exposure_database_exists(scenario_name):
            raise HTTPException(
                status_code=500, detail=f"Database of scenario {scenario_name} does not exist"
            )

        return SpatiaLiteExposure(
            database_filepath=self.get_scenario_config(scenario_name)[
                "exposure_database_filepath"
            ]
        )

    def write_json(self, config=None):
        """
        Write the configuration to a JSON file

        Args:
            config (optional):
                Filepath of a config file to write to
        """

        if config is None:
            config = self.config

        with open(self.config_file, "w") as f:
            json.dump(config, f)

    def scenario_exists(self, name) -> bool:
        """
        Check if a scenario exists

        Args:
            name (str):
                Name of scenario
        """

        if name not in self.config["scenarios"]:
            logger.debug(f"Scenario {name} does not exist...")
            return False
        return True

    def exposure_model_config_exists(self, name) -> bool:
        """
        Check if an exposure model configuration exists

        Args:
            name (str):
               Name of exposure model
        """

        if name not in self.config["exposure_model_configs"]:
            logger.debug(f"Exposure model {name} does not exist...")
            return False

        return True

    def exposure_database_exists(self, name) -> bool:
        """
        Check if exposure database exists.

        Args:
            name (str):
                Name of exposure database
        """

        exposure_database_filepath = self.get_scenario_config(name)[
            "exposure_database_filepath"
        ]
        if not os.path.exists(exposure_database_filepath):
            logger.debug(
                f"Exposure database of scenario {name} does not exists.\n \
                Filepath is {exposure_database_filepath}."
            )
            return False

        return True

    def add_standard_config(self):
        """
        Writes a standard configuration file with attributes:
        `exposure_database`, `exposure_model_configs`, `scenarios`
        """

        # TODO: This should be done in a Dockerfile but for now this will do.
        exposure_model_config = {
            "fragility_source": os.path.join(self.data_dir, "EuropeFragilities.xml"),
            "taxonomy_map_filepath": os.path.join(self.data_dir, "EuropeTaxonomy.csv"),
            "use_xml_fragilities": True,
        }

        exposure_models_config = {
            "Europe": {
                "description": "Exposure model config for Europe",
                "config": exposure_model_config,
            }
        }

        config = {
            "exposure_database": {
                "host": os.environ.get("host"),
                "port": os.environ.get("port"),
                "dbname": os.environ.get("dbname"),
                "username": os.environ.get("username"),
                "password": os.environ.get("password"),
            },
            "exposure_model_configs": exposure_models_config,
            "scenarios": {},
            "template_quakeml": os.path.join(self.data_dir, "template.quakeml"),
        }

        self.write_json(config)
        return config

    @property
    def config_file(self):
        return os.path.join(self.data_dir, "config.json")

    @property
    def exposure_model_configs(self):
        return [
            (name, data["description"])
            for name, data in self.config["exposure_model_configs"].items()
        ]

    @property
    def scenarios(self):
        return [(name, data["description"]) for name, data in self.config["scenarios"].items()]


DATA_DIR = os.environ.get("LOSSCALCULATOR_DATA", None)
GDE_DB = os.environ.get("GDE_DATABASE", None)
app = LosscalculatorApi(data_dir=DATA_DIR, exposure_database=GDE_DB)
user_handler = UserHandler()


@app.post("/token", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Login with username and password to get an access token that can be used to call functions
    in the API.

    Args:
        form_data:
            Credentials of the user in JSON format, with keys username and password.

    Returns:
        Access token.
    """

    authenticated, user = user_handler.authenticate_user(form_data.username, form_data.password)
    if not authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=user_handler.access_token_expire_minutes)
    access_token = user_handler.create_access_token(
        data={"sub": user.username}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/update_user_password")
async def update_user_password(
    password: str, current_user: User = Depends(user_handler.get_current_active_user)
):
    """
    Update the password of the current user.

    Args:
        password:
            Updated password.
        current_user:
            User that is accessing the API.

    """

    user_handler.update_user_password(current_user.username, password)
    return {}


@app.get("/get_scenarios")
async def get_scenarios(current_user: User = Depends(user_handler.get_current_active_user)):
    """
    Args:
        current_user:
            User that is accessing the API.

    Returns:
        All scenarios existing in the API.
    """

    return {"scenarios": app.scenarios}


@app.get("/get_exposure_model_configs")
async def get_exposure_model_configs(
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Args:
        current_user:
            User that is accessing the API.

    Returns:
        The fragility curves and taxonomy mapping that is used for the loss calculation.
    """

    return {"exposure_model_configs": app.exposure_model_configs}


@app.get("/get_scenario_database")
async def get_scenario_database(
    scenario: str,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Get the exposure model database of scenario in Spatialite format.

    Args:
        scenario (str):
            Name of scenario
        current_user:
            User that is accessing the API.

    Returns:
        Exposure model (FileResponse)
    """

    if not app.scenario_exists(scenario):
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} does not exist")

    scenario_database_file = app.config["scenarios"][scenario]["exposure_database_filepath"]
    return FileResponse(scenario_database_file)


@app.post("/create_scenario_from_epicenter")
async def create_scenario_from_epicenter(
    longitude: float,
    latitude: float,
    scenario: str,
    description: str,
    exposure_model_config: str = "Europe",
    current_user: User = Depends(user_handler.check_user_write_permission),
):
    """
    Create scenario for the losscalculator API. Using the bounding box around the coordinates of
    the QuakeML file, the exposure database is clipped and saved to the internal file system as
    a Spatialite database.

    Args:
        longitude (float):
            Longitude of the earthquake epicenter (degrees).
        latitude (float):
            Latitude of the earthquake epicenter (degrees).
        scenario (str):
            Name of the scenario.
        description (str):
            Description of the scenario.
        exposure_model_config (str):
            Name identifier of the configuration that is used. This configuration includes a
            taxonomy-mapping file and a fragilities file.
        current_user:
            User that is accessing the API.
    """

    bbox = await get_bbox_from_epicenter(longitude, latitude)
    await create_scenario(
        scenario=scenario,
        description=description,
        boundingbox=bbox,
        exposure_model_config=exposure_model_config,
    )
    return {}


@app.post("/create_scenario")
async def create_scenario(
    scenario: str,
    description: str,
    boundingbox: Union[BoundingBox, None] = None,
    exposure_model_config: str = "Europe",
    current_user: User = Depends(user_handler.check_user_write_permission),
):
    """
    Create scenario for the losscalculator API. Using a bounding box as input, the source
    exposure database is clipped and saved to the internal file system as a SpatiaLite database.

    Args:
        scenario (str):
            Name of the scenario.
        description (str):
            Description of the scenario.
        boundingbox (BoundingBox):
            The extent of the scenario.
        exposure_model_config (str):
            Name identifier of the configuration that is used. This configuration includes a
            taxonomy-mapping file and a fragilities file.
        current_user:
            User that is accessing the API.
    """

    logger.info(f"boundingbox: {boundingbox}")
    # Check if scenario already exists
    if app.scenario_exists(scenario):
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} already exists")

    # Check if exposure model exists
    if not app.exposure_model_config_exists(exposure_model_config):
        raise HTTPException(
            status_code=500,
            detail=f"Exposure model preset {exposure_model_config} does not exist",
        )

    # Clip exposure model in the QuakeML file and copy to a new exposure database
    exposure_model_db_name = os.path.join(app.data_dir, f"{scenario}Exposure.db")
    await create_exposure_database(
        app.config["exposure_database"], exposure_model_db_name, boundingbox
    )

    # Create a new scenario in the config file
    app.add_scenario_to_config(
        name=scenario,
        description=description,
        exposure_model_database=exposure_model_db_name,
        exposure_model_config=exposure_model_config,
    )
    return {}


async def create_exposure_database(
    postgis_config,
    exposure_model_file: str,
    boundingbox: BoundingBox,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Creates a new exposure database on the server from the source exposure database, using a
    bounding box as input.

    Args:
        postgis_config (dictionary):
                Dictionary containing the connection credentials for the PostGIS database:
                `host`: host name of the server
                `dbname`: name of the database
                `port`: port to access the server
                `username`: name of the database user
                `password`: password of the database user
        exposure_model_file (str):
            Filepath to the created clipped exposure model.
        boundingbox (BoundingBox):
            The extent of the scenario.
        current_user:
            User that is accessing the API.
    """

    logger.info("Creating new database")
    # Remove db
    if os.path.exists(exposure_model_file):
        os.remove(exposure_model_file)

    # Connect to clipped database
    exposure_model = SpatiaLiteExposure(database_filepath=exposure_model_file)
    exposure_model.connect()
    exposure_model.create_tables()
    exposure_model.connection.commit()

    # Insert from PostGIS
    exposure_model.import_from_postgis(
        exposure_source_db_config=postgis_config,
        model="standard",
        import_area=boundingbox.dict(),
    )

    # Add status column to table Entity for mission planning
    sql_statement = "ALTER TABLE Entity ADD status INTEGER"
    exposure_model.cursor.execute(sql_statement)

    # Add material column to table Entity for material probabilities
    sql_statement = "ALTER TABLE Entity ADD main_material VARCHAR"
    exposure_model.cursor.execute(sql_statement)
    sql_statement = "ALTER TABLE Entity ADD main_material_probability VARCHAR"
    exposure_model.cursor.execute(sql_statement)

    # Add status column to table Assessment for assessment reports
    sql_statement = "ALTER TABLE Assessment ADD status INTEGER"
    exposure_model.cursor.execute(sql_statement)

    exposure_model.commit_and_close()


@app.post("/run_scenario_from_quakeml")
async def run_scenario_from_quakeml(
    scenario: str,
    assessment_source: str,
    event_quakeml: str = Body(...),
    current_user: User = Depends(user_handler.check_user_write_permission),
):
    """
    Run the loss-calculator for a given scenario.

    Args:
        scenario (str):
            Scenario name
        assessment_source (str):
            Assessment identifier (e.g. campaign name)
        event_quakeml (Body):
            QuakeML file
        current_user:
            User that is accessing the API.
    """

    if not app.scenario_exists(scenario):
        raise HTTPException(status_code=500, detail=f"Scenario {scenario} not yet created")

    scenario_config = app.get_scenario_config(scenario)
    shakemap_service = ShakemapiService()

    if not os.path.exists(scenario_config["fragility_source"]):
        raise HTTPException(
            status_code=500,
            detail=f"Fragility source {scenario_config['fragility_source']} does not exist",
        )

    if not os.path.exists(scenario_config["taxonomy_map_filepath"]):
        raise HTTPException(
            status_code=500,
            detail=f"Taxonomy map {scenario_config['taxonomy_map_filepath']} does not exist",
        )
    try:
        gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=500, detail="Loss calculator failed to connect to shakemap service"
        )

    intensity_map = None
    damage_calculator(
        intensity_measure_map_filepath=intensity_map,
        gm_field=gm_field,
        assessment_source=assessment_source,
        **scenario_config,
    )
    return {}


@app.post("/run_scenario")
async def run_scenario(
    scenario: str,
    assessment_source: str,
    magnitude: float,
    depth: float,
    longitude: float,
    latitude: float,
    current_user: User = Depends(user_handler.check_user_write_permission),
):
    """
    Run the loss-calculator for a given scenario.

    Args:
        scenario (str):
            Scenario name
        assessment_source (str):
            Assessment identifier (e.g. campaign name)
        magnitude (float):
            Magnitude of the earthquake.
        depth (float):
            Depth of the earthquake.
        longitude (float):
            Longitude of the earthquake epicenter (degrees).
        latitude (float):
            Latitude of the earthquake epicenter (degrees).
        current_user:
            User that is accessing the API.
    """

    # Get template catalog
    catalog = QuakeMLUnpickler.load(app.get_template_quakeml())
    event = catalog[0]

    # Set attributes
    event.event_descriptions[0].text = assessment_source
    event.origins[0].latitude = latitude
    event.origins[0].longitude = longitude
    event.origins[0].depth = depth
    event.magnitudes[0].mag = magnitude

    # Write new QuakeML
    nsmap = getattr(catalog, "nsmap", {})
    QuakeMLPicker.ns_dict.update(nsmap)
    event_quakeml = QuakeMLPicker.dumps(catalog)
    return await run_scenario_from_quakeml(scenario, assessment_source, event_quakeml)


@app.post("/create_and_run_scenario")
async def create_and_run_scenario(
    magnitude: float,
    depth: float,
    longitude: float,
    latitude: float,
    boundingbox: Union[BoundingBox, None] = None,
    scenario: Union[str, None] = None,
    scenario_description: Union[str, None] = None,
    exposure_model_config: str = "Europe",
    assessment_source: str = "losscalculator",
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Combine methods create_scenario and run_scenario into one POST call.

    Args:
        magnitude (float):
            Magnitude of the earthquake.
        depth (float):
            Depth of the earthquake.
        longitude (float):
            Longitude of the earthquake epicenter (degrees).
        latitude (float):
            Latitude of the earthquake epicenter (degrees).
        boundingbox (BoundingBox):
            The extent of the scenario.
        scenario (str):
            Scenario name
        scenario_description (str):
            Description of the scenario
        exposure_model_config (str):
            Name of the exposure configuration. Currently, only Europe is implemented
        assessment_source (str):
            Assessment identifier (e.g. campaign name)
        current_user:
            User that is accessing the API.
    """

    # Create scenario
    if boundingbox is None:
        await create_scenario_from_epicenter(
            longitude=longitude,
            latitude=latitude,
            scenario=scenario,
            description=scenario_description,
            exposure_model_config=exposure_model_config,
        )
    else:
        await create_scenario(
            scenario=scenario,
            description=scenario_description,
            exposure_model_config=exposure_model_config,
            boundingbox=boundingbox,
        )

    # Run scenario
    return await run_scenario(
        scenario=scenario,
        assessment_source=assessment_source,
        magnitude=magnitude,
        depth=depth,
        longitude=longitude,
        latitude=latitude,
    )


@app.post("/update_mission_planning_status")
async def update_mission_planning_status(
    scenario: str,
    status: int,
    osm_ids: List[str] = Body(...),
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Update status for list of building IDs in exposure model of a scenario.

    Args:
        scenario (str):
            Name of the scenario
        status (int):
            Mission planning status code (0; 1; 2)
        osm_ids:
            OSM ids that should be updated with the status code
        current_user:
            User that is accessing the API.
    """

    db = app.get_exposure_model_database(scenario)

    logger.debug("Connecting to database...")
    db.connect(init_spatial_metadata=False)

    sql_statement = f"""
                    UPDATE Entity
                    SET status={status}
                    WHERE osm_id IN ({','.join(osm_ids)})
                    """

    logger.debug(sql_statement)
    db.cursor.execute(sql_statement)
    db.connection.commit()
    db.close()
    logger.debug("Entities updated.")
    return {}


@app.post("/create_damage_assessment_report")
async def create_damage_assessment_report(
    scenario: str,
    assessment_source: str,
    damage_report: bytes = File(...),
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Create a damage assessment report in the scenario database, based on a manual assessment.

    Args:
        scenario (str):
            Name of the scenario
        assessment_source (str):
            Assssment identifier (e.g. campaign name)
        damage_report (bytes):
            Damage report in JSON file
        current_user:
            User that is accessing the API.
    """

    # Parse damage report
    damage_report = json.loads(damage_report)

    # Connect to scenario database
    db = app.get_exposure_model_database(scenario)

    # Connect to the database
    logger.debug("Connecting to database...")
    db.connect(init_spatial_metadata=False)

    # Add assessment sources
    assessment_source_ids = {}
    for assessment_method in damage_report["assessmentSourceMethods"]:
        # Get the assessment source ID if it exists, otherwise add the assessment source
        # to the database
        unique_assessment_source = assessment_source + "_" + assessment_method
        assessment_source_id = db.get_assessment_source_id(unique_assessment_source)
        if assessment_source_id is None:
            assessment_source_id = db.insert_assessment_source(
                unique_assessment_source, assessment_method
            )
        assessment_source_ids[assessment_method] = assessment_source_id
        logger.debug(
            f"Added assessment source {unique_assessment_source}, with "
            f"assessment-source ID: {assessment_source_ids[assessment_method]}"
        )

    # Add damage scales
    damage_scale_and_state_ids = {}
    for damage_scale_name, damage_values in damage_report["damageScales"].items():
        # Insert the damage states into the database
        damage_scale_states = damage_values["states"]
        damage_scale_and_state_ids[damage_scale_name] = [
            db.insert_damage_state(damage_scale_name, state) for state in damage_scale_states
        ]
        logger.debug(
            f"Added damage-scale IDs for damage scale {damage_scale_name}: "
            f"{damage_scale_and_state_ids[damage_scale_name]}"
        )

        # Check if all damage scale states are valid
        if None in damage_scale_and_state_ids[damage_scale_name]:
            raise HTTPException(
                status_code=500,
                detail=f"For the damage scale {damage_scale_name}, there is at least one "
                f"damage state that does not exist in the database.",
            )

    # Set date
    date = damage_report.get("date", None)

    # Iterate through OSM-IDs and add each damage assessment
    for osm_id, vals in damage_report["osmBuildingIds"].items():
        # Retrieve entity ID using the OSM ID.
        entity_id = db.get_entity_id(osm_id=int(osm_id))

        # Retrieve main material and probability
        material = vals.get("material", None)
        if material:
            main_material = material["mainMaterial"]
            main_probability = material["mainMaterialProbability"]
            sql_statement = f"""
                UPDATE Entity
                SET main_material='{main_material}',
                    main_material_probability='{main_probability}'
                WHERE id = {entity_id}
                """
            db.cursor.execute(sql_statement)

        # Iterate through each damage assessment of the building
        for damage_assessment in vals.get("damage", []):
            assessment_source_method = damage_assessment["assessmentSourceMethod"]
            assessment_source_id = assessment_source_ids[assessment_source_method]
            damage_scale = damage_assessment["damageScale"]

            # Create damage view
            view_name = f"view_damage_{assessment_source}_{assessment_source_method}".replace(
                " ", "_"
            )
            damage_states = [
                (idx, state.replace(" ", "_"))
                for idx, state in zip(
                    damage_scale_and_state_ids[damage_scale],
                    damage_report["damageScales"][damage_scale]["states"],
                )
            ]
            if not db.view_exists(view_name):
                db.create_damage_view(
                    view_name=view_name,
                    entity_type="building",
                    assessment_source_id=assessment_source_id,
                    damage_states=damage_states,
                )

            # Set arguments of the assessment
            args = {
                "entity_id": entity_id,
                "assessment_source_id": assessment_source_id,
                "damage_values": damage_assessment["values"],
                "damage_ids": damage_scale_and_state_ids[damage_scale],
                "comment": vals.get("comment", ""),
                "date": date,
            }
            logger.debug(f"Inserting in database for OSM building {osm_id}: \n {args}")

            # Insert damage assessment
            db.insert_complete_damage_assessment(**args)
            assessment_id = db.get_assessment_id(entity_id, assessment_source_id)

            # Set assessment status
            status = damage_assessment.get("status", None)
            if status.lower() == "pending":
                status_id = 1
            elif status.lower() == "finished":
                status_id = 2
            elif not status:
                status_id = "NULL"
            else:
                logger.exception(
                    f"Status `{status}` is invalid. Please choose either `Pending` or "
                    f"`Finished`"
                )
                return

            # Update in database
            sql_statement = f"""
                            UPDATE Assessment
                            SET status={status_id}
                            WHERE id = {assessment_id}
                            """
            db.cursor.execute(sql_statement)

    db.commit_and_close()
    return {}


@app.get("/get_damage_assessment_report")
async def get_damage_assessment_report(
    scenario: str,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Get all damage assessments stored the exposure database. Returns the ID, Quadkey, geometry,
    main material and main material probability of the entity and the ID, status and timestamp
    of the damage assessment.

    Args:
        scenario (str):
            Name of the scenario.
        current_user:
            User that is accessing the API.
    """

    # Retrieve the scenario database
    db = app.get_exposure_model_database(scenario)

    # Connect to the database
    logger.debug("Connecting to database...")
    db.connect(init_spatial_metadata=False)

    sql_statement = """
        SELECT Entity.osm_id, Entity.quadkey, ST_AsText(Entity.geom),  Entity.main_material,
            Entity.main_material_probability, Assessment.id, Assessment.status, Assessment.date
        FROM Assessment
        INNER JOIN Entity
            ON Assessment.entity_id = Entity.id
        INNER JOIN AssessmentSource
            ON Assessment.assessment_source_id = AssessmentSource.id
        WHERE Assessment.status IS NOT NULL
        ORDER BY Entity.quadkey, Entity.osm_id, Assessment.date DESC
        """

    db.cursor.execute(sql_statement)
    result = db.cursor.fetchall()

    # Close the database connection
    db.close()

    cols = [
        "osmBuildingIds",
        "quadkey",
        "geometry",
        "mainMaterial",
        "mainMaterialProbability",
        "assessmentId",
        "status",
        "timestamp",
    ]

    if len(result) == 0:
        return {}
    else:
        return {
            "entities": [{var: attr for var, attr in zip(cols, entity)} for entity in result]
        }


@app.get("/get_damage_assessment_status")
async def get_damage_assessment_status(
    scenario: str,
    status: str = None,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Get all damage assessments in the exposure database.

    Args:
        scenario (str):
            Name of the scenario.
        status (str):
            Status of the damage assessments (`pending` or `finished`). If set to `None`,
            all damage assessments are returned.
        current_user:
            User that is accessing the API.

    Returns:
        The ID, Quadkey, geometry of the entity and the ID, status and timestamp of the damage
        assessment.
    """

    # Connect to the scenario database
    db = app.get_exposure_model_database(scenario)

    # Connect to the database
    logger.debug("Connecting to database...")
    db.connect(init_spatial_metadata=False)

    status_id = None
    if status == "pending":
        status_id = 1
    elif status == "finished":
        status_id = 2

    sql_statement = """
        SELECT Entity.osm_id, Entity.quadkey, ST_AsText(Entity.geom), Assessment.id,
            Assessment.status, Assessment.date
        FROM Assessment
        INNER JOIN Entity
            ON Assessment.entity_id = Entity.id
        INNER JOIN AssessmentSource
            ON Assessment.assessment_source_id = AssessmentSource.id
        """
    if status_id:
        sql_statement += f"WHERE Assessment.status = {status_id} "
    sql_statement += "ORDER BY Entity.quadkey, Entity.osm_id, Assessment.date DESC"

    db.cursor.execute(sql_statement)
    result = db.cursor.fetchall()

    # Close the database connection
    db.close()

    cols = ["osmBuildingIds", "quadkey", "geometry", "mainMaterial", "mainMaterialProbability"]

    if len(result) == 0:
        return {}
    else:
        return {
            "entities": [{var: attr for var, attr in zip(cols, entity)} for entity in result]
        }


@app.get("/get_building_main_material")
async def get_building_main_material(
    scenario: str,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Get all materials stored in the exposure database.

    Args:
        scenario (str):
            Name of the scenario.
        current_user:
            User that is accessing the API.

    Returns:
        The ID, Quadkey, geometry, main material and main material probability of all entities
        that have a main material assigned.
    """

    # Retrieve the scenario database
    db = app.get_exposure_model_database(scenario)

    # Connect to the database
    logger.debug("Connecting to database...")
    db.connect(init_spatial_metadata=False)

    # Get entity materials
    sql_statement = """
        SELECT osm_id, quadkey, ST_AsText(geom), main_material,
            main_material_probability
        FROM Entity
        WHERE main_material IS NOT NULL
        """
    db.cursor.execute(sql_statement)
    result = db.cursor.fetchall()

    # Close the database connection
    db.close()
    cols = ["osmBuildingIds", "quadkey", "geometry", "mainMaterial", "mainMaterialProbability"]

    if len(result) == 0:
        return {}
    else:
        return {
            "entities": [{var: attr for var, attr in zip(cols, entity)} for entity in result]
        }


async def get_quakeml_origin(
    event_quakeml: str,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Loads a QuakeML event and extracts the center of the event.

    Args:
        event_quakeml (str):
            QuakeML file
        current_user:
            User that is accessing the API.

    Returns:
        Longitude and latitude of the earthquake epicenter (degrees).
    """

    catalog = QuakeMLUnpickler.loads(string=event_quakeml)
    assert len(catalog.events) == 1, "QuakeML Example needs to have exactly one event in it"
    event = catalog.events[0]

    origin = event.preferred_origin()
    if origin is None:
        if len(event.origins) > 1:
            logger.warning("event quakeml contains more than one origin. Taking the first.")
        origin = event.origins[0]
    return origin.longitude, origin.latitude


async def get_bbox_from_epicenter(
    longitude: float,
    latitude: float,
    margin: float = 3.0,
    current_user: User = Depends(user_handler.get_current_active_user),
):
    """
    Get the bounding box based on the centroid of a QuakeML file and a margin in degrees.

    Args:
        longitude (float):
            Longitude of the earthquake epicenter (degrees).
        latitude (float):
            Latitude of the earthquake epicenter (degrees).
        margin (float):
            Margin in degrees.
        current_user:
            User that is accessing the API.

    Returns:
        Dictionary with minimum/maximum longitudes and latitudes as float values
    """

    return BoundingBox(
        lon_min=longitude - margin,
        lat_min=latitude - margin,
        lon_max=longitude + margin,
        lat_max=latitude + margin,
    )


def command_line_interface():
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser("Download and store ground-motion fields")
    parser.add_argument("event_quakeml", help="event as QuakeML file to download shakemap for")
    parser.add_argument("--region", "-r", action="store_true", help="Print region")
    parser.add_argument(
        "--out-filepath",
        "-o",
        help="Filepath in which to store the shakemap",
        default="shakemap.csv",
    )
    args = parser.parse_args()

    with open(args.event_quakeml) as f:
        event_quakeml = f.read()

    shakemap_service = ShakemapiService()
    gm_field = shakemap_service.request_shakemap_data(event_quakeml)
    gm_field.save_to_csv(args.out_filename)


if __name__ == "__main__":
    command_line_interface()
