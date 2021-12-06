from dataclasses import dataclass
import numpy as np
import logging

logger = logging.getLogger(__name__)


@dataclass
class GMField:
    """Dataclass containing a ground motion field"""

    data: np.array
    im_types: list[str]

    def savetxt(self, out_filename: str) -> None:
        """Save ground motion field to csv file.

        Args:
            out_filename: filename to store result
        """
        header = ".".join(self.im_types)
        np.savetxt(out_filename, self.data, header=header)
        logger.info(f"Stored ground motion field at {out_filename}")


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
