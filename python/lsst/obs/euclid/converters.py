from pathlib import Path

import numpy as np

from astropy.io import fits
from astropy.table import Table


def catalog_psf_converter(filepath: Path):
    t = Table.read(filepath)
    t["x"].description = "1-based (FITS) pixel"
    t["y"].description = "1-based (FITS) pixel"
    return t

def segmap_converter(filepath: Path):
    with fits.open(filepath) as f:
        segmap = np.asarray(f[0].data, dtype=np.int64)
    return segmap
