from losscalculator.ground_motion import csv_to_gm_field
import numpy as np


def test_csv_reader(pytestconfig):
    input_file = (
        pytestconfig.rootdir / "examples/example_cell/data/ground_motion_values.csv"
    )
    ground_motion_field = csv_to_gm_field(input_file)

    assert isinstance(ground_motion_field.im_types, list)
    assert len(ground_motion_field.im_types) > 1
    assert isinstance(ground_motion_field.data, np.ndarray)
