#!/usr/bin/env python3
import argparse
import logging
import sys
import pandas as pd
from taxonomylib import Taxonomy
from exposurelib.database import SpatiaLiteExposure

# Add a logger printing error, warning, info and debug messages to the screen
logger = logging.getLogger()


def unmapped_taxonomy_strings_finder(
        exposure_database_filepath,
        taxonomy_map_filepath,
        spatialite_extension_filepath="mod_spatialite"):
    """
    This function returns the taxonomy strings from an exposure database, for which there are no
    entries in the taxonomy mapping file.
    For any loss/damage assessments, all the taxonomy strings that exist in the exposure model
    need to be mapped to a relevant fragility/vulnerability function. This mapping file needs
    to be provided in CSV format when using the 'losscalculator'. A good example of the mapping
    file is the one provided by the European Seismic Risk Model (ESRM20),
    available under:
    https://gitlab.seismo.ethz.ch/efehr/esrm20/-/raw/main/Vulnerability/esrm20_exposure_vulnerability_mapping.csv

    A short format example of such a mapping file, compatible with the `losscalculator`,
    is as follows:
    taxonomy,conversion
    CR+PC/LFM+CDN/H:1,CR_LFM-CDN-0_H1
    CR/LFM+CDN/H:1,CR_LFM-CDN-0_H1
    ...

    Args:
        taxonomy_map_filepath:
            The filepath to the taxonomy mapping file.
        exposure_database_filepath:
            Filepath to the SpatiaLite exposure database.
        spatialite_extension_filepath:
            Filepath of the SpatiaLite extension (default: `mod_spatialite`).

    Returns:
        A file with a list of taxonomy strings from the exposure database that do not exist in
        the mapping file.
    """

    # Connect to database
    db = SpatiaLiteExposure(exposure_database_filepath, spatialite_extension_filepath)
    db.connect(init_spatial_metadata=False)

    # Select all taxonomy strings that exist in the database
    sql_statement = "SELECT taxonomy_string FROM Taxonomy"
    db.cursor.execute(sql_statement)
    country_expanded_taxonomy_strings = db.cursor.fetchall()
    # If there are no taxonomy strings in the database, raise an error
    if len(country_expanded_taxonomy_strings) == 0:
        raise ValueError(
            "There are no taxonomy strings the Taxonomy table in the exposure database."
        )
    logger.info(f"There is a total of {len(country_expanded_taxonomy_strings)} "
                + "taxonomy strings in the exposure database.")

    # Collect all unique taxonomy strings in the style of the GEM Taxonomy
    gem_style_taxonomy_strings = set()
    for country_expanded_taxonomy_string, in country_expanded_taxonomy_strings:
        t = Taxonomy(country_expanded_taxonomy_string)
        # Removing the occupancy section of the expanded taxonomy strings to match
        # with GEM taxonomy
        t.set_section("occupancy", "")
        standard_taxonomy = t.get_standard_string()
        gem_style_taxonomy_strings.add(standard_taxonomy)

    # Load the existing taxonomy map and find all the non-existing taxonomy strings from
    # the database
    taxonomy_map_file = pd.read_csv(taxonomy_map_filepath, delimiter=',')
    unmapped_taxonomy_strings_in_country = (
        gem_style_taxonomy_strings.difference(taxonomy_map_file["taxonomy"].tolist()))
    logger.info(f"There are {len(unmapped_taxonomy_strings_in_country)} taxonomy strings in "
                + "the exposure database for which no mappings are available in the file "
                + f"{taxonomy_map_filepath}.")
    return unmapped_taxonomy_strings_in_country


def command_line_interface():
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler(sys.stderr))

    parser = argparse.ArgumentParser(
        description="This function returns the taxonomy strings from an exposure database, "
                    + "for which there are no entries in the taxonomy mapping file."
    )
    parser.add_argument(
        "-r",
        "--result-filepath",
        required=False,
        type=str,
        help="Filepath to write the unmapped taxonomy strings to. Unmapped taxonomy strings "
             + "refer to the strings that exist in the exposure database, but not in the "
             + "taxonomy mapping file; therefore they cannot be paired with any available "
             + "vulnerability function. If not set, the strings will be printed to stdout."
    )
    parser.add_argument(
        "-t",
        "--taxonomy-map",
        required=True,
        type=str,
        help="Filepath to the file that maps taxonomy strings to related "
             "fragility/vulnerability functions (the taxonomy mapping file)."
    )
    parser.add_argument(
        "-s",
        "--spatialite-extension",
        required=False,
        type=str,
        default="mod_spatialite",
        help="Filepath to the SpatiaLite extension (default: mod_spatialite).",
    )
    parser.add_argument(
        "-e",
        "--exposure",
        required=True,
        type=str,
        help="Filepath to the exposure database file.",
    )

    args = parser.parse_args()

    # Read arguments from the command line.
    result_filepath = args.result_filepath
    taxonomy_map_filepath = args.taxonomy_map
    exposure_database_filepath = args.exposure
    spatialite_extension_filepath = args.spatialite_extension

    unmapped_taxonomy_strings = unmapped_taxonomy_strings_finder(
        exposure_database_filepath, taxonomy_map_filepath, spatialite_extension_filepath)

    if result_filepath is None:
        output = sys.stdout
    else:
        output = open(result_filepath, 'w')

    for string in sorted(unmapped_taxonomy_strings):
        output.write(string + '\n')
    output.close()


if __name__ == "__main__":
    command_line_interface()
