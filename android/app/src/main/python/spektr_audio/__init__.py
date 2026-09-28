"""spektr — a terminal spectrum analyser for whatever your speakers are doing."""

import os as _os

for _var in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    _os.environ.setdefault(_var, "1")
del _var

__version__ = "0.6.5"

__all__ = ["__version__"]
