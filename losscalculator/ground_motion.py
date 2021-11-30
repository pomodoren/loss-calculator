from dataclasses import dataclass
import numpy as np


@dataclass
class GMField:
    """Dataclass containing a ground motion field"""

    data: np.array
    im_types: list[str]


def csv_to_gm_field(filepath: str) -> GMField:
    """Read a ground motion field from a csv file

    Args:
        filepath: path to a csv file containing header information and
        ground motion field data

    Returns:
        GMField instance
    """

    with open(filepath) as gmf:
        im_types = gmf.readline().strip().split(",")[2:]

    data = np.loadtxt(filepath, delimiter=",", skiprows=1)

    return GMField(data=data, im_types=im_types)
